from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import json
import re
from typing import Any
import unicodedata

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse

from app.api.auth_routes import require_consent, require_user
from app.config import settings
from app.schemas.profile_schema import ProfileInput
from app.schemas.report_schema import ReportConfirmationRequest, ReportCreatedResponse, ReportRequest, ReportStatusResponse
from app.services.chat.models import default_report_model, list_chat_models, report_llm_enabled
from app.services.pdf_storage import PdfStorageError, pdf_storage
from app.services.report_job_service import TERMINAL, RateLimitError, external_worker, report_job_service


router = APIRouter(prefix="/v1/reports", tags=["reports"])
CurrentUser = Depends(require_user)


def _require(report_id: str, user: dict) -> dict:
    # Another user's report is reported as missing so IDs cannot be probed.
    if not report_job_service.exists(report_id) or report_job_service.owner_id(report_id) != user["id"]:
        raise HTTPException(status_code=404, detail="Không tìm thấy report")
    return report_job_service.snapshot(report_id)


@router.post("", response_model=ReportCreatedResponse, status_code=status.HTTP_202_ACCEPTED)
def create_report(
    request: ReportRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: dict = Depends(require_consent),
) -> dict:
    try:
        return report_job_service.create(request, idempotency_key=idempotency_key, owner_id=user["id"])
    except RateLimitError as error:
        raise HTTPException(status_code=429, detail={"code": "rate_limited", "message": str(error)}) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail={"code": "idempotency_conflict", "message": str(error)}) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail={"code": "persistence_unavailable", "message": str(error)}) from error


@router.get("/models")
def report_models(user: dict = CurrentUser) -> dict:
    return {
        "models": list_chat_models(report=True),
        "default": default_report_model(),
        "enabled": report_llm_enabled(),
        "mode": settings.report_recipe_mode,
    }


@router.get("/{report_id}", response_model=ReportStatusResponse)
def get_report(report_id: str, user: dict = CurrentUser) -> dict:
    return _require(report_id, user)


@router.post("/{report_id}/cancel", response_model=ReportStatusResponse)
def cancel_report(report_id: str, user: dict = CurrentUser) -> dict:
    _require(report_id, user)
    return report_job_service.cancel(report_id)


@router.post("/{report_id}/confirmation", response_model=ReportStatusResponse)
def confirm_report(report_id: str, confirmation: ReportConfirmationRequest, user: dict = CurrentUser) -> dict:
    _require(report_id, user)
    try:
        return report_job_service.confirm(report_id, confirmation)
    except ValueError as error:
        raise HTTPException(status_code=409, detail={"code": "confirmation_conflict", "message": str(error)}) from error


@router.get("/{report_id}/events")
async def report_events(report_id: str, after: int = 0, user: dict = CurrentUser) -> StreamingResponse:
    _require(report_id, user)

    async def stream():
        sequence = max(after, 0)
        while True:
            events, current_status = report_job_service.events_after(report_id, sequence)
            for event in events:
                sequence = event["sequence"]
                yield f"id: {sequence}\nevent: report\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
            if current_status in TERMINAL or current_status == "awaiting_confirmation":
                yield f"event: close\ndata: {json.dumps({'status': current_status})}\n\n"
                break
            # external mode reads Postgres on every poll: poll less often there
            await asyncio.sleep(1.0 if external_worker() else 0.35)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


VN_TZ = timezone(timedelta(hours=7))


def _report_date_suffix(value: Any) -> str:
    dt: datetime | None = None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str) and value.strip():
        try:
            dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return ""
    if dt is None:
        return ""
    if dt.tzinfo is not None:
        dt = dt.astimezone(VN_TZ)
    return dt.strftime("%Y-%m-%d")


def _pdf_download_filename(job: dict[str, Any], report_id: str) -> str:
    """Build a readable, ASCII-safe PDF filename from the recipe title and report date."""
    report = job.get("report") or {}
    title = str(report.get("title") or "").strip()
    normalized = unicodedata.normalize("NFD", title.replace("đ", "d").replace("Đ", "D"))
    ascii_title = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    words = [word for word in re.split(r"[^A-Za-z0-9]+", ascii_title) if word]
    parts: list[str] = []
    length = 0
    for word in words:
        added = len(word) + (1 if parts else 0)
        if parts and length + added > 60:
            break
        parts.append(word[:60] if not parts else word)
        length += added
    stem = "-".join(parts) or f"Eden-Nutrition-{report_id}"
    date_part = _report_date_suffix(report.get("created_at") or job.get("updated_at"))
    return f"{stem}-{date_part}.pdf" if date_part else f"{stem}.pdf"


@router.get("/{report_id}/pdf", response_model=None)
def download_pdf(report_id: str, user: dict = CurrentUser) -> FileResponse | RedirectResponse:
    job = _require(report_id, user)
    if job["status"] not in {"completed", "review"} or not job.get("pdf_path"):
        raise HTTPException(status_code=409, detail="PDF chưa sẵn sàng")
    key = job["pdf_path"]
    filename = _pdf_download_filename(job, report_id)
    if pdf_storage.is_remote(key):
        try:
            # short-lived signed URL: the file never passes through this instance
            return RedirectResponse(pdf_storage.signed_url(key, filename), status_code=307)
        except PdfStorageError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
    path = pdf_storage.local_path(key)
    if path is None:
        raise HTTPException(status_code=410, detail="File PDF không còn tồn tại")
    return FileResponse(path, media_type="application/pdf", filename=filename)
