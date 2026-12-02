from collections.abc import Generator

from sqlalchemy.engine.url import make_url
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


def _normalize_database_url(raw_url: str) -> str:
    value = raw_url.strip().strip('"').strip("'").strip()
    if value.startswith("DATABASE_URL="):
        value = value.split("=", 1)[1].strip().strip('"').strip("'")
    if value.startswith("postgres://"):
        value = value.replace("postgres://", "postgresql+psycopg://", 1)
    elif value.startswith("postgresql://"):
        value = value.replace("postgresql://", "postgresql+psycopg://", 1)
    return value


def build_engine():
    database_url = _normalize_database_url(settings.database_url)
    try:
        url = make_url(database_url)
    except Exception as error:
        scheme = database_url.split("://", 1)[0] if "://" in database_url else "<missing-scheme>"
        raise RuntimeError(
            f"Invalid DATABASE_URL (length={len(database_url)}, scheme={scheme!r}). "
            "Check Render Environment Variables and paste only the postgresql://... URI without quotes or key prefix."
        ) from error
    connect_args = {}
    if url.get_backend_name().startswith("postgresql"):
        connect_args["connect_timeout"] = 3
        # Supabase's transaction pooler (port 6543) can't keep server-side prepared statements across connections.
        connect_args["prepare_threshold"] = None

    return create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
    )


engine = build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
