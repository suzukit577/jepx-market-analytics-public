"""List JEPX and OCCTO input versions used in the public warehouse."""

from __future__ import annotations

from dataclasses import asdict

from jepx_market_analytics.data.contracts import SourceRecord
from jepx_market_analytics.data.interconnector_source import InterconnectorSourceRecord
from jepx_market_analytics.data.market import MarketTable
from jepx_market_analytics.data.price_sensitivity import PriceSensitivityTable


def build_public_input_manifest(
    market: MarketTable,
    market_records: list[SourceRecord],
    sensitivity: PriceSensitivityTable,
    sensitivity_records: list[SourceRecord],
    interconnector_records: list[InterconnectorSourceRecord],
) -> dict[str, object]:
    """Summarize versions and information availability for three public result datasets."""
    return {
        "providers": ["JEPX", "OCCTO"],
        "jepx_source_snapshots": [asdict(record) for record in market_records],
        "price_sensitivity_source_snapshots": [asdict(record) for record in sensitivity_records],
        "interconnector_source_snapshots": [asdict(record) for record in interconnector_records],
        "first_delivery_start": market.intervals[0].delivery_start,
        "last_delivery_start": market.intervals[-1].delivery_start,
        "market_intervals": len(market.intervals),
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
