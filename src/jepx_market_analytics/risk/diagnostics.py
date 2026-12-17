"""VaR超過が季節、時間帯、市場分断へ集中するかを集計する"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.data.market import MarketInterval, MarketTable
from jepx_market_analytics.risk.backtest_models import (
    BacktestOutcome,
    ConditionBacktestSummary,
)
from jepx_market_analytics.risk.measures import TailRiskMethod


def season_name(month: int) -> str:
    """暦月を気象庁の季節区分と同じ三か月単位へ分ける"""
    if month in (12, 1, 2):
        return "winter"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    return "autumn"


def _time_block(hour: int) -> str:
    """48コマを6時間単位の四区分へまとめる"""
    if hour < 6:
        return "00-06"
    if hour < 12:
        return "06-12"
    if hour < 18:
        return "12-18"
    return "18-24"


def _market_groups(row: MarketInterval, tolerance: float) -> Iterable[tuple[str, str]]:
    """1つの実現時点に対応する事前指定の市場区分を返す"""
    # 個別エリアを後から選別せず、どこか1つでもsystem priceと乖離すれば分断とみなす
    separated = any(
        abs(row.area_price(area) - row.system_price_yen_per_kwh) > tolerance for area in AREA_IDS
    )
    yield "season", season_name(row.delivery_start.month)
    yield "time_block", _time_block(row.delivery_start.hour)
    yield "area_price_separation", "separated" if separated else "integrated"


def summarize_conditions(
    outcomes: tuple[BacktestOutcome, ...],
    market: MarketTable,
    basis_tolerance_yen_per_kwh: float,
) -> tuple[ConditionBacktestSummary, ...]:
    """各方式のVaR超過率を季節、時間帯、エリア価格分離別に集計する"""
    if basis_tolerance_yen_per_kwh <= 0.0:
        raise ValueError("Basis tolerance must be positive.")
    # join漏れを黙って標本減少にしないよう、時刻対応は完全一致で検査する
    market_by_time = {row.delivery_start: row for row in market.intervals}
    grouped: dict[tuple[TailRiskMethod, float, str, str], list[bool]] = defaultdict(list)
    for outcome in outcomes:
        row = market_by_time.get(outcome.delivery_start)
        if row is None:
            raise ValueError(f"No market interval for {outcome.delivery_start.isoformat()}.")
        for dimension, group in _market_groups(row, basis_tolerance_yen_per_kwh):
            key = (outcome.method, outcome.confidence_level, dimension, group)
            grouped[key].append(outcome.is_exceedance)
    summaries = []
    # 出力順を固定し、同じ入力から安定したJSONとGit差分を得る
    for key in sorted(grouped, key=lambda item: (item[1], item[0], item[2], item[3])):
        method, confidence_level, dimension, group = key
        indicators = grouped[key]
        exceedances = sum(indicators)
        summaries.append(
            ConditionBacktestSummary(
                method=method,
                confidence_level=confidence_level,
                dimension=dimension,
                group=group,
                observations=len(indicators),
                exceedances=exceedances,
                observed_rate=exceedances / len(indicators),
            )
        )
    return tuple(summaries)
