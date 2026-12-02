"""Where report PDFs live.

local    -> PDF_OUTPUT_DIR on this machine's disk (single instance, local development).
supabase -> a private Supabase Storage bucket. Every instance and the report worker share it, and the browser
            downloads through a short-lived signed URL, so the API never streams the file itself.

The storage key stored in a report is either an absolute local path or `supabase://<bucket>/<object>`.
"""
from __future__ import annotations

import logging
from pathlib import Path
from urllib.parse import quote

import httpx

from app.config import settings

logger = logging.getLogger(__name__)
SUPABASE_PREFIX = "supabase://"


class PdfStorageError(RuntimeError):
    pass


class PdfStorage:
    @property
    def backend(self) -> str:
        return settings.pdf_storage.strip().lower()

    # ------------------------------------------------------------------ supabase helpers
    def _supabase(self) -> tuple[str, dict[str, str]]:
        if not settings.supabase_url or not settings.supabase_service_role_key:
            raise PdfStorageError("PDF_STORAGE=supabase cần SUPABASE_URL và SUPABASE_SERVICE_ROLE_KEY.")
        key = settings.supabase_service_role_key
        return settings.supabase_url.rstrip("/") + "/storage/v1", {"Authorization": f"Bearer {key}", "apikey": key}

    @staticmethod
    def _split(key: str) -> tuple[str, str]:
        bucket, _, name = key.removeprefix(SUPABASE_PREFIX).partition("/")
        return bucket, name

    # ------------------------------------------------------------------ API
    def save(self, local_path: Path, report_id: str) -> str:
        """Publish a rendered PDF and return its storage key. The local file is removed after an upload."""
        if self.backend != "supabase":
            return str(local_path.resolve())
        base, headers = self._supabase()
        bucket = settings.supabase_storage_bucket
        name = f"reports/{report_id}.pdf"
        try:
            response = httpx.post(
                f"{base}/object/{bucket}/{quote(name)}",
                content=local_path.read_bytes(),
                headers={**headers, "Content-Type": "application/pdf", "x-upsert": "true"},
                timeout=30,
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise PdfStorageError(f"Không tải được PDF lên Supabase Storage: {type(error).__name__}") from error
        local_path.unlink(missing_ok=True)
        return f"{SUPABASE_PREFIX}{bucket}/{name}"

    def is_remote(self, key: str) -> bool:
        return key.startswith(SUPABASE_PREFIX)

    def local_path(self, key: str) -> Path | None:
        if self.is_remote(key):
            return None
        path = Path(key)
        return path if path.exists() else None

    def signed_url(self, key: str, download_name: str) -> str:
        base, headers = self._supabase()
        bucket, name = self._split(key)
        try:
            response = httpx.post(
                f"{base}/object/sign/{bucket}/{quote(name)}",
                json={"expiresIn": settings.pdf_signed_url_seconds},
                headers=headers,
                timeout=10,
            )
            response.raise_for_status()
            signed = response.json().get("signedURL") or response.json().get("signedUrl")
        except (httpx.HTTPError, ValueError) as error:
            raise PdfStorageError("Không tạo được đường dẫn tải PDF.") from error
        if not signed:
            raise PdfStorageError("Không tạo được đường dẫn tải PDF.")
        separator = "&" if "?" in signed else "?"
        return f"{settings.supabase_url.rstrip('/')}/storage/v1{signed}{separator}download={quote(download_name)}"

    def delete(self, key: str) -> None:
        try:
            if self.is_remote(key):
                base, headers = self._supabase()
                bucket, name = self._split(key)
                httpx.request("DELETE", f"{base}/object/{bucket}", json={"prefixes": [name]}, headers=headers, timeout=10)
            else:
                Path(key).unlink(missing_ok=True)
        except (httpx.HTTPError, OSError, PdfStorageError) as error:
            logger.warning("could not delete pdf %s: %s", key, type(error).__name__)


pdf_storage = PdfStorage()
