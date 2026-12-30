"""Define shared types for rolling evaluation of day-ahead price scenarios."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from jepx_market_analytics.risk.backtesting import (
    ChristoffersenTestResult,
    KupiecTestResult,
)
from jepx_market_analytics.risk.path_processes import (
    PATH_PROCESS_NAMES,
    ProcessCalibration,
    ProcessName,
)


@dataclass(frozen=True)
class PathBacktestSettings:
    """Specify a common window, randomness and purchase terms for five processes."""

    calibration_window_days: int
    confidence_levels: tuple[float, ...]
    simulations: int
    random_seed: int
    ewma_half_life_days: float
    ewma_initialization_days: int
    factor_count: int
    price_floor_yen_per_kwh: float
    price_cap_yen_per_kwh: float
    mwh_per_interval: float
    processes: tuple[ProcessName, ...] = PATH_PROCESS_NAMES

    def __post_init__(self) -> None:
        """Reject settings that prevent estimation or comparison across methods."""
        if self.calibration_window_days < 30:
            raise ValueError("calibration_window_days must be at least 30.")
        if self.processes != PATH_PROCESS_NAMES:
            raise ValueError("processes must use the canonical five-model order.")
        if (
            not self.confidence_levels
            or self.confidence_levels != tuple(sorted(set(self.confidence_levels)))
            or any(not 0.5 < level < 1.0 for level in self.confidence_levels)
        ):
            raise ValueError("confidence_levels must be unique, sorted, and between 0.5 and 1.")
        if self.simulations < 1_000:
            raise ValueError("simulations must be at least 1000.")
        if self.random_seed < 0:
            raise ValueError("random_seed must be non-negative.")
        finite_positive = (
            self.ewma_half_life_days,
            self.price_floor_yen_per_kwh,
            self.price_cap_yen_per_kwh,
            self.mwh_per_interval,
        )
        if any(not math.isfinite(value) or value <= 0.0 for value in finite_positive):
            raise ValueError(
                "Path backtest scale and purchase settings must be finite and positive."
            )
        if not 2 <= self.ewma_initialization_days < self.calibration_window_days - 1:
            raise ValueError("EWMA initialization must fit inside each calibration window.")
        if not 1 <= self.factor_count <= min(48, self.calibration_window_days - 2):
            raise ValueError("Factor count exceeds the daily-change rank.")
        if self.price_floor_yen_per_kwh >= self.price_cap_yen_per_kwh:
            raise ValueError("price floor must be below price cap.")


@dataclass(frozen=True)
class PathTailBacktestEstimate:
    """Represent tail loss and path coverage for one model, origin and level."""

    confidence_level: float
    mean_loss_yen: float
    volatility_yen: float
    var_yen: float
    expected_shortfall_yen: float
    is_var_exceedance: bool
    pointwise_interval_lower_yen_per_kwh: tuple[float, ...]
    pointwise_interval_upper_yen_per_kwh: tuple[float, ...]
    pointwise_interval_coverage_rate: float


@dataclass(frozen=True)
class PathOriginBacktest:
    """Pair calibration settings with observed loss for one model and day."""

    delivery_date: date
    model: ProcessName
    calibration_start: date
    calibration_end: date
    calibration_days: int
    simulations: int
    random_seed: int
    reference_cost_yen: float
    realized_cost_yen: float
    realized_loss_yen: float
    mean_pointwise_crps_yen_per_kwh: float
    energy_score_yen_per_kwh: float
    variogram_score_yen_per_kwh: float
    mean_offdiagonal_correlation: float | None
    valid_correlation_pairs: int
    spike_threshold_yen_per_kwh: float
    forecast_spike_probability: float
    is_realized_spike: bool
    calibration: ProcessCalibration
    estimates: tuple[PathTailBacktestEstimate, ...]


@dataclass(frozen=True)
class RollingPathBacktest:
    """Store all five processes across evaluation days ordered by date and model."""

    origins: tuple[PathOriginBacktest, ...]


@dataclass(frozen=True)
class PathModelBacktestSummary:
    """Summarize daily cumulative loss validation by model and level."""

    model: ProcessName
    confidence_level: float
    observations: int
    exceedances: int
    exceedance_rate: float
    mean_var_yen: float
    mean_expected_shortfall_yen: float
    mean_pointwise_interval_coverage_rate: float
    mean_pointwise_crps_yen_per_kwh: float
    mean_energy_score_yen_per_kwh: float
    mean_es_residual_on_exceedance_yen: float | None
    kupiec: KupiecTestResult
    christoffersen: ChristoffersenTestResult


@dataclass(frozen=True)
class PathPeriodDiagnostic:
    """
    Keep full-period, quarterly and seasonal descriptions separate from tests and method selection.
    """

    period_kind: str
    period: str
    model: ProcessName
    confidence_level: float
    observations: int
    exceedances: int
    exceedance_rate: float
    mean_pointwise_interval_coverage_rate: float
    mean_pointwise_crps_yen_per_kwh: float
    mean_energy_score_yen_per_kwh: float
    mean_variogram_score_yen_per_kwh: float
    mean_offdiagonal_correlation: float | None
    correlation_origins: int
    min_valid_correlation_pairs: int
    mean_forecast_spike_probability: float
    realized_spike_rate: float
