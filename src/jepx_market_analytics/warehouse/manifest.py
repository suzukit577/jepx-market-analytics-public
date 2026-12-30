"""List public input versions loaded into the market DuckDB."""

from __future__ import annotations

from dataclasses import asdict

from jepx_market_analytics.data.area_energy import AreaEnergySnapshot
from jepx_market_analytics.data.contracts import SourceRecord
from jepx_market_analytics.data.interconnector_source import InterconnectorSourceRecord
from jepx_market_analytics.data.market import MarketTable
from jepx_market_analytics.data.outage import OutageSnapshot
from jepx_market_analytics.data.price_sensitivity import PriceSensitivityTable


def build_input_manifest(
    table: MarketTable,
    records: list[SourceRecord],
    outage: OutageSnapshot,
    area_energy: AreaEnergySnapshot | None,
    sensitivity: PriceSensitivityTable,
    sensitivity_records: list[SourceRecord],
    interconnector_records: list[InterconnectorSourceRecord],
) -> dict[str, object]:
    """Pair input bytes with the range of known publication times."""
    manifest: dict[str, object] = {
        "provider": "JEPX",
        "dataset": "spot_summary",
        "source_url": "https://www.jepx.jp/electricpower/market-data/spot/",
        "jepx_source_snapshots": [asdict(record) for record in records],
        "price_sensitivity_source_snapshots": [asdict(record) for record in sensitivity_records],
        "interconnector_source_snapshots": [asdict(record) for record in interconnector_records],
        "hjks_source_snapshot": {
            "filename": outage.filename,
            "sha256": outage.sha256,
            "bytes": outage.bytes,
            "rows": len(outage.events),
            "downloaded_at": outage.downloaded_at,
            "source_url": "https://hjks.jepx.or.jp/hjks/outages",
        },
        "first_delivery_start": table.intervals[0].delivery_start,
        "last_delivery_start": table.intervals[-1].delivery_start,
        "intervals": len(table.intervals),
        "price_sensitivity_intervals": len(sensitivity.intervals),
        "jepx_availability": {
            "release_timestamp_recorded": False,
            "basis": "assumed_delivery_day_start",
        },
        "price_sensitivity_availability": {
            "release_timestamp_recorded": False,
            "basis": "assumed_delivery_day_end",
        },
        "interconnector_availability": {
            "release_timestamp_recorded": False,
            "basis": "retrieved_snapshot_only",
        },
    }
    if area_energy is not None:
        # Register only authorized local inputs without hard-coding providers or URLs.
        manifest["area_energy_source_snapshot"] = {
            "area_id": area_energy.area_id,
            "period": area_energy.year_month,
            "filename": area_energy.filename,
            "sha256": area_energy.sha256,
            "bytes": area_energy.bytes,
            "rows": len(area_energy.intervals),
            "downloaded_at": area_energy.downloaded_at,
            "release_timestamp_recorded": False,
        }
    return manifest
