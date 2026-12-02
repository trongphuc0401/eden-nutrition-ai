"""Report worker: `python -m app.worker` (Render Background Worker).

Runs with REPORT_WORKER_MODE=external. Web instances only queue jobs in `report_jobs`; any number of these
workers claim them with `FOR UPDATE SKIP LOCKED`, so a deploy of the web service never interrupts a report,
and a worker that dies mid-job loses only its lease (another worker retries the job after it expires).
"""
from __future__ import annotations

import logging
import signal
import threading

from app.config import settings


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if settings.report_worker_mode.strip().lower() != "external" or not settings.report_job_persistence_enabled:
        if settings.storage_fallback:
            # PDF_STORAGE=supabase without credentials: the web process runs jobs itself. Stay idle (no crash
            # loop) until SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY are set and the service restarts.
            logging.getLogger(__name__).warning(
                "Supabase Storage is not configured; reports run inside the web service. Worker idle.")
            threading.Event().wait()
        raise SystemExit("app.worker needs REPORT_WORKER_MODE=external and REPORT_JOB_PERSISTENCE_ENABLED=true")
    settings.validate_production()

    from app.services.report_job_service import report_job_service

    stop = threading.Event()

    def shutdown(*_: object) -> None:
        # finish the current job (its lease would otherwise make it wait 4 minutes), then exit
        logging.getLogger(__name__).info("stopping after the current job")
        stop.set()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    report_job_service.work_forever(stop)


if __name__ == "__main__":
    main()
