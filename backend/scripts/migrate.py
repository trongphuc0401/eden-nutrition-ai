"""Create tables and apply SQL migrations. Safe to re-run; used as Render's pre-deploy command."""
from pathlib import Path
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(BACKEND_ROOT))

from app.database import engine
from scripts.init_db import main as init_db

MIGRATIONS_DIR = BACKEND_ROOT / "migrations"


def main() -> None:
    """Apply every migration (each file is idempotent). `--keep-going` is used at container start: a failing
    file is reported and the rest still run, so the API boots and the newest schema changes still land."""
    keep_going = "--keep-going" in sys.argv
    failed: list[str] = []
    try:
        init_db()
    except Exception as error:  # noqa: BLE001 - reported, then decided by --keep-going
        if not keep_going:
            raise
        print(f"init_db failed: {type(error).__name__}: {error}")
        failed.append("init_db")
    for migration in sorted(MIGRATIONS_DIR.glob("*.sql")):
        print(f"Applying {migration.name}")
        try:
            with engine.begin() as connection:
                connection.exec_driver_sql(migration.read_text(encoding="utf-8"))
        except Exception as error:  # noqa: BLE001
            if not keep_going:
                raise
            print(f"  FAILED {migration.name}: {type(error).__name__}: {str(error).splitlines()[0][:300]}")
            failed.append(migration.name)
    print(f"Migrations applied{' with failures: ' + ', '.join(failed) if failed else '.'}")


if __name__ == "__main__":
    main()
