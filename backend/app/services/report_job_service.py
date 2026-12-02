from __future__ import annotations

import logging
import threading
import time
import uuid
import json
import queue
import socket
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.agents.report_graph import report_graph
from app.config import settings
from app.database import SessionLocal
from app.schemas.report_schema import ReportConfirmationRequest, ReportEvent, ReportRequest
from app.services.rate_limit_service import RateLimitExceeded, rate_limiter, report_hour_limit

logger = logging.getLogger(__name__)


NODE_MESSAGES = {
    "validate_request": "Đang kiểm tra yêu cầu và nguyên liệu đã chọn",
    "analyze_profile": "Đang phân tích hồ sơ và mục tiêu",
    "retrieve_ingredient_data": "Đang truy xuất dữ liệu dinh dưỡng có nguồn",
    "generate_recipe": "Đang tạo công thức từ nguyên liệu đã chọn",
    "calculate_nutrition": "Đang tính dinh dưỡng theo định lượng",
    "adjust_recipe_amounts": "Đang điều chỉnh định lượng để đạt ngưỡng",
    "safety_and_quality_gate": "Đang kiểm tra an toàn và ngưỡng",
    "compose_report": "Đang biên soạn report",
    "compose_report_with_warning": "Đang biên soạn report kèm cảnh báo",
    "render_pdf": "Đang dựng PDF A4 hai trang",
    "finalize": "Report đã hoàn tất",
    "finalize_error": "Yêu cầu bị từ chối bởi kiểm tra an toàn",
}
TERMINAL = {"completed", "review", "rejected", "failed", "cancelled"}
CLAIM_RETRY_SECONDS = 30
MAX_ATTEMPTS = 3  # a job that crashed its worker this many times is failed instead of retried forever


def external_worker() -> bool:
    """Jobs run in a separate `python -m app.worker` process; this process only queues and reads them."""
    return settings.report_worker_mode.strip().lower() == "external" and settings.report_job_persistence_enabled


class RateLimitError(Exception):
    pass


class ReportJobService:
    def __init__(self) -> None:
        self._jobs: dict[str, dict[str, Any]] = {}
        self._idempotency: dict[str, str] = {}
        self._lock = threading.RLock()
        self._queue: queue.Queue[str] = queue.Queue()
        self._worker_id = f"{socket.gethostname()}-{uuid.uuid4().hex[:8]}"
        if external_worker():
            return  # the worker process claims jobs from Postgres; nothing to restore or run here
        self._worker = threading.Thread(target=self._work, name="report-worker", daemon=True)
        self._restore_jobs()
        self._worker.start()

    # ------------------------------------------------------------------ shared state (external mode reads Postgres)
    def _job(self, report_id: str) -> dict[str, Any]:
        """The job as every instance sees it: Postgres in external mode, memory otherwise. KeyError if unknown."""
        if external_worker():
            stored = self._load_stored(report_id)
            with self._lock:
                if stored is not None:
                    self._jobs[report_id] = stored
                elif report_id not in self._jobs:
                    raise KeyError(report_id)
        return self._jobs[report_id]

    def _find_idempotent(self, key: str) -> str | None:
        with self._lock:
            existing = self._idempotency.get(key)
        if existing or not external_worker():
            return existing
        try:
            with SessionLocal() as db:
                return db.execute(
                    text("SELECT report_id FROM report_jobs WHERE idempotency_key = :key"), {"key": key}
                ).scalar_one_or_none()
        except SQLAlchemyError:
            return None

    def create(
        self,
        request: ReportRequest,
        idempotency_key: str | None = None,
        owner_id: str | None = None,
    ) -> dict[str, Any]:
        if idempotency_key and owner_id:
            # Keys are client-chosen, so scope them per user to avoid cross-user collisions.
            idempotency_key = f"{owner_id}:{idempotency_key}"
        if idempotency_key:
            existing = self._find_idempotent(idempotency_key)
            if existing and self.exists(existing):
                with self._lock:
                    if self._jobs[existing]["request"] != request.model_dump(by_alias=True, mode="json"):
                        raise ValueError("Idempotency-Key đã được dùng cho một yêu cầu khác.")
                return self.snapshot(existing)
        self._check_rate_limit(owner_id)
        report_id = f"rpt_{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc)
        job = {
            "report_id": report_id,
            "thread_id": f"thread_{uuid.uuid4().hex}",
            "run_id": f"run_{uuid.uuid4().hex}",
            "status": "queued",
            "current_node": None,
            "request": request.model_dump(by_alias=True, mode="json"),
            "events": [],
            "state": {},
            "error": None,
            "cancel_requested": False,
            "idempotency_key": idempotency_key,
            "owner_id": owner_id,
            "created_at": now,
            "updated_at": now,
        }
        with self._lock:
            self._jobs[report_id] = job
            if idempotency_key:
                self._idempotency[idempotency_key] = report_id
            self._event(job, "queued", "queued", "Đã tiếp nhận yêu cầu tạo report")
            self._persist(job)
        if owner_id:
            rate_limiter.hit(report_hour_limit(), owner_id)
        if not external_worker():
            self._queue.put(report_id)
        return self.snapshot(report_id)

    def _check_rate_limit(self, owner_id: str | None) -> None:
        """Counted in Postgres (rate_limit_hits), so every instance enforces the same quota."""
        if not owner_id:
            return
        try:
            rate_limiter.check(report_hour_limit(), owner_id)
        except RateLimitExceeded as error:
            minutes = max(1, round(error.retry_after / 60))
            raise RateLimitError(
                f"Bạn đã tạo {error.count} report trong 1 giờ qua. Vui lòng thử lại sau khoảng {minutes} phút."
            ) from error

    # ------------------------------------------------------------------ external worker loop
    def _claim_next(self) -> str | None:
        """Take the oldest runnable job. SKIP LOCKED lets several workers poll the same table safely."""
        with SessionLocal.begin() as db:
            row = db.execute(
                text(
                    """
                    UPDATE report_jobs
                       SET lease_owner = :owner, lease_expires_at = NOW() + INTERVAL '4 minutes'
                     WHERE report_id = (
                           SELECT report_id FROM report_jobs
                            WHERE status IN ('queued', 'running')
                              AND (lease_owner IS NULL OR lease_expires_at < NOW())
                            ORDER BY updated_at
                            FOR UPDATE SKIP LOCKED
                            LIMIT 1)
                    RETURNING report_id, payload
                    """
                ),
                {"owner": self._worker_id},
            ).mappings().one_or_none()
        if row is None:
            return None
        job = row["payload"] if isinstance(row["payload"], dict) else json.loads(row["payload"])
        job["attempts"] = int(job.get("attempts") or 0) + 1
        with self._lock:
            self._jobs[row["report_id"]] = job
            if job["attempts"] > MAX_ATTEMPTS:
                job["status"] = "failed"
                job["error"] = "Report bị gián đoạn nhiều lần khi đang xử lý."
                self._event(job, "failed", "failed", "Không thể tạo report")
                self._persist(job)
                self._release_job(row["report_id"])
                self._jobs.pop(row["report_id"], None)
                return None
        return row["report_id"]

    def work_forever(self, stop: threading.Event | None = None) -> None:
        """Main loop of `python -m app.worker`."""
        logger.info("report worker %s started", self._worker_id)
        while not (stop and stop.is_set()):
            try:
                report_id = self._claim_next()
            except SQLAlchemyError as error:
                logger.warning("report worker cannot reach Postgres: %s", type(error).__name__)
                time.sleep(5)
                continue
            if report_id is None:
                time.sleep(settings.report_worker_poll_seconds)
                continue
            self.run(report_id)
            with self._lock:
                self._jobs.pop(report_id, None)  # the worker keeps no state between jobs

    def _cancel_requested_elsewhere(self, report_id: str) -> bool:
        """In external mode the cancel button is pressed on a web instance: read the flag from Postgres."""
        if not external_worker():
            return False
        stored = self._load_stored(report_id)
        return bool(stored and stored.get("cancel_requested"))

    def forget_owner(self, owner_id: str) -> None:
        """Drop a deleted account's jobs from memory (Postgres rows are removed with the account)."""
        with self._lock:
            for report_id in [key for key, job in self._jobs.items() if job.get("owner_id") == owner_id]:
                job = self._jobs.pop(report_id)
                job["cancel_requested"] = True
                if job.get("idempotency_key"):
                    self._idempotency.pop(job["idempotency_key"], None)

    def _work(self) -> None:
        while True:
            report_id = self._queue.get()
            try:
                self.run(report_id)
            finally:
                self._queue.task_done()

    @staticmethod
    def _as_datetime(value: Any) -> datetime:
        # Restored jobs carry timestamps as strings after the JSONB round trip.
        if isinstance(value, datetime):
            return value
        try:
            return datetime.fromisoformat(str(value))
        except ValueError:
            return datetime.min.replace(tzinfo=timezone.utc)

    @staticmethod
    def _jsonable(value: Any) -> Any:
        return json.loads(json.dumps(value, ensure_ascii=False, default=str))

    def _persist(self, job: dict[str, Any]) -> None:
        if not settings.report_job_persistence_enabled:
            return
        payload = self._jsonable(job)
        try:
            with SessionLocal.begin() as db:
                db.execute(
                    text(
                        """
                        INSERT INTO report_jobs (report_id, idempotency_key, status, payload, owner_id, pdf_key, updated_at)
                        VALUES (:report_id, :idempotency_key, :status, CAST(:payload AS JSONB), :owner_id, :pdf_key, NOW())
                        ON CONFLICT (report_id) DO UPDATE SET
                          status = EXCLUDED.status,
                          -- a cancel saved by a web instance must survive the worker's next progress write
                          payload = CASE WHEN report_jobs.payload->>'cancel_requested' = 'true'
                                              AND EXCLUDED.status IN ('queued', 'running')
                                         THEN jsonb_set(EXCLUDED.payload, '{cancel_requested}', 'true'::jsonb)
                                         ELSE EXCLUDED.payload END,
                          owner_id = EXCLUDED.owner_id,
                          pdf_key = EXCLUDED.pdf_key,
                          updated_at = NOW()
                        """
                    ),
                    {
                        "report_id": job["report_id"],
                        "idempotency_key": job.get("idempotency_key"),
                        "status": job["status"],
                        "payload": json.dumps(payload, ensure_ascii=False),
                        "owner_id": job.get("owner_id"),
                        "pdf_key": ((job.get("state") or {}).get("pdf_metadata") or {}).get("path"),
                    },
                )
        except SQLAlchemyError as error:
            raise RuntimeError("Không thể lưu report job vào PostgreSQL.") from error

    def _restore_jobs(self) -> None:
        if not settings.report_job_persistence_enabled:
            return
        try:
            with SessionLocal() as db:
                rows = db.execute(text("SELECT payload FROM report_jobs ORDER BY updated_at DESC LIMIT 500")).scalars()
                for payload in rows:
                    job = payload if isinstance(payload, dict) else json.loads(payload)
                    self._jobs[job["report_id"]] = job
                    if job.get("idempotency_key"):
                        self._idempotency[job["idempotency_key"]] = job["report_id"]
                    if job["status"] in {"queued", "running"}:
                        job["status"] = "queued"
                        self._queue.put(job["report_id"])
            self._release_dead_leases()
        except SQLAlchemyError as error:
            raise RuntimeError("REPORT_JOB_PERSISTENCE_ENABLED=true nhưng bảng report_jobs chưa sẵn sàng.") from error

    def _release_dead_leases(self) -> None:
        """Free leases left by an earlier process on this host (a restart or reload killed it mid-job).

        Each host runs one process (`--workers 1`), so any other lease with this host's prefix is dead.
        Without this, restored jobs wait up to 4 minutes for the old lease to expire.
        """
        host = f"{socket.gethostname()}-"
        with SessionLocal.begin() as db:
            db.execute(
                text(
                    "UPDATE report_jobs SET lease_owner = NULL, lease_expires_at = NULL "
                    "WHERE left(lease_owner, :length) = :host AND lease_owner <> :owner"
                ),
                {"length": len(host), "host": host, "owner": self._worker_id},
            )

    def _retry_claim_later(self, report_id: str) -> None:
        """Another lease holds the job: check again later so a job whose worker died is never left stuck."""
        def requeue() -> None:
            stored = self._load_stored(report_id)
            with self._lock:
                if stored:
                    self._jobs[report_id] = stored  # another worker may have finished it meanwhile
                job = self._jobs.get(report_id)
                if job and job["status"] in {"queued", "running"}:
                    self._queue.put(report_id)

        timer = threading.Timer(CLAIM_RETRY_SECONDS, requeue)
        timer.daemon = True
        timer.start()

    def _load_stored(self, report_id: str) -> dict[str, Any] | None:
        try:
            with SessionLocal() as db:
                payload = db.execute(
                    text("SELECT payload FROM report_jobs WHERE report_id = :report_id"), {"report_id": report_id}
                ).scalar_one_or_none()
        except SQLAlchemyError:
            return None
        if payload is None:
            return None
        return payload if isinstance(payload, dict) else json.loads(payload)

    def _claim_job(self, report_id: str) -> bool:
        if not settings.report_job_persistence_enabled:
            return True
        try:
            with SessionLocal.begin() as db:
                claimed = db.execute(
                    text(
                        """
                        UPDATE report_jobs
                        SET lease_owner = :owner,
                            lease_expires_at = NOW() + INTERVAL '4 minutes'
                        WHERE report_id = :report_id
                          AND (lease_owner IS NULL OR lease_expires_at < NOW() OR lease_owner = :owner)
                        RETURNING report_id
                        """
                    ),
                    {"owner": self._worker_id, "report_id": report_id},
                ).scalar_one_or_none()
            return claimed is not None
        except SQLAlchemyError as error:
            raise RuntimeError("Không thể claim report job từ PostgreSQL.") from error

    def _release_job(self, report_id: str) -> None:
        if not settings.report_job_persistence_enabled:
            return
        try:
            with SessionLocal.begin() as db:
                db.execute(
                    text(
                        "UPDATE report_jobs SET lease_owner = NULL, lease_expires_at = NULL "
                        "WHERE report_id = :report_id AND lease_owner = :owner"
                    ),
                    {"owner": self._worker_id, "report_id": report_id},
                )
        except SQLAlchemyError:
            return

    def _event(self, job: dict[str, Any], node: str, status: str, message: str) -> None:
        event = ReportEvent(
            sequence=len(job["events"]) + 1,
            node=node,
            status=status,
            message=message,
        )
        job["events"].append(event.model_dump(mode="json"))
        job["updated_at"] = datetime.now(timezone.utc)

    def run(self, report_id: str) -> None:
        if not self._claim_job(report_id):
            self._retry_claim_later(report_id)
            return
        with self._lock:
            job = self._jobs[report_id]
            job["status"] = "running"
            self._event(job, "start", "running", "Bắt đầu workflow LangGraph")
            self._persist(job)
            initial = {
                "request": job["request"],
                "report_id": job["report_id"],
                "thread_id": job["thread_id"],
                "run_id": job["run_id"],
                "errors": [],
                "warnings": [],
                "retry_count": 0,
                "execution_metadata": {},
            }
            config = {"configurable": {"thread_id": job["thread_id"]}, "run_id": job["run_id"]}
        aggregate = dict(initial)
        try:
            for update in report_graph.stream(initial, config=config, stream_mode="updates"):
                cancelled_elsewhere = self._cancel_requested_elsewhere(report_id)
                with self._lock:
                    job = self._jobs.get(report_id)
                    if job is None:  # the account was deleted while the job ran
                        self._release_job(report_id)
                        return
                    if cancelled_elsewhere:
                        job["cancel_requested"] = True
                    if job["cancel_requested"]:
                        job["status"] = "cancelled"
                        self._event(job, "cancelled", "cancelled", "Đã dừng workflow theo yêu cầu")
                        self._persist(job)
                        self._release_job(report_id)
                        return
                    for node, values in update.items():
                        if isinstance(values, dict):
                            aggregate.update(values)
                        job["current_node"] = node
                        job["state"] = dict(aggregate)
                        self._event(job, node, "running", NODE_MESSAGES.get(node, node))
                        self._persist(job)
            with self._lock:
                job = self._jobs[report_id]
                decision = aggregate.get("decision")
                if aggregate.get("confirmation_required"):
                    job["status"] = "awaiting_confirmation"
                elif decision == "reject":
                    job["status"] = "rejected"
                elif decision == "review":
                    job["status"] = "review"
                else:
                    job["status"] = "completed"
                job["state"] = aggregate
                self._event(job, "done", job["status"], "Workflow đã kết thúc")
                self._persist(job)
                self._release_job(report_id)
        except Exception as exc:  # The API must expose failure instead of losing a background exception.
            with self._lock:
                job = self._jobs[report_id]
                job["status"] = "failed"
                job["error"] = f"{type(exc).__name__}: {exc}"
                self._event(job, "failed", "failed", "Không thể tạo report")
                self._persist(job)
                self._release_job(report_id)

    def confirm(self, report_id: str, confirmation: ReportConfirmationRequest) -> dict[str, Any]:
        with self._lock:
            job = self._job(report_id)
            if job["status"] != "awaiting_confirmation":
                raise ValueError("Report hiện không chờ xác nhận.")
            proposal = job.get("state", {}).get("recipe_proposal") or {}
            if proposal.get("version") != confirmation.proposal_version:
                raise ValueError("Phiên bản đề xuất đã thay đổi; hãy tải lại report.")
            suggested = set(proposal.get("suggested_ingredient_ids") or [])
            accepted = set(confirmation.accepted_ingredient_ids)
            if not accepted.issubset(suggested):
                raise ValueError("Danh sách xác nhận chứa nguyên liệu không thuộc đề xuất.")
            rejected = suggested - accepted
            request = dict(job["request"])
            request["ingredientIds"] = list(dict.fromkeys([*(request.get("ingredientIds") or []), *accepted]))
            request["confirmedIngredientIds"] = sorted(accepted)
            request["rejectedIngredientIds"] = sorted(rejected)
            request["allowSuggestions"] = False
            job["request"] = request
            job["status"] = "queued"
            job["current_node"] = None
            job["state"] = {}
            job["error"] = None
            job["cancel_requested"] = False
            self._event(job, "confirmation", "queued", "Đã ghi nhận lựa chọn nguyên liệu và xếp lại workflow")
            self._persist(job)
        if not external_worker():
            self._queue.put(report_id)
        return self.snapshot(report_id)

    def cancel(self, report_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._job(report_id)
            if job["status"] == "awaiting_confirmation":
                job["status"] = "cancelled"
                job["cancel_requested"] = True
                self._event(job, "cancelled", "cancelled", "Đã hủy đề xuất đang chờ xác nhận")
                self._persist(job)
            elif job["status"] not in TERMINAL:
                job["cancel_requested"] = True
                self._event(job, "cancel_requested", "running", "Đã gửi yêu cầu dừng workflow")
                self._persist(job)
        return self.snapshot(report_id)

    def exists(self, report_id: str) -> bool:
        try:
            self._job(report_id)
            return True
        except KeyError:
            return False

    def owner_id(self, report_id: str) -> str | None:
        with self._lock:
            job = self._jobs.get(report_id)
        return (job or self._job(report_id)).get("owner_id")

    def snapshot(self, report_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(report_id) or self._job(report_id)
            state = job.get("state", {})
            document = state.get("report_document")
            pdf = state.get("pdf_metadata") or {}
            errors = state.get("errors") or []
            warnings = state.get("warnings") or []
            return {
                "report_id": job["report_id"],
                "thread_id": job["thread_id"],
                "run_id": job["run_id"],
                "status": job["status"],
                "current_node": job["current_node"],
                "summary": document.get("summary") if document else None,
                "warning": " ".join(warnings) if warnings else None,
                "error": job.get("error") or (" ".join(errors) if errors else None),
                "decision": state.get("decision"),
                "report": document,
                "pdf_url": f"/v1/reports/{report_id}/pdf" if pdf.get("path") else None,
                "pdf_path": pdf.get("path"),
                "proposal": state.get("recipe_proposal"),
                "confirmation_required": bool(state.get("confirmation_required")),
                "quality_metadata": {
                    key: state.get("execution_metadata", {}).get(key)
                    for key in ("ai_provider", "ai_model", "prompt_version", "repair_count", "model_usage", "recipe_adjustment")
                    if state.get("execution_metadata", {}).get(key) is not None
                },
                "updated_at": job["updated_at"],
            }

    def events_after(self, report_id: str, sequence: int) -> tuple[list[dict[str, Any]], str]:
        with self._lock:
            job = self._job(report_id)
            return [event for event in job["events"] if event["sequence"] > sequence], job["status"]


report_job_service = ReportJobService()
