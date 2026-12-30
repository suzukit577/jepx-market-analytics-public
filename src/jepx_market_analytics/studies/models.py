"""Define aggregate records for cross-area comparisons."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AreaDescription:
    """Summarize one area's price distribution and serial dependence over one period."""

    area: str
    observations: int
    mean_yen_per_kwh: float
    standard_deviation_yen_per_kwh: float
    q99_yen_per_kwh: float
    maximum_yen_per_kwh: float
    lag_1_day_autocorrelation: float
    lag_1_week_autocorrelation: float


@dataclass(frozen=True)
class AreaForecastMetric:
    """Store final metrics for one area and model."""

    area: str
    model_name: str
    mae_yen_per_kwh: float
    rmse_yen_per_kwh: float
    spike_mae_yen_per_kwh: float | None
    mean_pinball_loss: float | None
    central_interval_coverage: float | None
    fit_seconds: float


@dataclass(frozen=True)
class AreaRiskMetric:
    """Store rolling VaR results for one area, method and confidence level."""

    area: str
    method: str
    confidence_level: float
    observations: int
    exceedances: int
    observed_rate: float
    kupiec_p_value: float
    christoffersen_independence_p_value: float
    mean_var_yen: float
    mean_expected_shortfall_yen: float
