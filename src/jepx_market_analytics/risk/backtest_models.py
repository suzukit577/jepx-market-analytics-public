"""Represent rolling VaR forecasts, realized losses and test results."""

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
    """Store realized loss in yen for one half-hour."""

    delivery_start: datetime
    loss_yen: float


@dataclass(frozen=True)
class DailyRiskForecast:
    """Represent a tail risk forecast based on information preceding a delivery day."""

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
    """Pair forecasts and losses for the same evaluation period."""

    forecasts: tuple[DailyRiskForecast, ...]
    realized_losses: tuple[RealizedLoss, ...]


@dataclass(frozen=True)
class BacktestOutcome:
    """Store a VaR decision for one method and half-hour."""

    delivery_start: datetime
    method: TailRiskMethod
    confidence_level: float
    realized_loss_yen: float
    var_yen: float
    expected_shortfall_yen: float
    is_exceedance: bool


@dataclass(frozen=True)
class MethodBacktestSummary:
    """Summarize the evaluation period for one method and confidence level."""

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
    """Represent the VaR exceedance rate in one market state."""

    method: TailRiskMethod
    confidence_level: float
    dimension: str
    group: str
    observations: int
    exceedances: int
    observed_rate: float
