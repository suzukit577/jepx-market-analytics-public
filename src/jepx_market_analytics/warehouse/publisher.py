"""Install the working market DuckDB at the configured path and verify its contents."""

from __future__ import annotations

import fcntl
import json
import os
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from jepx_market_analytics.core.artifacts import sha256_file, write_json
from jepx_market_analytics.core.database_fingerprint import database_content_fingerprint
from jepx_market_analytics.warehouse.contract import WAREHOUSE_CONTRACT_VERSION


@dataclass(frozen=True)
class MarketWarehouseCatalog:
    """Represent the verified identity of the working database."""

    run_id: str
    database: Path
    database_sha256: str
    database_fingerprint: str
    selected_at: str
    source_run: str
    warehouse_contract_version: int


def warehouse_dir_for(run_dir: Path) -> Path:
    """Locate the working database from the artifact and data destinations."""
    return run_dir.parent / "data" / "warehouse"


def _load_object(path: Path) -> dict[str, object]:
    """Read one JSON document and report format errors to the user."""
    try:
        value: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read warehouse metadata {path.name}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"Warehouse metadata {path.name} must contain a JSON object.")
    return value


def _required_text(record: dict[str, object], field: str, source: Path) -> str:
    """Require nonempty metadata fields and return their values."""
    value = record.get(field)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Warehouse metadata {source.name} has invalid {field}.")
    return value


@contextmanager
def _exclusive_publish_lock(warehouse_dir: Path) -> Iterator[None]:
    """Serialize publishers per destination to prevent interleaved database and register updates."""
    lock_path = warehouse_dir / ".publish.lock"
    with lock_path.open("a+b") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def publish_market_warehouse(run: Path, warehouse_dir: Path) -> Path:
    """Check the completed build and atomically replace the working copy."""
    database = run / "market.duckdb"
    run_metadata_path = run / "run.json"
    run_metadata = _load_object(run_metadata_path)
    run_id = _required_text(run_metadata, "run_id", run_metadata_path)
    artifact_hashes = run_metadata.get("artifact_sha256")
    if not isinstance(artifact_hashes, dict):
        raise ValueError("Market run metadata has no artifact hash index.")
    expected_hash = artifact_hashes.get(database.name)
    if not isinstance(expected_hash, str) or sha256_file(database) != expected_hash:
        raise ValueError("Market database does not match its completed run metadata.")
    if run_metadata.get("warehouse_contract_version") != WAREHOUSE_CONTRACT_VERSION:
        raise ValueError("Market run has an unsupported warehouse contract version.")
    validation_path = run / "warehouse_validation.json"
    expected_validation_hash = artifact_hashes.get(validation_path.name)
    if (
        not isinstance(expected_validation_hash, str)
        or not validation_path.is_file()
        or sha256_file(validation_path) != expected_validation_hash
    ):
        raise ValueError("Market run has no verified warehouse validation report.")
    validation = _load_object(validation_path)
    if (
        validation.get("warehouse_contract_version") != WAREHOUSE_CONTRACT_VERSION
        or validation.get("passed") is not True
    ):
        raise ValueError("Market warehouse contract validation has not passed.")
    database_fingerprint = database_content_fingerprint(database)

    warehouse_dir.mkdir(parents=True, exist_ok=True)
    with _exclusive_publish_lock(warehouse_dir):
        token = uuid4().hex
        temporary_database = warehouse_dir / f".market-{token}.duckdb"
        temporary_metadata = warehouse_dir / f".current-{token}.json"
        current_database = warehouse_dir / "market.duckdb"
        current_metadata = warehouse_dir / "current.json"
        try:
            shutil.copyfile(database, temporary_database)
            if sha256_file(temporary_database) != expected_hash:
                raise OSError("Copied market database failed its SHA-256 check.")
            # Use relative input references so the register remains portable.
            source_run = Path(os.path.relpath(run, warehouse_dir)).as_posix()
            write_json(
                temporary_metadata,
                {
                    "schema_version": 1,
                    "warehouse_contract_version": WAREHOUSE_CONTRACT_VERSION,
                    "run_id": run_id,
                    "selected_at": datetime.now(UTC).isoformat(),
                    "database": current_database.name,
                    "database_sha256": expected_hash,
                    "database_fingerprint": database_fingerprint,
                    "source_run": source_run,
                },
            )
            # Install the database first. An interruption leaves a detectable hash mismatch with the
            # old register.
            temporary_database.replace(current_database)
            temporary_metadata.replace(current_metadata)
        finally:
            temporary_database.unlink(missing_ok=True)
            temporary_metadata.unlink(missing_ok=True)
    return current_database


def load_market_catalog(warehouse_dir: Path) -> MarketWarehouseCatalog:
    """Check the working database identity without reading observation rows."""
    metadata_path = warehouse_dir / "current.json"
    metadata = _load_object(metadata_path)
    if metadata.get("schema_version") != 1:
        raise ValueError("Current market warehouse has an unsupported catalog version.")
    if metadata.get("warehouse_contract_version") != WAREHOUSE_CONTRACT_VERSION:
        raise ValueError("Current market warehouse has an unsupported contract version.")
    database_name = _required_text(metadata, "database", metadata_path)
    if Path(database_name).name != database_name:
        raise ValueError("Current market database must be inside the warehouse directory.")
    database = warehouse_dir / database_name
    expected_hash = _required_text(metadata, "database_sha256", metadata_path)
    if not database.is_file() or sha256_file(database) != expected_hash:
        raise ValueError("Current market database is missing or does not match its catalog hash.")
    return MarketWarehouseCatalog(
        run_id=_required_text(metadata, "run_id", metadata_path),
        database=database,
        database_sha256=expected_hash,
        database_fingerprint=_required_text(metadata, "database_fingerprint", metadata_path),
        selected_at=_required_text(metadata, "selected_at", metadata_path),
        source_run=_required_text(metadata, "source_run", metadata_path),
        warehouse_contract_version=WAREHOUSE_CONTRACT_VERSION,
    )
