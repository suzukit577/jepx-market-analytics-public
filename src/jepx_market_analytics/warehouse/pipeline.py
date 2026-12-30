"""Aggregate pinned JEPX data and save DuckDB and reproduction details."""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    write_json,
    write_rows,
)
from jepx_market_analytics.data.area_energy import AreaEnergySnapshot, load_area_energy_snapshot
from jepx_market_analytics.data.contracts import SourceRecord
from jepx_market_analytics.data.interconnector_config import InterconnectorDataConfig
from jepx_market_analytics.data.interconnector_source import InterconnectorSourceRecord
from jepx_market_analytics.data.market import MarketTable, load_market_data
from jepx_market_analytics.data.outage import OutageSnapshot, load_outage_snapshot
from jepx_market_analytics.data.price_sensitivity import (
    PriceSensitivityTable,
    load_price_sensitivity,
)
from jepx_market_analytics.warehouse.area_energy_database import append_area_energy_snapshot
from jepx_market_analytics.warehouse.area_energy_metrics import summarize_area_energy
from jepx_market_analytics.warehouse.config import (
    load_market_area_energy_source,
    load_market_interconnector_mapping,
    load_market_interconnector_source,
    load_market_price_sensitivity_source,
    load_market_source,
    load_warehouse_config,
)
from jepx_market_analytics.warehouse.contract import WAREHOUSE_CONTRACT_VERSION
from jepx_market_analytics.warehouse.gold import create_gold_views
from jepx_market_analytics.warehouse.interconnector.boundary import (
    append_interconnector_boundaries,
)
from jepx_market_analytics.warehouse.interconnector.database import append_interconnector_flow
from jepx_market_analytics.warehouse.interconnector.gold import create_interconnector_views
from jepx_market_analytics.warehouse.interconnector.mapping_config import (
    InterconnectorMappingConfig,
)
from jepx_market_analytics.warehouse.interconnector.metrics import (
    InterconnectorSourceSummary,
    summarize_interconnector_sources,
)
from jepx_market_analytics.warehouse.interconnector.state import (
    create_interconnector_market_state,
)
from jepx_market_analytics.warehouse.interconnector.state_metrics import (
    InterconnectorBoundarySummary,
    InterconnectorMarketStateSummary,
    summarize_interconnector_market_state,
)
from jepx_market_analytics.warehouse.manifest import build_input_manifest
from jepx_market_analytics.warehouse.market_database import build_market_database
from jepx_market_analytics.warehouse.market_gold import create_market_views
from jepx_market_analytics.warehouse.market_metrics import (
    summarize_areas,
    summarize_market,
    summarize_months,
)
from jepx_market_analytics.warehouse.outage_database import append_outage_snapshot
from jepx_market_analytics.warehouse.outage_market_metrics import compare_outage_start_days
from jepx_market_analytics.warehouse.outage_metrics import summarize_outage_areas, summarize_outages
from jepx_market_analytics.warehouse.public_config import (
    load_public_sources,
    load_public_warehouse_config,
)
from jepx_market_analytics.warehouse.public_manifest import build_public_input_manifest
from jepx_market_analytics.warehouse.publisher import publish_market_warehouse, warehouse_dir_for
from jepx_market_analytics.warehouse.sensitivity_database import append_price_sensitivity
from jepx_market_analytics.warehouse.sensitivity_gold import create_price_sensitivity_views
from jepx_market_analytics.warehouse.sensitivity_metrics import summarize_price_sensitivity
from jepx_market_analytics.warehouse.validation import inspect_market_warehouse

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _SharedWarehouseBuild:
    """Store common market build results for public and local profiles."""

    interconnector_records: list[InterconnectorSourceRecord]
    interconnector_summary: InterconnectorSourceSummary
    state_summary: InterconnectorMarketStateSummary
    boundary_summary: tuple[InterconnectorBoundarySummary, ...]


def _build_shared_market_database(
    path: Path,
    market: MarketTable,
    market_records: list[SourceRecord],
    sensitivity: PriceSensitivityTable,
    sensitivity_records: list[SourceRecord],
    interconnector_source: InterconnectorDataConfig,
    mapping: InterconnectorMappingConfig,
    *,
    tolerance: float,
    congestion_threshold: float,
    outage: OutageSnapshot | None = None,
    area_energy: AreaEnergySnapshot | None = None,
) -> _SharedWarehouseBuild:
    """Share the build sequence and prepublication checks across input profiles."""
    build_market_database(path, market, market_records)
    append_price_sensitivity(path, sensitivity, sensitivity_records)
    if outage is not None:
        append_outage_snapshot(path, outage)
    if area_energy is not None:
        append_area_energy_snapshot(path, area_energy)
    interconnector_records = append_interconnector_flow(path, interconnector_source)
    create_market_views(path)
    if outage is not None:
        create_gold_views(path, include_area_energy=area_energy is not None)
    create_price_sensitivity_views(path)
    append_interconnector_boundaries(path, mapping)
    create_interconnector_views(path)
    create_interconnector_market_state(path, tolerance, congestion_threshold)
    validation = inspect_market_warehouse(path)
    write_json(path.parent / "warehouse_validation.json", validation.to_dict())
    # Keep failed runs incomplete and retain the current warehouse.
    validation.require_passed()
    state_summary, boundary_summary = summarize_interconnector_market_state(path)
    return _SharedWarehouseBuild(
        interconnector_records,
        summarize_interconnector_sources(interconnector_records),
        state_summary,
        boundary_summary,
    )


def build_market_warehouse(config_path: Path) -> Path:
    """Build the market database, descriptive statistics and input hash inventory."""
    started_at = datetime.now(UTC)
    config = load_warehouse_config(config_path)
    source = load_market_source(config)
    area_source = (
        load_market_area_energy_source(config)
        if config.area_energy_source_config is not None
        else None
    )
    sensitivity_source = load_market_price_sensitivity_source(config)
    interconnector_source = load_market_interconnector_source(config)
    interconnector_mapping = load_market_interconnector_mapping(config)
    full_table, records = load_market_data(source.data)
    table = full_table.between(config.analysis.delivery_start, config.analysis.delivery_end)
    full_sensitivity, sensitivity_records = load_price_sensitivity(sensitivity_source.data)
    sensitivity = full_sensitivity.between(
        config.analysis.delivery_start, config.analysis.delivery_end
    )
    outage = load_outage_snapshot(config.hjks)
    area_energy = load_area_energy_snapshot(area_source) if area_source is not None else None
    tolerance = config.analysis.basis_tolerance_yen_per_kwh
    market_summary = summarize_market(table, tolerance)
    area_summary = summarize_areas(table, tolerance)
    monthly_summary = summarize_months(table, tolerance)
    outage_summary = summarize_outages(
        outage, config.analysis.delivery_start, config.analysis.delivery_end
    )
    outage_area_summary = summarize_outage_areas(
        outage, config.analysis.delivery_start, config.analysis.delivery_end
    )
    outage_market_summary = compare_outage_start_days(table, outage)
    area_energy_summary = summarize_area_energy(area_energy) if area_energy is not None else None
    sensitivity_summary = summarize_price_sensitivity(table, sensitivity, tolerance)

    run = begin_artifact_run(
        config.output.run_dir,
        config.build_id,
        started_at=started_at,
    )
    run_id = run.run_id
    output = run.output
    extra_configs = {
        "source-config.toml": config.jepx_source_config,
        "price-sensitivity-source-config.toml": config.price_sensitivity_source_config,
        "interconnector-source-config.toml": config.interconnector_source_config,
        "interconnector-mapping-config.toml": config.interconnector_mapping_config,
    }
    if config.area_energy_source_config is not None:
        extra_configs["area-energy-source-config.toml"] = config.area_energy_source_config
    provenance = run.capture_provenance(config_path, extra_configs)
    write_rows(output / "market_intervals.csv", table.intervals)
    write_rows(output / "price_sensitivity_intervals.csv", sensitivity.intervals)
    write_rows(output / "area_summary.csv", area_summary)
    write_rows(output / "monthly_summary.csv", monthly_summary)
    write_rows(output / "unit_outage_events.csv", outage.events)
    if area_energy is not None:
        write_rows(output / "area_energy_intervals.csv", area_energy.intervals)
    write_rows(output / "outage_area_summary.csv", outage_area_summary)
    write_rows(output / "outage_start_day_comparison.csv", outage_market_summary)
    write_json(output / "market_summary.json", asdict(market_summary))
    write_json(output / "outage_summary.json", asdict(outage_summary))
    if area_energy_summary is not None:
        write_json(output / "area_energy_summary.json", asdict(area_energy_summary))
    write_json(output / "price_sensitivity_summary.json", asdict(sensitivity_summary))
    database = output / "market.duckdb"
    shared = _build_shared_market_database(
        database,
        table,
        records,
        sensitivity,
        sensitivity_records,
        interconnector_source.data,
        interconnector_mapping,
        tolerance=tolerance,
        congestion_threshold=config.analysis.congestion_threshold,
        outage=outage,
        area_energy=area_energy,
    )
    write_rows(output / "interconnector_boundary_summary.csv", shared.boundary_summary)
    write_json(output / "interconnector_summary.json", asdict(shared.interconnector_summary))
    write_json(output / "interconnector_market_state_summary.json", asdict(shared.state_summary))
    write_json(
        output / "input_manifest.json",
        build_input_manifest(
            table,
            records,
            outage,
            area_energy,
            sensitivity,
            sensitivity_records,
            shared.interconnector_records,
        ),
    )
    run.complete(
        {
            "build_id": config.build_id,
            "warehouse_contract_version": WAREHOUSE_CONTRACT_VERSION,
            **provenance,
            "area_energy_source_config_sha256": provenance.get("area_energy_source_config_sha256"),
            "market_summary": asdict(market_summary),
            "outage_summary": asdict(outage_summary),
            "area_energy_summary": (
                asdict(area_energy_summary) if area_energy_summary is not None else None
            ),
            "price_sensitivity_summary": asdict(sensitivity_summary),
            "interconnector_summary": asdict(shared.interconnector_summary),
            "interconnector_market_state_summary": asdict(shared.state_summary),
        }
    )
    current_database = publish_market_warehouse(output, warehouse_dir_for(config.output.run_dir))
    logger.info("Saved market analysis: run_id=%s", run_id)
    logger.info("Updated working DuckDB: path=%s", current_database)
    return output


def build_public_market_warehouse(config_path: Path) -> Path:
    """Run the shared market build with inputs cleared for publication."""
    started_at = datetime.now(UTC)
    config = load_public_warehouse_config(config_path)
    market_source, sensitivity_source, interconnector_source, mapping = load_public_sources(config)
    market_full, market_records = load_market_data(market_source.data)
    market = market_full.between(config.analysis.delivery_start, config.analysis.delivery_end)
    sensitivity_full, sensitivity_records = load_price_sensitivity(sensitivity_source.data)
    sensitivity = sensitivity_full.between(
        config.analysis.delivery_start, config.analysis.delivery_end
    )
    tolerance = config.analysis.basis_tolerance_yen_per_kwh
    market_summary = summarize_market(market, tolerance)
    area_summary = summarize_areas(market, tolerance)
    monthly_summary = summarize_months(market, tolerance)
    sensitivity_summary = summarize_price_sensitivity(market, sensitivity, tolerance)

    run = begin_artifact_run(config.output.run_dir, config.build_id, started_at=started_at)
    output = run.output
    source_paths = {
        "jepx-source-config.toml": config.jepx_source_config,
        "price-sensitivity-source-config.toml": config.price_sensitivity_source_config,
        "interconnector-source-config.toml": config.interconnector_source_config,
        "interconnector-mapping-config.toml": config.interconnector_mapping_config,
    }
    provenance = run.capture_provenance(config_path, source_paths)
    write_rows(output / "area_summary.csv", area_summary)
    write_rows(output / "monthly_summary.csv", monthly_summary)
    write_json(output / "market_summary.json", asdict(market_summary))
    write_json(output / "price_sensitivity_summary.json", asdict(sensitivity_summary))
    shared = _build_shared_market_database(
        output / "market.duckdb",
        market,
        market_records,
        sensitivity,
        sensitivity_records,
        interconnector_source.data,
        mapping,
        tolerance=tolerance,
        congestion_threshold=config.analysis.congestion_threshold,
    )
    write_json(output / "interconnector_summary.json", asdict(shared.interconnector_summary))
    write_json(output / "interconnector_market_state_summary.json", asdict(shared.state_summary))
    write_rows(output / "interconnector_boundary_summary.csv", shared.boundary_summary)
    write_json(
        output / "input_manifest.json",
        build_public_input_manifest(
            market,
            market_records,
            sensitivity,
            sensitivity_records,
            shared.interconnector_records,
        ),
    )
    run.complete(
        {
            "build_id": config.build_id,
            "warehouse_contract_version": WAREHOUSE_CONTRACT_VERSION,
            **provenance,
            "market_summary": asdict(market_summary),
            "price_sensitivity_summary": asdict(sensitivity_summary),
            "interconnector_summary": asdict(shared.interconnector_summary),
            "interconnector_market_state_summary": asdict(shared.state_summary),
        }
    )
    current = publish_market_warehouse(output, config.output.warehouse_dir)
    logger.info("Saved public market warehouse: run_id=%s, path=%s", run.run_id, current)
    return output
