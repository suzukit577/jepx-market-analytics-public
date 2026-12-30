"""Read all numeric fields from a verified JEPX spot market CSV."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date, datetime

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.data.config import JepxDataConfig
from jepx_market_analytics.data.contracts import DataError, SourceRecord
from jepx_market_analytics.data.jepx_snapshot import verify_jepx_payload
from jepx_market_analytics.data.price import parse_annual_csv


@dataclass(frozen=True)
class MarketInterval:
    """Represent a validated half-hour result with prices and bid volumes."""

    delivery_start: datetime
    sell_bid_mwh: float
    buy_bid_mwh: float
    matched_mwh: float
    system_price_yen_per_kwh: float
    hokkaido_price_yen_per_kwh: float
    tohoku_price_yen_per_kwh: float
    tokyo_price_yen_per_kwh: float
    chubu_price_yen_per_kwh: float
    hokuriku_price_yen_per_kwh: float
    kansai_price_yen_per_kwh: float
    chugoku_price_yen_per_kwh: float
    shikoku_price_yen_per_kwh: float
    kyushu_price_yen_per_kwh: float
    block_sell_bid_mwh: float
    block_sell_matched_mwh: float
    block_buy_bid_mwh: float
    block_buy_matched_mwh: float
    available_at_assumed: datetime

    def area_price(self, area: str) -> float:
        """Reject unknown area IDs and return the requested area price."""
        if area not in AREA_IDS:
            raise ValueError(f"Unknown delivery area {area!r}.")
        return float(getattr(self, f"{area}_price_yen_per_kwh"))


@dataclass(frozen=True)
class MarketTable:
    """Represent complete JEPX market slots in chronological order."""

    intervals: tuple[MarketInterval, ...]

    def between(self, start: date, end: date) -> MarketTable:
        """Select an inclusive delivery date range and reject empty results."""
        selected = tuple(row for row in self.intervals if start <= row.delivery_start.date() <= end)
        if not selected:
            raise ValueError("Market analysis period contains no intervals.")
        return MarketTable(selected)


def parse_market_csv(
    payload: bytes,
    fiscal_year: int,
    encoding: str = "cp932",
    source_end: date | None = None,
) -> MarketTable:
    """Validate half-hour spacing before parsing every numeric field."""
    price_table = parse_annual_csv(payload, fiscal_year, encoding, source_end)
    reader = csv.reader(io.StringIO(payload.decode(encoding), newline=""), strict=True)
    next(reader)
    price_slots = (slot for day in sorted(price_table.days) for slot in price_table.days[day])
    intervals: list[MarketInterval] = []
    for row, price_slot in zip(reader, price_slots, strict=True):
        values = [float(value) for value in row[2:]]
        # Convert kWh per half-hour contract to MWh for comparison with grid data.
        volumes = [value / 1_000.0 for value in (*values[:3], *values[13:17])]
        intervals.append(
            MarketInterval(
                delivery_start=price_slot.delivery_start,
                sell_bid_mwh=volumes[0],
                buy_bid_mwh=volumes[1],
                matched_mwh=volumes[2],
                system_price_yen_per_kwh=values[3],
                hokkaido_price_yen_per_kwh=values[4],
                tohoku_price_yen_per_kwh=values[5],
                tokyo_price_yen_per_kwh=values[6],
                chubu_price_yen_per_kwh=values[7],
                hokuriku_price_yen_per_kwh=values[8],
                kansai_price_yen_per_kwh=values[9],
                chugoku_price_yen_per_kwh=values[10],
                shikoku_price_yen_per_kwh=values[11],
                kyushu_price_yen_per_kwh=values[12],
                block_sell_bid_mwh=volumes[3],
                block_sell_matched_mwh=volumes[4],
                block_buy_bid_mwh=volumes[5],
                block_buy_matched_mwh=volumes[6],
                available_at_assumed=price_slot.available_at_assumed,
            )
        )
    return MarketTable(tuple(intervals))


def load_market_data(config: JepxDataConfig) -> tuple[MarketTable, list[SourceRecord]]:
    """Load market data while preserving downloaded bytes."""
    intervals: list[MarketInterval] = []
    records: list[SourceRecord] = []
    for year in config.fiscal_years:
        filename = config.file_template.format(fiscal_year=year)
        try:
            payload = (config.raw_dir / filename).read_bytes()
        except OSError as exc:
            message = f"Cannot read {filename}. Run the download command first."
            raise DataError(message) from exc
        # Record the snapshot parsed here independently of checks along other paths.
        snapshot, digest = verify_jepx_payload(payload, config, year, filename)
        end = config.source_end if year == config.fiscal_years[-1] else None
        annual = parse_market_csv(snapshot, year, config.encoding, end)
        intervals.extend(annual.intervals)
        records.append(SourceRecord(year, filename, digest, len(snapshot), len(annual.intervals)))
    return MarketTable(tuple(intervals)), records
