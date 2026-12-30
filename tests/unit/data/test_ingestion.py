"""Verify fiscal-year half-hour spacing and preservation of original downloads."""

import csv
import io
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from jepx_market_analytics.data.config import JepxDataConfig, load_jepx_source_config
from jepx_market_analytics.data.contracts import JST, DataError
from jepx_market_analytics.data.jepx import write_normalized
from jepx_market_analytics.data.market import load_market_data
from jepx_market_analytics.data.price import (
    PriceSlot,
    PriceTable,
    load_prices,
    parse_annual_csv,
)


def test_fiscal_grid_and_separate_availability(annual_csv: bytes, tmp_path: Path) -> None:
    table = parse_annual_csv(annual_csv, 2023)
    assert len(table.days) == 366
    assert date(2024, 2, 29) in table.days
    first = table.days[date(2023, 4, 1)][0]
    last = table.days[date(2024, 3, 31)][-1]
    assert first.delivery_start == datetime(2023, 4, 1, tzinfo=JST)
    assert last.delivery_start == datetime(2024, 3, 31, 23, 30, tzinfo=JST)
    assert first.price_yen_per_kwh == 9.5
    assert last.available_at is None
    assert last.effective_available_at == datetime(2024, 3, 31, tzinfo=JST)
    output = tmp_path / "prices.csv"
    write_normalized(table, output)
    with output.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == 17568
    assert rows[-1]["delivery_start"] == "2024-03-31T23:30:00+09:00"
    assert rows[-1]["available_at"] == ""
    assert rows[-1]["available_at_assumed"] == "2024-03-31T00:00:00+09:00"
    assert rows[-1]["availability_basis"] == "assumed_delivery_day_start"


@pytest.mark.parametrize(
    "mutation",
    [
        "header",
        "missing",
        "duplicate",
        "unordered",
        "code_zero",
        "code_49",
        "wrong_date",
        "blank_price",
        "nan_price",
        "infinite_volume",
        "extra_column",
        "truncated",
        "extra_row",
    ],
)
def test_bad_csv_fails_without_repair(annual_csv: bytes, mutation: str) -> None:
    rows = list(csv.reader(io.StringIO(annual_csv.decode("cp932"))))
    # Stop ingestion on defects because sorting or filling gaps could conceal format changes.
    if mutation == "header":
        rows[0][5] = "price"
    elif mutation == "missing":
        del rows[24]
    elif mutation == "duplicate":
        rows[24] = rows[23].copy()
    elif mutation == "unordered":
        rows[1], rows[2] = rows[2], rows[1]
    elif mutation == "code_zero":
        rows[1][1] = "0"
    elif mutation == "code_49":
        rows[1][1] = "49"
    elif mutation == "wrong_date":
        rows[1][0] = "2024/04/01"
    elif mutation == "blank_price":
        rows[1][5] = ""
    elif mutation == "nan_price":
        rows[1][5] = "NaN"
    elif mutation == "infinite_volume":
        rows[1][2] = "inf"
    elif mutation == "extra_column":
        rows[1].append("1")
    elif mutation == "truncated":
        rows.pop()
    elif mutation == "extra_row":
        rows.append(rows[-1].copy())
    output = io.StringIO(newline="")
    csv.writer(output).writerows(rows)
    with pytest.raises(DataError):
        parse_annual_csv(output.getvalue().encode("cp932"), 2023)


def test_invalid_encoding_and_empty_response_fail() -> None:
    for payload in (b"\x81", b""):
        with pytest.raises(DataError):
            parse_annual_csv(payload, 2023)


def test_extreme_prices_are_retained(annual_csv: bytes) -> None:
    # Preserve finite extremes as modeling evidence during structural checks.
    payload = annual_csv.replace(b",9.50,", b",1000000.00,", 1)
    table = parse_annual_csv(payload, 2023)
    assert table.days[date(2023, 4, 1)][0].price_yen_per_kwh == 1000000.0


def test_hash_mismatch_fails_and_leaves_raw_untouched(jepx_source_config_path: Path) -> None:
    config = load_jepx_source_config(jepx_source_config_path)
    raw = config.data.raw_dir / "spot_summary_2023.csv"
    payload = raw.read_bytes() + b"\r\n"
    raw.write_bytes(payload)
    with pytest.raises(DataError, match="SHA-256"):
        load_prices(config.data)
    assert raw.read_bytes() == payload


def test_partial_year_ignores_later_appends(partial_jepx_config: JepxDataConfig) -> None:
    """Recover pinned first-day inputs after later appends to the fiscal-year CSV."""
    prices, price_records = load_prices(partial_jepx_config)
    market, market_records = load_market_data(partial_jepx_config)
    assert tuple(prices.days) == (date(2023, 4, 1),)
    assert len(market.intervals) == 48
    assert price_records == market_records
    assert price_records[0].sha256 == partial_jepx_config.expected_sha256["2023"]


def test_partial_year_rejects_revision_before_cutoff(
    partial_jepx_config: JepxDataConfig,
) -> None:
    """Reject edits to previously pinned rows when checking later appends."""
    raw = partial_jepx_config.raw_dir / "spot_summary_2023.csv"
    revised = raw.read_bytes().replace(b",9.50,", b",9.51,", 1)
    raw.write_bytes(revised)
    with pytest.raises(DataError, match="SHA-256"):
        load_prices(partial_jepx_config)


def test_measured_release_overrides_assumption(price_table: PriceTable) -> None:
    slot = price_table.days[date(2024, 1, 1)][0]
    measured = slot.available_at_assumed + timedelta(hours=12)
    assert replace(slot, available_at=measured).effective_available_at == measured


def test_price_table_requires_timezone_and_unique_full_grid(price_table: PriceTable) -> None:
    day = date(2024, 1, 1)
    slots = price_table.days[day]
    with pytest.raises(DataError, match="48 unique"):
        PriceTable({day: slots[:-1]})
    with pytest.raises(DataError, match="48 unique"):
        PriceTable({day: (slots[0], *slots[:-1])})
    with pytest.raises(DataError, match="timezone-aware"):
        PriceSlot(datetime(2024, 1, 1), 1.0, slots[0].available_at_assumed)
    with pytest.raises(DataError, match="30-minute"):
        replace(slots[0], delivery_start=slots[0].delivery_start + timedelta(minutes=1))
