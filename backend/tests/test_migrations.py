"""Migrations run through psycopg's exec_driver_sql, which treats a bare % as a parameter placeholder."""
from pathlib import Path

import pytest
from psycopg._queries import PostgresQuery
from psycopg.adapt import Transformer

MIGRATIONS = sorted((Path(__file__).resolve().parents[1] / "migrations").glob("*.sql"))


@pytest.mark.parametrize("migration", MIGRATIONS, ids=lambda path: path.name)
def test_migration_has_no_placeholder_characters(migration: Path) -> None:
    PostgresQuery(Transformer()).convert(migration.read_text(encoding="utf-8"), ())
