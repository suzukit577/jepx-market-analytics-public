"""Add public fundamentals to a verified market database and publish a separate version."""

from __future__ import annotations

import shutil
from datetime import UTC, datetime
from pathlib import Path

from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    write_json,
)
from jepx_market_analytics.data.fundamentals_config import load_fundamentals_config
from jepx_market_analytics.warehouse.contract import WAREHOUSE_CONTRACT_VERSION
from jepx_market_analytics.warehouse.fundamentals.database import append_fundamentals
from jepx_market_analytics.warehouse.fundamentals.gold import create_fundamentals_views
from jepx_market_analytics.warehouse.fundamentals.validation import inspect_fundamentals
from jepx_market_analytics.warehouse.publisher import publish_market_warehouse
from jepx_market_analytics.warehouse.validation import inspect_market_warehouse


def build_fundamentals_warehouse(config_path: Path) -> Path:
    """Add four datasets to a copy and update the working version only after all checks pass."""
    started_at = datetime.now(UTC)
    config = load_fundamentals_config(config_path)
    run = begin_artifact_run(
        config.output.run_dir,
        config.analysis_id,
        started_at=started_at,
    )
    output = run.output
    provenance = run.capture_provenance(config_path)
    database = output / "market.duckdb"
    shutil.copyfile(config.base_database, database)

    inputs = append_fundamentals(
        database,
        config.demand.raw_dir,
        config.generation.raw_dir,
        config.weather.raw_dir,
        config.fuel_import.raw_dir,
        config.weather.station_id,
        config.weather.area_id,
    )
    create_fundamentals_views(database)
    market_validation = inspect_market_warehouse(database)
    fundamentals_validation = inspect_fundamentals(database)
    write_json(output / "warehouse_validation.json", market_validation.to_dict())
    write_json(output / "fundamentals_validation.json", fundamentals_validation)
    write_json(output / "input_manifest.json", {"snapshots": inputs})
    market_validation.require_passed()
    if fundamentals_validation["passed"] is not True:
        raise ValueError("Fundamentals warehouse validation failed.")

    run.complete(
        {
            "build_id": config.analysis_id,
            "warehouse_contract_version": WAREHOUSE_CONTRACT_VERSION,
            "base_database_fingerprint": config.base_database_fingerprint,
            **provenance,
        }
    )
    publish_market_warehouse(output, config.output.warehouse_dir)
    return output
