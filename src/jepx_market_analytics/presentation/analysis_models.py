"""Define pinned outputs for forecasts, fundamentals and day-ahead price curve scenarios."""

from __future__ import annotations

from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

type PathRiskModel = Literal[
    "day_vector_bootstrap",
    "day_vector_bootstrap_additive",
    "filtered_day_vector_bootstrap",
    "factor_gaussian",
    "daily_ou",
]
type CoreForecastModel = Literal[
    "naive_previous_day",
    "naive_previous_week",
    "naive_seasonal_median",
    "ridge",
    "lightgbm",
    "mlp",
]
type ForecastModel = Literal[
    "naive_previous_day",
    "naive_previous_week",
    "naive_seasonal_median",
    "ridge",
    "ridge_ph",
    "ridge_fundamentals",
    "lightgbm",
    "lightgbm_ph",
    "lightgbm_fundamentals",
    "mlp",
    "mlp_fundamentals",
]

_FORECAST_MODELS = {
    "naive_previous_day",
    "naive_previous_week",
    "naive_seasonal_median",
    "ridge",
    "ridge_ph",
    "ridge_fundamentals",
    "lightgbm",
    "lightgbm_ph",
    "lightgbm_fundamentals",
    "mlp",
    "mlp_fundamentals",
}
_CORE_FORECAST_MODELS = {
    "naive_previous_day",
    "naive_previous_week",
    "naive_seasonal_median",
    "ridge",
    "lightgbm",
    "mlp",
}


class StrictAnalysisModel(BaseModel):
    """Stop generation on unexpected fields in analysis JSON."""

    model_config = ConfigDict(extra="forbid")


class PriceSensitivityOverview(StrictAnalysisModel):
    """Store price sensitivity quality metrics and mean responses by added volume."""

    intervals: int = Field(gt=0)
    system_price_difference_intervals: int = Field(ge=0)
    system_price_difference_rate: float = Field(ge=0, le=1)
    mean_abs_system_price_difference_yen_per_kwh: float = Field(ge=0)
    max_abs_system_price_difference_yen_per_kwh: float = Field(ge=0)
    mean_sell_500_change_yen_per_kwh: float
    mean_buy_500_change_yen_per_kwh: float
    mean_sell_1000_change_yen_per_kwh: float
    mean_buy_1000_change_yen_per_kwh: float
    mean_sell_5000_change_yen_per_kwh: float
    mean_buy_5000_change_yen_per_kwh: float
    non_monotonic_sell_intervals: int = Field(ge=0)
    non_monotonic_buy_intervals: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_counts(self) -> Self:
        """Check that mismatched and nonmonotone slot counts never exceed total observations."""
        counts = (
            self.system_price_difference_intervals,
            self.non_monotonic_sell_intervals,
            self.non_monotonic_buy_intervals,
        )
        if any(count > self.intervals for count in counts):
            raise ValueError("Price-sensitivity diagnostics must not exceed interval count.")
        return self


class ForecastMetric(StrictAnalysisModel):
    """Represent final scores for one model and feature set."""

    model_name: ForecastModel
    uses_topology: bool
    mae_yen_per_kwh: float = Field(ge=0)
    rmse_yen_per_kwh: float = Field(ge=0)
    spike_mae_yen_per_kwh: float = Field(ge=0)
    mean_pinball_loss: float | None = Field(default=None, ge=0)
    central_interval_coverage: float | None = Field(default=None, ge=0, le=1)
    central_interval_mean_width_yen_per_kwh: float | None = Field(default=None, ge=0)
    quantile_crossing_rate: float | None = Field(default=None, ge=0, le=1)
    fit_seconds: float = Field(ge=0)


class ForecastDashboardOverview(StrictAnalysisModel):
    """Collect forecasts compared on the same chronological split."""

    training_start: date
    training_end: date
    validation_start: date
    validation_end: date
    evaluation_start: date
    evaluation_end: date
    evaluation_intervals: int = Field(gt=0)
    metrics: tuple[ForecastMetric, ...]

    @model_validator(mode="after")
    def validate_models(self) -> Self:
        """Reject missing or duplicate model and feature combinations before publication."""
        if not (
            self.training_start
            <= self.training_end
            < self.validation_start
            <= self.validation_end
            < self.evaluation_start
            <= self.evaluation_end
        ):
            raise ValueError("Forecast periods must be ordered and non-overlapping.")
        names = [row.model_name for row in self.metrics]
        if len(names) != len(set(names)) or set(names) != _FORECAST_MODELS:
            raise ValueError("Forecast dashboard requires the fixed eleven model conditions.")
        return self


class RollingForecastModelMetric(StrictAnalysisModel):
    """Store one model's MAE and ranks across origins."""

    model_name: CoreForecastModel
    origin_count: int = Field(gt=0)
    mean_mae_yen_per_kwh: float = Field(ge=0)
    standard_deviation_mae_yen_per_kwh: float = Field(ge=0)
    minimum_mae_yen_per_kwh: float = Field(ge=0)
    maximum_mae_yen_per_kwh: float = Field(ge=0)
    mean_rank: float = Field(ge=1)
    minimum_rank: int = Field(ge=1)
    maximum_rank: int = Field(ge=1)
    best_origin_count: int = Field(ge=0)


class RollingForecastLossComparison(StrictAnalysisModel):
    """Compare daily MAE with the prior-day same-slot baseline and report a confidence interval."""

    candidate_model: CoreForecastModel
    evaluation_days: int = Field(gt=0)
    mean_candidate_minus_reference: float
    confidence_lower: float
    confidence_upper: float


class RollingForecastDashboardOverview(StrictAnalysisModel):
    """Summarize stability and paired comparisons across disjoint evaluation windows."""

    origin_count: int = Field(gt=1)
    evaluation_days: int = Field(gt=0)
    model_stability: tuple[RollingForecastModelMetric, ...]
    paired_loss_comparisons: tuple[RollingForecastLossComparison, ...]

    @model_validator(mode="after")
    def validate_rolling_models(self) -> Self:
        """Require all six models and five comparisons with the baseline."""
        names = {row.model_name for row in self.model_stability}
        candidates = {row.candidate_model for row in self.paired_loss_comparisons}
        if names != _CORE_FORECAST_MODELS or candidates != names - {"naive_previous_day"}:
            raise ValueError("Rolling forecast dashboard requires six models and five comparisons.")
        return self


class FundamentalsCorrelation(StrictAnalysisModel):
    """Represent Pearson correlation between a factor and daily or monthly prices."""

    frequency: Literal["daily", "monthly"]
    price_measure: str
    factor: str
    observation_count: int = Field(ge=0)
    pearson_correlation: float | None = Field(default=None, ge=-1, le=1)
    status: Literal["ok", "insufficient_observations", "constant_series"]

    @model_validator(mode="after")
    def validate_status(self) -> Self:
        """Require correlation availability to match calculation status."""
        # Reject JSON that could make missing values appear to be zero correlations.
        if (self.status == "ok") != (self.pearson_correlation is not None):
            raise ValueError("Fundamentals correlation status and value are inconsistent.")
        return self


class FundamentalsDashboardOverview(StrictAnalysisModel):
    """Summarize public fundamentals coverage and selected correlations."""

    period_start: date
    period_end: date
    daily_observations: int = Field(gt=0)
    complete_fuel_months: int = Field(gt=0)
    correlations: tuple[FundamentalsCorrelation, ...]


class PathRiskEstimate(StrictAnalysisModel):
    """Represent cumulative procurement cost risk for one price process and confidence level."""

    model: PathRiskModel
    confidence_level: float = Field(gt=0.5, lt=1)
    simulations: int = Field(gt=0)
    mean_loss_yen: float
    volatility_yen: float = Field(ge=0)
    var_yen: float
    expected_shortfall_yen: float


class PathRiskBacktestMetric(StrictAnalysisModel):
    """Store rolling scores for one price process and confidence level."""

    model: PathRiskModel
    confidence_level: float = Field(gt=0.5, lt=1)
    observations: int = Field(gt=0)
    exceedances: int = Field(ge=0)
    exceedance_rate: float = Field(ge=0, le=1)
    pointwise_interval_coverage_rate: float = Field(ge=0, le=1)
    mean_pointwise_crps_yen_per_kwh: float = Field(ge=0)
    mean_energy_score_yen_per_kwh: float = Field(ge=0)
    kupiec_p_value: float = Field(ge=0, le=1)
    conditional_coverage_p_value: float = Field(ge=0, le=1)


class PathRiskDashboardOverview(StrictAnalysisModel):
    """Compare five price curve generators on the same reference cost."""

    calibration_start: date
    calibration_end: date
    reference_cost_yen: float = Field(gt=0)
    change_scale: Literal["additive_yen_per_kwh"]
    ewma_half_life_days: float = Field(gt=0)
    ewma_initialization_days: int = Field(ge=2)
    factor_count: int = Field(gt=0, le=48)
    estimates: tuple[PathRiskEstimate, ...]
    rolling_backtest: tuple[PathRiskBacktestMetric, ...]
    evaluation_period: tuple[date, date] | None = None
    simulations_per_origin: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_estimates(self) -> Self:
        """Require all five methods and two confidence levels for display."""
        keys = {(row.model, row.confidence_level) for row in self.estimates}
        required = {
            (model, level)
            for model in (
                "day_vector_bootstrap",
                "day_vector_bootstrap_additive",
                "filtered_day_vector_bootstrap",
                "factor_gaussian",
                "daily_ou",
            )
            for level in (0.95, 0.99)
        }
        # Prevent partial successes from appearing as a complete comparison.
        if keys != required:
            raise ValueError("Path risk dashboard requires five processes at two levels.")
        backtest_keys = {(row.model, row.confidence_level) for row in self.rolling_backtest}
        if backtest_keys != required:
            raise ValueError("Path risk dashboard requires rolling results for every process.")
        return self
