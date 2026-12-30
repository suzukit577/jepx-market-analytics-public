"""Test public archive boundaries and storage by purpose."""

import json
import os
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs

import pytest

from jepx_market_analytics.data.contracts import DataError
from jepx_market_analytics.data.jepx_archive import validate_csv_payload
from jepx_market_analytics.data.jma_archive import _validate_jma_forecast
from jepx_market_analytics.data.occto import OcctoBulkClient
from jepx_market_analytics.data.occto_archive import _periods, _validate_occto_csv
from jepx_market_analytics.data.occto_form import OcctoFormState
from jepx_market_analytics.data.raw_snapshot import (
    raw_snapshot_exists,
    save_raw_snapshot,
    snapshot_manifest_path,
    write_exclusive_bytes,
)


def test_jepx_archive_validates_utf8_daily_contract() -> None:
    columns = ("電力受渡日", "商品コード", "エリアグループ", "分断エリア連番")
    payload = (",".join(columns) + "\n20261003,1,システムプライス,\n").encode()

    header, rows = validate_csv_payload(
        payload,
        encoding="utf-8",
        minimum_columns=4,
        expected_columns=columns,
    )

    assert header == columns
    assert rows == 1


def test_jepx_archive_rejects_changed_daily_contract() -> None:
    payload = "電力受渡日,商品コード,変更列,分断エリア連番\n20261003,1,x,\n".encode()
    with pytest.raises(DataError, match="columns differ"):
        validate_csv_payload(
            payload,
            encoding="utf-8",
            minimum_columns=4,
            expected_columns=("電力受渡日", "商品コード", "エリアグループ", "分断エリア連番"),
        )


def test_occto_archive_accepts_header_only_sparse_dataset() -> None:
    header, rows, continuations = _validate_occto_csv("設備,開始日時,終了日時\n".encode("cp932"))
    assert header == ("設備", "開始日時", "終了日時")
    assert rows == 0
    assert continuations == 0


def test_occto_archive_counts_unquoted_fault_detail_continuations() -> None:
    payload = "設備,発生日時,詳細\nA,2026/10/01,1行目\n続き\n".encode("cp932")
    header, rows, continuations = _validate_occto_csv(payload, allow_continuations=True)
    assert header == ("設備", "発生日時", "詳細")
    assert rows == 1
    assert continuations == 1


def test_occto_archive_rejects_inconsistent_rows_outside_fault_data() -> None:
    payload = "設備,発生日時,詳細\nA,2026/10/01,1行目\n続き\n".encode("cp932")

    with pytest.raises(DataError, match="inconsistent row widths"):
        _validate_occto_csv(payload)


def test_occto_generic_selection_keeps_kind_dates_and_all_areas() -> None:
    html = b"""
    <form>
    <input name="ajaxToken" value="a">
    <input name="requestToken" value="r">
    <input name="transitionContextKey" value="c">
    <input type="radio" name="areaDataKnd" value="05">
    <input type="checkbox" name="hkd" value="01">
    <input type="checkbox" name="tko" value="03">
    </form>
    """
    client = OcctoBulkClient()
    client._state = OcctoFormState.from_html(html)

    client._select_area_data("05", date(2026, 10, 1), date(2026, 10, 3), ("01", "03"))
    encoded = parse_qs(client._require_state().encode().decode(), keep_blank_values=True)

    assert encoded["areaDataKnd"] == ["05"]
    assert encoded["areaNngpFrom"] == ["2026/10/01"]
    assert encoded["areaNngpTo"] == ["2026/10/03"]
    assert encoded["hkd"] == ["01"]
    assert encoded["tko"] == ["03"]


def test_occto_flow_archive_enforces_official_row_limit() -> None:
    client = OcctoBulkClient()
    codes = tuple(f"{value:02d}" for value in range(1, 12)) + ("14", "15")

    with pytest.raises(ValueError, match="150000-row limit"):
        client.download_interconnector_data(
            "11",
            date(2026, 1, 1),
            date(2026, 2, 10),
            codes,
        )


def test_archive_periods_cover_closed_window_without_overlap() -> None:
    periods = _periods(date(2025, 1, 1), date(2025, 1, 5), 2)
    assert periods == [
        (date(2025, 1, 1), date(2025, 1, 2)),
        (date(2025, 1, 3), date(2025, 1, 4)),
        (date(2025, 1, 5), date(2025, 1, 5)),
    ]


def test_jma_forecast_preserves_issued_at() -> None:
    payload = json.dumps(
        [
            {
                "reportDatetime": "2026-10-12T17:00:00+09:00",
                "timeSeries": [{"timeDefines": ["2026-10-13T00:00:00+09:00"]}],
            }
        ]
    ).encode()
    issued_at, series_count = _validate_jma_forecast(payload)
    assert issued_at.isoformat() == "2026-10-12T17:00:00+09:00"
    assert series_count == 1


def test_raw_snapshot_refuses_to_replace_different_bytes(tmp_path: Path) -> None:
    path = tmp_path / "source.csv"
    save_raw_snapshot(path, b"a,b\n1,2\n", metadata={"provider": "official"})

    with pytest.raises(DataError, match="different bytes"):
        save_raw_snapshot(path, b"a,b\n3,4\n", metadata={"provider": "official"})

    assert path.read_bytes() == b"a,b\n1,2\n"


def test_raw_snapshot_rechecks_manifest_hash(tmp_path: Path) -> None:
    path = tmp_path / "source.csv"
    save_raw_snapshot(path, b"a,b\n1,2\n", metadata={"provider": "official"})
    path.write_bytes(b"a,b\n3,4\n")

    with pytest.raises(DataError, match="manifest does not match"):
        raw_snapshot_exists(path)


def test_raw_snapshot_does_not_write_when_orphan_manifest_conflicts(tmp_path: Path) -> None:
    path = tmp_path / "source.csv"
    snapshot_manifest_path(path).write_text(
        json.dumps({"sha256": "0" * 64, "byte_count": 1}),
        encoding="utf-8",
    )

    with pytest.raises(DataError, match="manifest conflicts"):
        save_raw_snapshot(path, b"new", metadata={"provider": "official"})

    assert not path.exists()


def test_raw_snapshot_rejects_a_different_requested_scope(tmp_path: Path) -> None:
    """Reject reuse of a raw file for a different period under the same name."""
    path = tmp_path / "weather-2026.csv"
    save_raw_snapshot(
        path,
        b"timestamp,value\n2026-01-01,1\n",
        metadata={"period_end": "2026-10-11"},
    )

    with pytest.raises(DataError, match="requested scope"):
        raw_snapshot_exists(path, expected_metadata={"period_end": "2026-12-31"})


def test_exclusive_write_does_not_publish_partial_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Leave no partial raw file if publishing the final name fails."""
    path = tmp_path / "source.csv"

    def fail_link(source: str | Path, target: str | Path) -> None:
        raise OSError("simulated link failure")

    monkeypatch.setattr(os, "link", fail_link)
    with pytest.raises(OSError, match="simulated"):
        write_exclusive_bytes(path, b"complete payload")

    assert not path.exists()
    assert not tuple(tmp_path.iterdir())
