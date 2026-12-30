"""Test timestamps, completeness and configuration for OCCTO interconnector flows."""

import csv
import hashlib
import io
from datetime import date, datetime
from pathlib import Path

import pytest

from jepx_market_analytics.data.contracts import JST, DataError
from jepx_market_analytics.data.interconnector import parse_interconnector_csv
from jepx_market_analytics.data.interconnector_config import load_interconnector_source_config
from tests.interconnector_helpers import make_interconnector_csv


def _rows(payload: bytes) -> list[list[str]]:
    """Convert the synthetic CSV back to a matrix to introduce defects."""
    return list(csv.reader(io.StringIO(payload.decode("cp932"))))


def _payload(rows: list[list[str]]) -> bytes:
    """Encode the modified matrix with the original CSV encoding."""
    output = io.StringIO(newline="")
    csv.writer(output).writerows(rows)
    return output.getvalue().encode("cp932")


def test_parses_five_minute_end_labels_and_market_slots() -> None:
    payload = make_interconnector_csv()

    table = parse_interconnector_csv(payload, date(2025, 4, 1), date(2025, 4, 1))

    assert len(table.intervals) == 288
    assert table.source_rows == 288
    assert table.empty_rows == 0
    assert table.incomplete_groups == 0
    assert table.missing_grid_rows == 0
    assert table.intervals[0].interval_start == datetime(2025, 4, 1, tzinfo=JST)
    assert table.intervals[0].market_interval_start == datetime(2025, 4, 1, tzinfo=JST)
    assert table.intervals[-1].interval_start == datetime(2025, 4, 1, 23, 55, tzinfo=JST)
    assert table.intervals[-1].market_interval_start == datetime(2025, 4, 1, 23, 30, tzinfo=JST)
    assert table.intervals[0].reverse_operating_capacity_mw == -900.0


@pytest.mark.parametrize("mutation", ["header", "duplicate", "capacity_sign"])
def test_rejects_schema_and_grid_violations(mutation: str) -> None:
    rows = _rows(make_interconnector_csv())
    if mutation == "header":
        rows[0][3] = "容量"
    elif mutation == "duplicate":
        rows.append(rows[1])
    else:
        rows[1][4] = "900"

    with pytest.raises(DataError):
        parse_interconnector_csv(
            _payload(rows),
            date(2025, 4, 1),
            date(2025, 4, 1),
            expected_codes={"01"},
        )


def test_preserves_partial_missing_numeric_values() -> None:
    rows = _rows(make_interconnector_csv())
    rows[1][13] = ""

    table = parse_interconnector_csv(_payload(rows), date(2025, 4, 1), date(2025, 4, 1))

    assert table.intervals[0].actual_flow_mw is None
    rows[1][12] = ""
    table = parse_interconnector_csv(_payload(rows), date(2025, 4, 1), date(2025, 4, 1))
    assert table.intervals[0].reverse_planned_flow_mw is None


def test_accepts_missing_grid_rows_and_records_quality_flags() -> None:
    rows = _rows(make_interconnector_csv())
    partial = [rows[0], *rows[100:]]

    table = parse_interconnector_csv(_payload(partial), date(2025, 4, 1), date(2025, 4, 1))

    assert table.source_rows == 189
    assert table.incomplete_groups == 1
    assert table.missing_grid_rows == 99

    rows = _rows(make_interconnector_csv())
    del rows[24]
    table = parse_interconnector_csv(_payload(rows), date(2025, 4, 1), date(2025, 4, 1))
    assert table.incomplete_groups == 1
    assert table.missing_grid_rows == 1


def test_excludes_all_empty_source_row_from_validated_intervals() -> None:
    rows = _rows(make_interconnector_csv())
    rows[1][3:] = [""] * 13

    table = parse_interconnector_csv(_payload(rows), date(2025, 4, 1), date(2025, 4, 1))

    assert table.source_rows == 288
    assert table.empty_rows == 1
    assert len(table.intervals) == 287


def test_loads_monthly_pinned_configuration(tmp_path: Path) -> None:
    payload = make_interconnector_csv()
    digest = hashlib.sha256(payload).hexdigest()
    config = tmp_path / "occto.toml"
    config.write_text(
        "\n".join(
            (
                'source_id = "occto-test"',
                "",
                "[data]",
                'raw_dir = "raw"',
                'file_template = "interconnector_flow_{year_month}.csv"',
                'start_date = "2025-04-01"',
                'end_date = "2025-04-01"',
                'encoding = "cp932"',
                'interconnector_codes = ["01"]',
                "request_delay_seconds = 1.0",
                "",
                "[data.expected_sha256]",
                f'"2025-04" = "{digest}"',
            )
        )
        + "\n",
        encoding="utf-8",
    )

    loaded = load_interconnector_source_config(config)

    assert loaded.data.filename("2025-04") == "interconnector_flow_202504.csv"
    assert loaded.data.raw_dir == (tmp_path / "raw").resolve()
