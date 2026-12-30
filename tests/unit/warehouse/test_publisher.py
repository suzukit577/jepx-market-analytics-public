"""Test the publication checks for the market warehouse."""

import hashlib
import json
from pathlib import Path

import duckdb
import pytest

from jepx_market_analytics.warehouse.contract import WAREHOUSE_CONTRACT_VERSION
from jepx_market_analytics.warehouse.publisher import (
    load_market_catalog,
    publish_market_warehouse,
)


def _sha256(path: Path) -> str:
    """Hash test artifacts using the production metadata format."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_publisher_rejects_failed_warehouse_validation(tmp_path: Path) -> None:
    """Block runs that fail contracts even when hashes match."""
    run = tmp_path / "run"
    run.mkdir()
    database = run / "market.duckdb"
    database.write_bytes(b"placeholder")
    validation = run / "warehouse_validation.json"
    validation.write_text(
        json.dumps(
            {
                "warehouse_contract_version": WAREHOUSE_CONTRACT_VERSION,
                "passed": False,
                "checks": [],
            }
        ),
        encoding="utf-8",
    )
    (run / "run.json").write_text(
        json.dumps(
            {
                "run_id": "failed-run",
                "warehouse_contract_version": WAREHOUSE_CONTRACT_VERSION,
                "artifact_sha256": {
                    database.name: _sha256(database),
                    validation.name: _sha256(validation),
                },
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="validation has not passed"):
        publish_market_warehouse(run, tmp_path / "warehouse")
    assert not (tmp_path / "warehouse" / "market.duckdb").exists()


def _completed_run(root: Path, name: str, value: int, *, passed: bool = True) -> Path:
    """Create a synthetic database and completion record to isolate publisher behavior."""
    run = root / name
    run.mkdir()
    database = run / "market.duckdb"
    query_create = """
        CREATE TABLE observation (
            observation_id INTEGER PRIMARY KEY
            , value INTEGER NOT NULL
        )
        ;
    """
    query_insert = """
        INSERT INTO observation (observation_id, value)
        VALUES (?, ?)
        ;
    """
    with duckdb.connect(str(database)) as connection:
        connection.execute(query_create)
        connection.execute(query_insert, (1, value))
    validation = run / "warehouse_validation.json"
    validation.write_text(
        json.dumps(
            {
                "warehouse_contract_version": WAREHOUSE_CONTRACT_VERSION,
                "passed": passed,
                "checks": [],
            }
        ),
        encoding="utf-8",
    )
    (run / "run.json").write_text(
        json.dumps(
            {
                "run_id": name,
                "warehouse_contract_version": WAREHOUSE_CONTRACT_VERSION,
                "artifact_sha256": {
                    database.name: _sha256(database),
                    validation.name: _sha256(validation),
                },
            }
        ),
        encoding="utf-8",
    )
    return run


def test_republishing_completed_run_preserves_database_contents(tmp_path: Path) -> None:
    """Preserve logical contents and input versions when republishing the same run."""
    run = _completed_run(tmp_path, "completed", 10)
    warehouse = tmp_path / "warehouse"
    publish_market_warehouse(run, warehouse)
    before = load_market_catalog(warehouse)

    publish_market_warehouse(run, warehouse)

    after = load_market_catalog(warehouse)
    assert after.run_id == before.run_id
    assert after.source_run == before.source_run
    assert after.database_sha256 == before.database_sha256
    assert after.database_fingerprint == before.database_fingerprint
    assert after.database.read_bytes() == (run / "market.duckdb").read_bytes()


def test_failed_validation_preserves_existing_release(tmp_path: Path) -> None:
    """Keep the current version and register intact when a new version fails quality checks."""
    previous = _completed_run(tmp_path, "previous", 10)
    rejected = _completed_run(tmp_path, "rejected", 20, passed=False)
    warehouse = tmp_path / "warehouse"
    publish_market_warehouse(previous, warehouse)
    before_database = (warehouse / "market.duckdb").read_bytes()
    before_metadata = (warehouse / "current.json").read_bytes()

    with pytest.raises(ValueError, match="validation has not passed"):
        publish_market_warehouse(rejected, warehouse)

    assert (warehouse / "market.duckdb").read_bytes() == before_database
    assert (warehouse / "current.json").read_bytes() == before_metadata
    assert load_market_catalog(warehouse).run_id == "previous"


@pytest.mark.parametrize("failed_target", ["market.duckdb", "current.json"])
def test_interrupted_publication_can_be_retried(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failed_target: str
) -> None:
    """
    Check that failures around replacement preserve old data or block reads until republication.
    """
    previous = _completed_run(tmp_path, "previous", 10)
    replacement = _completed_run(tmp_path, "replacement", 20)
    warehouse = tmp_path / "warehouse"
    publish_market_warehouse(previous, warehouse)
    previous_catalog = load_market_catalog(warehouse)
    previous_metadata = (warehouse / "current.json").read_bytes()
    original_replace = Path.replace

    def fail_at_selected_target(path: Path, target: str | Path) -> Path:
        """Simulate a write failure only at the chosen replacement boundary."""
        if Path(target) == warehouse / failed_target:
            raise OSError("injected publication failure")
        return original_replace(path, target)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", fail_at_selected_target)
        with pytest.raises(OSError, match="injected publication failure"):
            publish_market_warehouse(replacement, warehouse)

    assert (warehouse / "current.json").read_bytes() == previous_metadata
    if failed_target == "market.duckdb":
        assert load_market_catalog(warehouse) == previous_catalog
    else:
        assert (warehouse / "market.duckdb").read_bytes() == (
            replacement / "market.duckdb"
        ).read_bytes()
        with pytest.raises(ValueError, match="does not match its catalog hash"):
            load_market_catalog(warehouse)
    assert not list(warehouse.glob(".market-*.duckdb"))
    assert not list(warehouse.glob(".current-*.json"))

    publish_market_warehouse(replacement, warehouse)

    recovered = load_market_catalog(warehouse)
    assert recovered.run_id == "replacement"
    assert recovered.database_sha256 == _sha256(replacement / "market.duckdb")
    assert recovered.database_fingerprint != previous_catalog.database_fingerprint
