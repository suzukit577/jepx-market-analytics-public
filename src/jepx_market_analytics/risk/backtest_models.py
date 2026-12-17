"""ローリングVaRの予測値、実現損失、検定結果を表す"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from jepx_market_analytics.risk.backtesting import (
    ChristoffersenTestResult,
    KupiecTestResult,
)
from jepx_market_analytics.risk.measures import TailRiskMethod


@dataclass(frozen=True)
class RealizedLoss:
    """1つの30分コマについて事後に観測した円建て損失を表す"""

    delivery_start: datetime
    loss_yen: float


@dataclass(frozen=True)
class DailyRiskForecast:
    """1つの受渡日より前の情報から計算した裾リスク予測を表す"""

    delivery_date: date
    estimation_start: date
    estimation_end: date
    training_observations: int
    method: TailRiskMethod
    confidence_level: float
    time_block_start_hour: int | None
    time_block_end_hour: int | None
    var_yen: float
    expected_shortfall_yen: float


@dataclass(frozen=True)
class RollingBacktest:
    """同じ評価期間に対応する予測値と実現損失を保持する"""

    forecasts: tuple[DailyRiskForecast, ...]
    realized_losses: tuple[RealizedLoss, ...]


@dataclass(frozen=True)
class BacktestOutcome:
    """1つの予測方法と30分コマに対するVaR判定を表す"""

    delivery_start: datetime
    method: TailRiskMethod
    confidence_level: float
    realized_loss_yen: float
    var_yen: float
    expected_shortfall_yen: float
    is_exceedance: bool


@dataclass(frozen=True)
class MethodBacktestSummary:
    """1つの予測方法と信頼水準に対する期間全体の検証結果を表す"""

    method: TailRiskMethod
    confidence_level: float
    forecast_days: int
    observations: int
    exceedance_episode_count: int
    mean_exceedance_episode_length_intervals: float | None
    max_exceedance_episode_length_intervals: int | None
    multi_interval_exceedance_share: float | None
    mean_var_yen: float
    mean_expected_shortfall_yen: float
    mean_exceedance_loss_yen: float | None
    mean_expected_shortfall_on_exceedance_yen: float | None
    mean_es_residual_yen: float | None
    mean_excess_over_var_yen: float | None
    max_excess_over_var_yen: float | None
    kupiec: KupiecTestResult
    christoffersen: ChristoffersenTestResult


@dataclass(frozen=True)
class ConditionBacktestSummary:
    """市場状態の1分類におけるVaR超過率を表す"""

    method: TailRiskMethod
    confidence_level: float
    dimension: str
    group: str
    observations: int
    exceedances: int
    observed_rate: float
