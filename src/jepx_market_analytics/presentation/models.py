"""Define pinned result contracts for the public dashboard."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from jepx_market_analytics.presentation.analysis_models import (
    ForecastDashboardOverview,
    FundamentalsDashboardOverview,
    PathRiskDashboardOverview,
    RollingForecastDashboardOverview,
)


class StrictModel(BaseModel):
    """Stop generation when input contains undeclared fields."""

    model_config = ConfigDict(extra="forbid")


RiskMethod = Literal[
    "historical",
    "season_time_historical",
    "ewma_filtered_historical",
    "variance_covariance",
    "gaussian_monte_carlo",
]


class BacktestWindow(StrictModel):
    """Define factor construction, fixed estimation and evaluation windows."""

    delivery_start: date
    delivery_end: date
    lag_intervals: int = Field(gt=0)
    estimation_window_days: int = Field(gt=0)
    evaluation_start: date
    evaluation_end: date


class BacktestExposure(StrictModel):
    """Store backtested linear exposure coefficients."""

    name: str
    factor_ids: tuple[str, ...]
    weights_mwh: tuple[float, ...]


class KupiecResult(StrictModel):
    """Represent pinned unconditional coverage test results."""

    observations: int = Field(gt=0)
    exceedances: int = Field(ge=0)
    expected_rate: float = Field(ge=0, le=1)
    observed_rate: float = Field(ge=0, le=1)
    likelihood_ratio: float = Field(ge=0)
    p_value: float = Field(ge=0, le=1)


class ChristoffersenResult(StrictModel):
    """Represent pinned independence and conditional coverage test results."""

    no_exceedance_to_no_exceedance: int = Field(ge=0)
    no_exceedance_to_exceedance: int = Field(ge=0)
    exceedance_to_no_exceedance: int = Field(ge=0)
    exceedance_to_exceedance: int = Field(ge=0)
    independence_likelihood_ratio: float = Field(ge=0)
    independence_p_value: float = Field(ge=0, le=1)
    conditional_coverage_likelihood_ratio: float = Field(ge=0)
    conditional_coverage_p_value: float = Field(ge=0, le=1)


class BacktestMethodResult(StrictModel):
    """Store rolling results for one method and confidence level."""

    method: RiskMethod
    confidence_level: float = Field(gt=0.5, lt=1)
    forecast_days: int = Field(gt=0)
    observations: int = Field(gt=0)
    exceedance_episode_count: int = Field(ge=0)
    mean_exceedance_episode_length_intervals: float | None = Field(ge=1)
    max_exceedance_episode_length_intervals: int | None = Field(ge=1)
    multi_interval_exceedance_share: float | None = Field(ge=0, le=1)
    mean_var_yen: float
    mean_expected_shortfall_yen: float
    mean_exceedance_loss_yen: float | None
    mean_expected_shortfall_on_exceedance_yen: float | None
    mean_es_residual_yen: float | None
    mean_excess_over_var_yen: float | None = Field(gt=0)
    max_excess_over_var_yen: float | None = Field(gt=0)
    kupiec: KupiecResult
    christoffersen: ChristoffersenResult

    @model_validator(mode="after")
    def validate_episode_diagnostics(self) -> BacktestMethodResult:
        """Check diagnostic availability against exceedance episode counts."""
        diagnostics = (
            self.mean_exceedance_episode_length_intervals,
            self.max_exceedance_episode_length_intervals,
            self.multi_interval_exceedance_share,
            self.mean_excess_over_var_yen,
            self.max_excess_over_var_yen,
        )
        if self.exceedance_episode_count == 0:
            if self.kupiec.exceedances or any(value is not None for value in diagnostics):
                raise ValueError("Episode diagnostics must be absent when there is no exceedance.")
        elif self.kupiec.exceedances < self.exceedance_episode_count or any(
            value is None for value in diagnostics
        ):
            raise ValueError("Episode diagnostics must cover all VaR exceedances.")
        return self


class BacktestConditionResult(StrictModel):
    """Represent the VaR exceedance rate for one market segment."""

    method: RiskMethod
    confidence_level: float = Field(gt=0.5, lt=1)
    dimension: str
    group: str
    observations: int = Field(gt=0)
    exceedances: int = Field(ge=0)
    observed_rate: float = Field(ge=0, le=1)


class RiskBacktestOverview(StrictModel):
    """Combine pinned rolling VaR results and conditional diagnostics."""

    analysis_id: Literal["risk-backtest-v1"]
    run_id: str
    window: BacktestWindow
    exposure: BacktestExposure
    methods: tuple[BacktestMethodResult, ...]
    conditions: tuple[BacktestConditionResult, ...]

    @model_validator(mode="after")
    def validate_methods(self) -> RiskBacktestOverview:
        """Require results for five methods at two levels without duplicates."""
        keys = {(row.method, row.confidence_level) for row in self.methods}
        levels = {0.95, 0.99}
        required = {
            (method, level)
            for method in (
                "historical",
                "season_time_historical",
                "ewma_filtered_historical",
                "variance_covariance",
                "gaussian_monte_carlo",
            )
            for level in levels
        }
        if len(keys) != len(self.methods) or keys != required:
            raise ValueError("Risk backtest must contain the required method-level results.")
        if not self.conditions:
            raise ValueError("Risk backtest condition results must not be empty.")
        return self


class AnalysisPeriod(StrictModel):
    """Specify the delivery period covered by an aggregate."""

    start: date
    end: date

    @model_validator(mode="after")
    def validate_order(self) -> AnalysisPeriod:
        """Reject reversed delivery periods in pinned results."""
        if self.start > self.end:
            raise ValueError("Analysis period start must not exceed end.")
        return self


class SourceSnapshot(StrictModel):
    """Identify JEPX inputs used to compute public figures."""

    fiscal_year: int
    filename: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rows: int = Field(gt=0)


class MonthlyMarketPoint(StrictModel):
    """Store monthly market overview aggregates."""

    month: date
    mean_system_price_yen_per_kwh: float = Field(ge=0)
    mean_matched_mwh: float = Field(ge=0)
    any_area_basis_rate: float = Field(ge=0, le=1)


class AreaMarketPoint(StrictModel):
    """Represent price levels and spreads against the system price by area."""

    area: str
    mean_area_price_yen_per_kwh: float = Field(ge=0)
    mean_basis_yen_per_kwh: float
    mean_absolute_basis_yen_per_kwh: float = Field(ge=0)


class MarketOverview(StrictModel):
    """Summarize the JEPX day-ahead market."""

    intervals: int = Field(gt=0)
    mean_system_price_yen_per_kwh: float = Field(ge=0)
    min_system_price_yen_per_kwh: float = Field(ge=0)
    max_system_price_yen_per_kwh: float = Field(ge=0)
    mean_matched_mwh: float = Field(ge=0)
    any_area_basis_rate: float = Field(ge=0, le=1)
    monthly: tuple[MonthlyMarketPoint, ...]
    areas: tuple[AreaMarketPoint, ...]

    @model_validator(mode="after")
    def validate_series(self) -> MarketOverview:
        """Require chronological order and nine distinct areas."""
        # Duplicate or reversed months would introduce fictitious time movements into the line
        # chart.
        months = [point.month for point in self.monthly]
        if not months or months != sorted(months) or len(months) != len(set(months)):
            raise ValueError("Monthly market points must be non-empty, unique, and sorted.")
        # Require all nine areas early to avoid displaying missing values as zero.
        areas = [point.area for point in self.areas]
        if len(areas) != 9 or len(areas) != len(set(areas)):
            raise ValueError("Area market points must contain nine unique areas.")
        return self


class InterconnectorBoundaryPoint(StrictModel):
    """Aggregate congestion and price separation over time at one boundary."""

    interconnector_code: str = Field(pattern=r"^[0-9]{2}$")
    boundary_label: str
    boundary_kind: Literal["interconnector", "fence"]
    analysis_eligible_rows: int = Field(gt=0)
    congestion_classified_rows: int = Field(gt=0)
    capacity_unavailable_rows: int = Field(ge=0)
    congestion_rate: float = Field(ge=0, le=1)
    price_separation_rate: float = Field(ge=0, le=1)
    mean_planned_utilization: float = Field(ge=0, le=1)
    mean_abs_directional_spread_yen_per_kwh: float = Field(ge=0)


class InterconnectorOverview(StrictModel):
    """Compare interconnector congestion and boundary spreads in a pinned result."""

    period: AnalysisPeriod
    market_state_rows: int = Field(gt=0)
    analysis_eligible_rows: int = Field(gt=0)
    ambiguous_boundary_price_rows: int = Field(ge=0)
    congestion_classified_rows: int = Field(gt=0)
    capacity_unavailable_rows: int = Field(ge=0)
    capacity_unavailable_and_price_separated_rows: int = Field(ge=0)
    congestion_threshold: float = Field(gt=0, le=1)
    congested_price_separation_rate: float = Field(ge=0, le=1)
    uncongested_price_separation_rate: float = Field(ge=0, le=1)
    mean_abs_spread_when_congested_yen_per_kwh: float = Field(ge=0)
    mean_abs_spread_when_uncongested_yen_per_kwh: float = Field(ge=0)
    mean_sensitivity_when_congested_yen_per_kwh: float = Field(ge=0)
    mean_sensitivity_when_uncongested_yen_per_kwh: float = Field(ge=0)
    boundaries: tuple[InterconnectorBoundaryPoint, ...]

    @model_validator(mode="after")
    def validate_boundaries(self) -> InterconnectorOverview:
        """Require all 13 boundaries with unique codes before publication."""
        codes = [point.interconnector_code for point in self.boundaries]
        if len(codes) != 13 or len(codes) != len(set(codes)):
            raise ValueError("Interconnector overview must contain 13 unique boundaries.")
        if self.congestion_classified_rows + self.capacity_unavailable_rows > (
            self.analysis_eligible_rows
        ):
            raise ValueError("Interconnector congestion states exceed eligible rows.")
        if self.capacity_unavailable_and_price_separated_rows > self.capacity_unavailable_rows:
            raise ValueError("Separated unavailable rows exceed unavailable rows.")
        if any(
            point.congestion_classified_rows + point.capacity_unavailable_rows
            > point.analysis_eligible_rows
            for point in self.boundaries
        ):
            raise ValueError("Boundary congestion states exceed eligible rows.")
        return self


class RiskEstimate(StrictModel):
    """Represent tail risk for one method and confidence level."""

    method: Literal["historical", "variance_covariance", "gaussian_monte_carlo"]
    confidence_level: float = Field(gt=0, lt=1)
    var_yen: float
    expected_shortfall_yen: float


class RiskOverview(StrictModel):
    """Store risk settings and results for unit exposure."""

    factor_observations: int = Field(gt=0)
    exposure_name: str
    estimates: tuple[RiskEstimate, ...]

    @model_validator(mode="after")
    def validate_estimates(self) -> RiskOverview:
        """Check that method and level combinations are unique."""
        keys = [(item.method, item.confidence_level) for item in self.estimates]
        if len(keys) != len(set(keys)):
            raise ValueError("Risk estimates must have unique method and level pairs.")
        return self


class Provenance(StrictModel):
    """Identify hashes for verifying public snapshot inputs and configuration."""

    source_snapshots: tuple[SourceSnapshot, ...]
    market_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    monthly_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    area_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    risk_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    risk_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    interconnector_market_state_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    interconnector_boundary_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    interconnector_mapping_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    risk_backtest_result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    risk_backtest_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    forecast_result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    fundamentals_result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    path_risk_result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rolling_forecast_result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rolling_forecast_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class DashboardResult(StrictModel):
    """Collect published snapshots supported by the static dashboard."""

    schema_version: Literal[6]
    result_id: str
    executed_on: date
    providers: tuple[Literal["JEPX", "OCCTO", "JMA", "MOF-e-Stat"], ...]
    attribution: str
    period: AnalysisPeriod
    market: MarketOverview
    interconnector: InterconnectorOverview
    risk: RiskOverview
    backtest: RiskBacktestOverview
    forecast: ForecastDashboardOverview
    rolling_forecast: RollingForecastDashboardOverview
    fundamentals: FundamentalsDashboardOverview
    path_risk: PathRiskDashboardOverview
    provenance: Provenance
    limitations: tuple[str, ...]
