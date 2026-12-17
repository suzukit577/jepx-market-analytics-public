"""HJKSの列構成、単位変換、改訂の保持を検査する"""

import pytest

from jepx_market_analytics.data.contracts import DataError
from jepx_market_analytics.data.outage import parse_outage_csv


def test_parses_all_rows_and_converts_kw(outage_csv: bytes) -> None:
    events = parse_outage_csv(outage_csv)
    assert len(events) == 4
    assert events[0].area_id == "tokyo"
    assert events[0].capacity_mw == 100.0
    assert events[-1].reduction_mw == 50.0
    assert events[-1].impact_mw == 50.0
    # 改訂前後の両方を保持し、最新行の選択は分析処理で行う
    assert events[0].outage_start == events[1].outage_start


def test_rejects_nonempty_trailing_export_column(outage_csv: bytes) -> None:
    malformed = outage_csv.replace(b"\r\n", b",unexpected\r\n", 1)
    with pytest.raises(DataError, match="schema"):
        parse_outage_csv(malformed)
