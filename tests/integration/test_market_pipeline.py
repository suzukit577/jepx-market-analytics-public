"""Check market DuckDB and aggregates against pinned synthetic inputs."""

import json
from pathlib import Path

import pytest

from jepx_market_analytics.cli import main
from jepx_market_analytics.warehouse.pipeline import build_market_warehouse
from jepx_market_analytics.warehouse.publisher import warehouse_dir_for
from jepx_market_analytics.warehouse.status import load_market_warehouse_status
from tests.warehouse_assertions import assert_market_database_contents


def test_market_pipeline_builds_consistent_database_and_exports(
    warehouse_config_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    output = build_market_warehouse(warehouse_config_path)
    summary = json.loads((output / "market_summary.json").read_text(encoding="utf-8"))
    run = json.loads((output / "run.json").read_text(encoding="utf-8"))
    area_energy = json.loads((output / "area_energy_summary.json").read_text(encoding="utf-8"))
    sensitivity = json.loads(
        (output / "price_sensitivity_summary.json").read_text(encoding="utf-8")
    )
    manifest = json.loads((output / "input_manifest.json").read_text(encoding="utf-8"))
    assert summary["intervals"] == 366 * 48
    assert summary["delivery_start_date"] == "2023-04-01"
    assert summary["delivery_end_date"] == "2024-03-31"
    assert "market.duckdb" in run["artifact_sha256"]
    assert area_energy["intervals"] == 29 * 3 * 48
    assert area_energy["dayahead_origin_eligible_intervals"] == 0
    assert sensitivity["intervals"] == 366 * 48
    assert sensitivity["system_price_difference_intervals"] == 0
    assert manifest["jepx_availability"] == {
        "release_timestamp_recorded": False,
        "basis": "assumed_delivery_day_start",
    }
    assert manifest["price_sensitivity_availability"] == {
        "release_timestamp_recorded": False,
        "basis": "assumed_delivery_day_end",
    }
    assert manifest["area_energy_source_snapshot"]["release_timestamp_recorded"] is False
    assert manifest["interconnector_availability"] == {
        "release_timestamp_recorded": False,
        "basis": "retrieved_snapshot_only",
    }
    assert_market_database_contents(output / "market.duckdb")

    warehouse_dir = warehouse_dir_for(output.parent)
    status = load_market_warehouse_status(warehouse_dir)
    assert status.run_id == run["run_id"]
    assert status.database_sha256 == run["artifact_sha256"]["market.duckdb"]
    assert status.warehouse_contract_version == run["warehouse_contract_version"]
    sources = [
        (source.provider, source.dataset, source.filename, source.rows) for source in status.sources
    ]
    assert sources == [
        ("Authorized Local Fixture", "area_demand_generation", "AREA_202402.zip", 29 * 3 * 48),
        ("JEPX", "price_sensitivity", "virtualprice_2023.csv", 366 * 48),
        ("JEPX", "spot_summary", "spot_summary_2023.csv", 366 * 48),
        ("JEPX HJKS", "outages", "outages.csv", 4),
        ("OCCTO", "interconnector_flow_actual", "interconnector_flow_202403.csv", 288),
    ]
    assert status.row_counts == {
        "source_snapshots": 5,
        "market_intervals": 366 * 48,
        "price_sensitivity_intervals": 366 * 48,
        "outage_rows": 4,
        "latest_outage_events": 3,
        "daily_market_rows": 366,
        "daily_outage_rows": 3,
        "area_energy_rows": 29 * 3 * 48,
        "daily_area_energy_rows": 29 * 3,
        "daily_price_sensitivity_rows": 366,
        "interconnector_flow_rows": 288,
        "interconnector_market_rows": 48,
        "interconnector_market_state_rows": 48,
        "interconnector_boundaries": 13,
    }
    assert main(["data-status", str(warehouse_config_path)]) == 0
    output_text = capsys.readouterr().out
    assert f"run_id: {run['run_id']}" in output_text
    assert "JEPX/spot_summary/FY2023: spot_summary_2023.csv" in output_text
    assert "JEPX/price_sensitivity/FY2023: virtualprice_2023.csv" in output_text
    assert "market_intervals: 17568" in output_text

    # Report a register mismatch before opening a modified database for inspection.
    with status.database.open("ab") as database:
        database.write(b"corrupt")
    with pytest.raises(ValueError, match="catalog hash"):
        load_market_warehouse_status(warehouse_dir)
