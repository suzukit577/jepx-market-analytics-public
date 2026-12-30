"""Test logical DuckDB fingerprints."""

from pathlib import Path

import duckdb
import pytest

from jepx_market_analytics.core.config import ConfigError, verify_database_fingerprint
from jepx_market_analytics.core.database_fingerprint import database_content_fingerprint


def _write_database(path: Path, *, downloaded_at: str, value: float) -> None:
    """Build a minimal DuckDB with separate retrieval times and analytical values."""
    query_schema = "CREATE SCHEMA silver;"
    query_table = """
        CREATE TABLE silver.example (
            delivery_date DATE NOT NULL
            , value DOUBLE NOT NULL
            , downloaded_at TIMESTAMPTZ NOT NULL
        )
        ;
    """
    query_insert = """
        INSERT INTO silver.example (delivery_date, value, downloaded_at)
        VALUES (DATE '2026-10-03', ?, ?)
        ;
    """
    with duckdb.connect(str(path)) as connection:
        connection.execute(query_schema)
        connection.execute(query_table)
        connection.execute(query_insert, (value, downloaded_at))


def test_fingerprint_ignores_acquisition_time(tmp_path: Path) -> None:
    """Keep the same input version when only retrieval time changes."""
    first = tmp_path / "first.duckdb"
    second = tmp_path / "second.duckdb"
    _write_database(first, downloaded_at="2026-10-03T00:00:00Z", value=12.5)
    _write_database(second, downloaded_at="2026-10-04T00:00:00Z", value=12.5)

    assert database_content_fingerprint(first) == database_content_fingerprint(second)


def test_fingerprint_changes_with_analytical_value(tmp_path: Path) -> None:
    """Detect changed analytical values even when the schema is identical."""
    first = tmp_path / "first.duckdb"
    second = tmp_path / "second.duckdb"
    _write_database(first, downloaded_at="2026-10-03T00:00:00Z", value=12.5)
    _write_database(second, downloaded_at="2026-10-03T00:00:00Z", value=12.6)

    assert database_content_fingerprint(first) != database_content_fingerprint(second)


def test_shared_verifier_accepts_only_the_expected_database_contents(tmp_path: Path) -> None:
    """Check consistent file existence and logical version validation across configurations."""
    database = tmp_path / "market.duckdb"
    _write_database(database, downloaded_at="2026-10-03T00:00:00Z", value=12.5)
    expected = database_content_fingerprint(database)

    verify_database_fingerprint(database, expected, label="Test")
    with pytest.raises(ConfigError, match="Content fingerprint mismatch"):
        verify_database_fingerprint(database, "0" * 64, label="Test")
    with pytest.raises(ConfigError, match="does not exist"):
        verify_database_fingerprint(tmp_path / "missing.duckdb", expected, label="Test")
