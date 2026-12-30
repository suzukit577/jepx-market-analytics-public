"""Verify normalization of public fundamentals CSVs."""

from datetime import timedelta

import pytest

from jepx_market_analytics.data.area_demand import parse_area_demand_csv
from jepx_market_analytics.data.contracts import DataError
from jepx_market_analytics.data.fuel_import import (
    MONTHS,
    _validated_estat_url,
    parse_fuel_import_csv,
)
from jepx_market_analytics.data.unit_generation import INTERVAL_COLUMNS, parse_unit_generation_csv
from jepx_market_analytics.data.weather import parse_weather_csv


def _demand_csv() -> bytes:
    """Create an OCCTO CSV for one day with only Tokyo selected."""
    header = "年月日,時間帯,北海道,東北,東京,中部,北陸,関西,中国,四国,九州,沖縄,１０エリア計"
    rows = [header]
    for hour in range(24):
        rows.append(f"2026/10/01,{hour:02d}:00～{hour + 1:02d}:00,,,25000,,,,,,,,")
    rows.extend(
        ("2026/10/01,日電力量(MWh),,,600000,,,,,,,,", "2026/10/01,日最大電力(MW),,,26000,,,,,,,,")
    )
    return ("\n".join(rows) + "\n").encode("cp932")


def test_area_demand_skips_unselected_areas_and_daily_totals() -> None:
    """Retain 24 Tokyo hours without double-counting the daily total."""
    records = parse_area_demand_csv(_demand_csv())
    assert len(records) == 24
    assert {record.area_id for record in records} == {"tokyo"}
    assert records[-1].delivery_end - records[-1].delivery_start == timedelta(hours=1)


def test_area_demand_rejects_incomplete_day() -> None:
    """Exclude incomplete days from fundamentals features."""
    payload = _demand_csv().decode("cp932").replace("2026/10/01,12:00～13:00,,,25000,,,,,,,,\n", "")
    with pytest.raises(DataError, match="complete 24-hour"):
        parse_area_demand_csv(payload.encode("cp932"))


def test_unit_generation_preserves_blank_as_missing() -> None:
    """Keep blanks missing to distinguish unpublished generation from unit shutdown."""
    columns = (
        "発電所コード",
        "エリア",
        "発電所名",
        "ユニット名",
        "発電方式・燃種",
        "対象日",
        *INTERVAL_COLUMNS,
        "日量[kWh]",
        "更新日時",
    )
    values = ["100", "東京", "発電所", "1号", "火力（ガス）", "2026/10/01"]
    values.extend(["" if slot == 0 else "1000" for slot in range(48)])
    values.extend(["47000", "2026/10/02 15:30:00"])
    payload = (
        ",".join(f'"{value}"' for value in columns)
        + "\n"
        + ",".join(f'"{value}"' for value in values)
        + "\n"
    ).encode("utf-8-sig")
    records = parse_unit_generation_csv(payload)
    assert len(records) == 48
    assert records[0].generation_mwh is None
    assert records[1].generation_mwh == 1.0


def test_weather_extracts_value_columns_from_multirow_header() -> None:
    """Extract only the four observations and keep quality columns separate."""
    source = """ダウンロードした時刻：2026/10/08 23:36:21

,東京,東京,東京,東京,東京,東京,東京,東京,東京,東京,東京,東京,東京,東京,東京
年月日時,気温(℃),気温(℃),気温(℃),風速(m/s),風速(m/s),風速(m/s),風速(m/s),風速(m/s),日照時間(時間),日照時間(時間),日照時間(時間),日照時間(時間),日射量(MJ/㎡),日射量(MJ/㎡),日射量(MJ/㎡)
,,,,,,風向,風向,,,,,,,,
,,品質情報,均質番号,,品質情報,,品質情報,均質番号,,現象なし情報,品質情報,均質番号,,品質情報,均質番号
2026/10/1 1:00:00,17.6,8,1,1.8,8,北,8,1,0,1,8,1,0.01,8,1
"""
    records = parse_weather_csv(source.encode("cp932"), "s47662")
    assert len(records) == 1
    assert records[0].temperature_c == 17.6
    assert records[0].wind_speed_mps == 1.8
    assert records[0].sunshine_hours == 0.0
    assert records[0].solar_radiation_mj_m2 == 0.01
    assert records[0].temperature_quality == 8
    assert records[0].sunshine_quality == 8


def _fuel_import_csv() -> bytes:
    """Build an e-Stat CSV with January values for three fuels and zeros for unpublished months."""
    header = ["Exp or Imp", "Year", "Commodity", "Unit"]
    header.extend(f"Quantity-{month}" for month in MONTHS)
    header.extend(f"Value-{month}" for month in MONTHS)
    rows = [header]
    for commodity, unit in (("30101", "MT"), ("30301", "KL"), ("3050103", "MT")):
        row = ["2", "2024", f"'{commodity}'", unit]
        row.extend(["2", *("0" for _ in MONTHS[1:])])
        row.extend(["3", *("0" for _ in MONTHS[1:])])
        rows.append(row)
    return ("\n".join(",".join(row) for row in rows) + "\n").encode("utf-8-sig")


def test_fuel_import_converts_thousand_yen_and_skips_unpublished_months() -> None:
    """Convert thousands of yen to yen and exclude placeholder zeros for unpublished months."""
    records = parse_fuel_import_csv(_fuel_import_csv())
    assert len(records) == 3
    assert {record.fuel_id for record in records} == {"coal", "crude_oil", "lng"}
    assert {record.unit_value_jpy_per_unit for record in records} == {1_500.0}
    assert {record.month_start.month for record in records} == {1}


@pytest.mark.parametrize(
    "url",
    (
        "http://www.e-stat.go.jp/stat-search/file-download",
        "file:///etc/passwd",
        "https://example.com/stat-search/file-download",
        "https://www.e-stat.go.jp:444/stat-search/file-download",
        "https://user@www.e-stat.go.jp/stat-search/file-download",
    ),
)
def test_fuel_import_rejects_urls_outside_estat_https_origin(url: str) -> None:
    """Prevent links in official HTML from switching protocols or origins."""
    with pytest.raises(DataError, match="official HTTPS origin"):
        _validated_estat_url(url)


def test_fuel_import_accepts_estat_https_origin() -> None:
    """Keep download destinations on the official e-Stat origin."""
    url = "https://www.e-stat.go.jp/stat-search/file-download?fileKind=1"
    assert _validated_estat_url(url) == url
