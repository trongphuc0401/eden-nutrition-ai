"""Sliding-window rate limits shared by every instance.

Counters live in the `rate_limit_hits` table so two web instances (and the report worker) see the same
numbers. When the database is not reachable - local development without Postgres, unit tests - the limiter
falls back to an in-process counter instead of failing open or blocking every request.
"""
from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.database import SessionLocal

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Limit:
    bucket: str
    max_hits: int
    window_seconds: int


class RateLimitExceeded(Exception):
    def __init__(self, limit: Limit, retry_after: int, count: int) -> None:
        super().__init__(f"{limit.bucket}: {count}/{limit.max_hits} in {limit.window_seconds}s")
        self.limit = limit
        self.retry_after = max(1, retry_after)
        self.count = count


class RateLimiter:
    def __init__(self) -> None:
        self._memory: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._db_failed_at = 0.0

    # ------------------------------------------------------------------ backend choice
    def _use_db(self) -> bool:
        backend = settings.rate_limit_backend.strip().lower()
        if backend == "memory":
            return False
        if backend == "db":
            return True
        # auto: try the database, but after a failure stay on memory for a minute instead of paying a timeout per request
        return time.monotonic() - self._db_failed_at > 60

    def _db_failed(self, error: Exception) -> None:
        if settings.rate_limit_backend.strip().lower() == "db":
            raise RuntimeError("Rate limit storage is unavailable.") from error
        if time.monotonic() - self._db_failed_at > 60:
            logger.warning("rate limit falls back to memory: %s", type(error).__name__)
        self._db_failed_at = time.monotonic()

    # ------------------------------------------------------------------ public API
    def count(self, limit: Limit, subject: str) -> tuple[int, int]:
        """(hits inside the window, seconds until the oldest hit leaves it)."""
        if self._use_db():
            try:
                with SessionLocal() as db:
                    row = db.execute(
                        text(
                            "SELECT COUNT(*) AS n, EXTRACT(EPOCH FROM NOW() - MIN(created_at)) AS age FROM rate_limit_hits "
                            "WHERE bucket = :bucket AND subject = :subject "
                            "AND created_at > NOW() - make_interval(secs => :window)"
                        ),
                        {"bucket": limit.bucket, "subject": subject, "window": limit.window_seconds},
                    ).mappings().one()
                    retry = int(limit.window_seconds - float(row["age"])) + 1 if row["age"] is not None else 0
                    return int(row["n"]), retry
            except SQLAlchemyError as error:
                self._db_failed(error)
        now = time.monotonic()
        with self._lock:
            hits = self._memory[(limit.bucket, subject)]
            while hits and hits[0] <= now - limit.window_seconds:
                hits.popleft()
            retry = int(hits[0] + limit.window_seconds - now) + 1 if hits else 0
            return len(hits), retry

    def check(self, limit: Limit, subject: str) -> None:
        if limit.max_hits <= 0 or not subject:
            return
        count, retry = self.count(limit, subject)
        if count >= limit.max_hits:
            raise RateLimitExceeded(limit, retry, count)

    def hit(self, limit: Limit, subject: str) -> None:
        if limit.max_hits <= 0 or not subject:
            return
        if self._use_db():
            try:
                with SessionLocal.begin() as db:
                    db.execute(
                        text("INSERT INTO rate_limit_hits (bucket, subject) VALUES (:bucket, :subject)"),
                        {"bucket": limit.bucket, "subject": subject},
                    )
                    # keep the table small: drop this subject's hits that left the window
                    db.execute(
                        text(
                            "DELETE FROM rate_limit_hits WHERE bucket = :bucket AND subject = :subject "
                            "AND created_at < NOW() - make_interval(secs => :window)"
                        ),
                        {"bucket": limit.bucket, "subject": subject, "window": limit.window_seconds},
                    )
                return
            except SQLAlchemyError as error:
                self._db_failed(error)
        with self._lock:
            self._memory[(limit.bucket, subject)].append(time.monotonic())

    def consume(self, limit: Limit, subject: str) -> None:
        """check + hit: for actions that always count (a chat message, a report)."""
        self.check(limit, subject)
        self.hit(limit, subject)

    def reset(self, limit: Limit, subject: str) -> None:
        if self._use_db():
            try:
                with SessionLocal.begin() as db:
                    db.execute(
                        text("DELETE FROM rate_limit_hits WHERE bucket = :bucket AND subject = :subject"),
                        {"bucket": limit.bucket, "subject": subject},
                    )
                return
            except SQLAlchemyError as error:
                self._db_failed(error)
        with self._lock:
            self._memory.pop((limit.bucket, subject), None)

    def clear_memory(self) -> None:
        with self._lock:
            self._memory.clear()


def login_account_limit() -> Limit:
    return Limit("login_account", settings.login_max_failures, settings.login_lockout_seconds)


def login_ip_limit() -> Limit:
    return Limit("login_ip", settings.login_max_failures_per_ip, settings.login_lockout_seconds)


def chat_minute_limit() -> Limit:
    return Limit("chat_minute", settings.chat_rate_limit_per_minute, 60)


def chat_day_limit() -> Limit:
    return Limit("chat_day", settings.chat_rate_limit_per_day, 24 * 3600)


def report_hour_limit() -> Limit:
    return Limit("report_hour", settings.report_rate_limit_per_hour, 3600)


rate_limiter = RateLimiter()
