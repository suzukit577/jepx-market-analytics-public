"""停止開始とJEPX日次結果の記述的joinを検査する"""

from datetime import UTC, date, datetime, time

from jepx_market_analytics.data.contracts import JST
from jepx_market_analytics.data.market import MarketInterval, MarketTable
from jepx_market_analytics.data.outage import OutageSnapshot, parse_outage_csv
from jepx_market_analytics.warehouse.outage_market_metrics import compare_outage_start_days


def _market_row(day: date, system: float, area: float) -> MarketInterval:
    """比較で各日を等重みにするため、1日1コマを作る"""
    delivery = datetime.combine(day, time(), JST)
    return MarketInterval(
        delivery,
        10.0,
        10.0,
        5.0,
        system,
        area,
        area,
        area,
        area,
        area,
        area,
        area,
        area,
        area,
        1.0,
        1.0,
        1.0,
        1.0,
        delivery,
    )


def test_compares_equal_weighted_days_by_event_start(outage_csv: bytes) -> None:
    # 停止開始を先頭3日に置き、8月の行は比較対象となる停止なしの日として残す
    table = MarketTable(
        (
            _market_row(date(2023, 5, 1), 10.0, 11.0),
            _market_row(date(2023, 6, 1), 20.0, 22.0),
            _market_row(date(2023, 7, 1), 30.0, 33.0),
            _market_row(date(2023, 8, 1), 40.0, 44.0),
        )
    )
    snapshot = OutageSnapshot(
        "outages.csv",
        "0" * 64,
        len(outage_csv),
        datetime(2024, 1, 1, tzinfo=UTC),
        parse_outage_csv(outage_csv),
    )
    comparisons = {row.event_type: row for row in compare_outage_start_days(table, snapshot)}
    planned = comparisons["planned"]
    assert planned.days_with_event_starts == 1
    assert planned.days_without_event_starts == 3
    assert planned.system_price_difference_yen_per_kwh == -20.0
    assert planned.max_absolute_basis_difference_yen_per_kwh == -2.0
