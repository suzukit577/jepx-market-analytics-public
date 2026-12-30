"""Rebuild the market DuckDB from synthetic inputs cleared for publication."""

import json
from pathlib import Path

import duckdb
import pytest

from jepx_market_analytics.warehouse.contract import WAREHOUSE_CONTRACT_VERSION
from jepx_market_analytics.warehouse.pipeline import build_public_market_warehouse
from jepx_market_analytics.warehouse.public_config import load_public_warehouse_config
from jepx_market_analytics.warehouse.publisher import load_market_catalog
from jepx_market_analytics.warehouse.validation import inspect_market_warehouse


def test_public_profile_excludes_local_only_sources(
    public_warehouse_config_path: Path,
) -> None:
    """Register only JEPX and OCCTO without creating local-only tables."""
    output = build_public_market_warehouse(public_warehouse_config_path)
    manifest = json.loads((output / "input_manifest.json").read_text(encoding="utf-8"))
    assert manifest["providers"] == ["JEPX", "OCCTO"]
    assert "hjks_source_snapshot" not in manifest
    assert "area_energy_source_snapshot" not in manifest

    query_sources = """
        SELECT provider, dataset
        FROM bronze.source_snapshot
        ORDER BY provider ASC, dataset ASC
        ;
    """
    query_optional = """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_name IN ('unit_outage_event', 'area_energy_interval')
        ORDER BY table_name ASC
        ;
    """
    with duckdb.connect(str(output / "market.duckdb"), read_only=True) as connection:
        assert connection.execute(query_sources).fetchall() == [
            ("JEPX", "price_sensitivity"),
            ("JEPX", "spot_summary"),
            ("OCCTO", "interconnector_flow_actual"),
        ]
        assert connection.execute(query_optional).fetchall() == []

    config = load_public_warehouse_config(public_warehouse_config_path)
    catalog = load_market_catalog(config.output.warehouse_dir)
    assert catalog.database.is_file()
    assert catalog.run_id.startswith("public-market-v1-")
    assert catalog.warehouse_contract_version == WAREHOUSE_CONTRACT_VERSION
    validation = json.loads((output / "warehouse_validation.json").read_text(encoding="utf-8"))
    assert validation["warehouse_contract_version"] == WAREHOUSE_CONTRACT_VERSION
    assert validation["passed"] is True

    # Detect broken lineage beyond table constraints in prepublication checks.
    with duckdb.connect(str(output / "market.duckdb")) as connection:
        query_break_lineage = """
            UPDATE
                silver.market_interval
            SET
                source_snapshot_id = 'missing-snapshot'
            WHERE
                delivery_start = (SELECT min(delivery_start) FROM silver.market_interval)
            ;
        """
        connection.execute(query_break_lineage)
    invalid_report = inspect_market_warehouse(output / "market.duckdb")
    assert invalid_report.passed is False
    assert any(
        check.name == "silver_bronze_lineage" and not check.passed
        for check in invalid_report.checks
    )
    with pytest.raises(ValueError, match="silver_bronze_lineage"):
        invalid_report.require_passed()
