"""Validate pinned results for the nine-area dashboard."""

from __future__ import annotations

from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

AreaId = Literal[
    "hokkaido",
    "tohoku",
    "tokyo",
    "chubu",
    "hokuriku",
    "kansai",
    "chugoku",
    "shikoku",
    "kyushu",
]
AreaModel = Literal[
    "naive_previous_day",
    "naive_previous_week",
    "naive_seasonal_median",
    "ridge",
    "lightgbm",
    "mlp",
]
RiskMethod = Literal[
    "historical",
    "season_time_historical",
    "ewma_filtered_historical",
    "variance_covariance",
    "gaussian_monte_carlo",
]
_AREA_ORDER = (
    "hokkaido",
    "tohoku",
    "tokyo",
    "chubu",
    "hokuriku",
    "kansai",
    "chugoku",
    "shikoku",
    "kyushu",
)
_FORECAST_MODELS = {
    "naive_previous_day",
    "naive_previous_week",
    "naive_seasonal_median",
    "ridge",
    "lightgbm",
    "mlp",
}
_RISK_METHODS = {
    "historical",
    "season_time_historical",
    "ewma_filtered_historical",
    "variance_covariance",
    "gaussian_monte_carlo",
}


class StrictAreaModel(BaseModel):
    """Exclude undeclared fields from public results."""

    model_config = ConfigDict(extra="forbid")


class ForecastWindow(StrictAreaModel):
    """Define price forecast training, validation and evaluation boundaries."""

    delivery_start: date
    training_end: date
    validation_end: date
    evaluation_end: date


class RiskWindow(StrictAreaModel):
    """Define input and evaluation periods for rolling VaR."""

    delivery_start: date
    delivery_end: date
    lag_intervals: int = Field(gt=0)
    estimation_window_days: int = Field(gt=0)
    evaluation_start: date
    evaluation_end: date


class AreaDescription(StrictAreaModel):
    """Represent price distribution and autocorrelation for one area."""

    area: AreaId
    observations: int = Field(gt=0)
    mean_yen_per_kwh: float = Field(ge=0)
    standard_deviation_yen_per_kwh: float = Field(ge=0)
    q99_yen_per_kwh: float = Field(ge=0)
    maximum_yen_per_kwh: float = Field(ge=0)
    lag_1_day_autocorrelation: float = Field(ge=-1, le=1)
    lag_1_week_autocorrelation: float = Field(ge=-1, le=1)


class AreaForecastMetric(StrictAreaModel):
    """Store final scores for one area and model."""

    area: AreaId
    model_name: AreaModel
    mae_yen_per_kwh: float = Field(ge=0)
    rmse_yen_per_kwh: float = Field(ge=0)
    spike_mae_yen_per_kwh: float | None = Field(ge=0)
    mean_pinball_loss: float | None = Field(ge=0)
    central_interval_coverage: float | None = Field(ge=0, le=1)
    fit_seconds: float = Field(ge=0)


class AreaRiskMetric(StrictAreaModel):
    """Store rolling VaR scores for one area, method and level."""

    area: AreaId
    method: RiskMethod
    confidence_level: float = Field(gt=0.5, lt=1)
    observations: int = Field(gt=0)
    exceedances: int = Field(ge=0)
    observed_rate: float = Field(ge=0, le=1)
    kupiec_p_value: float = Field(ge=0, le=1)
    christoffersen_independence_p_value: float = Field(ge=0, le=1)
    mean_var_yen: float
    mean_expected_shortfall_yen: float


class SourceSnapshot(StrictAreaModel):
    """Identify the fiscal-year JEPX CSV version used for comparison."""

    fiscal_year: int
    filename: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bytes: int = Field(gt=0)
    rows: int = Field(gt=0)


class AreaComparisonProvenance(StrictAreaModel):
    """Link comparison results to their database, settings and fiscal-year CSVs."""

    database_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    forecast_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    risk_backtest_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_snapshots: tuple[SourceSnapshot, ...]


class AreaComparisonResult(StrictAreaModel):
    """Combine distributions, forecasts and risk validation for the nine areas."""

    schema_version: Literal[2]
    analysis_id: Literal["area-comparison-v1"]
    run_id: str
    areas: tuple[AreaId, ...]
    forecast_window: ForecastWindow
    risk_window: RiskWindow
    descriptions: tuple[AreaDescription, ...]
    forecast_metrics: tuple[AreaForecastMetric, ...]
    risk_metrics: tuple[AreaRiskMetric, ...]
    provenance: AreaComparisonProvenance

    @model_validator(mode="after")
    def validate_coverage(self) -> Self:
        """Require all nine areas and every required model and risk method combination."""
        # Fix table and chart ordering independently of set iteration.
        if self.areas != _AREA_ORDER:
            raise ValueError("Area comparison must preserve the canonical nine-area order.")
        if {row.area for row in self.descriptions} != set(self.areas):
            raise ValueError("Area descriptions must cover all nine areas.")
        if len(self.descriptions) != len(self.areas):
            raise ValueError("Area descriptions must be unique.")

        forecast_keys = {(row.area, row.model_name) for row in self.forecast_metrics}
        if len(forecast_keys) != len(self.forecast_metrics):
            raise ValueError("Area forecast metrics must be unique.")
        for area in self.areas:
            names = {model for current_area, model in forecast_keys if current_area == area}
            # Keep candidates identical across areas to isolate regional differences.
            if names != _FORECAST_MODELS:
                raise ValueError(f"Forecast model coverage is incomplete for {area}.")

        risk_keys = {(row.area, row.method, row.confidence_level) for row in self.risk_metrics}
        required_risk = {
            (area, method, level)
            for area in self.areas
            for method in _RISK_METHODS
            for level in (0.95, 0.99)
        }
        # Missing methods or duplicate rows invalidate comparisons.
        if risk_keys != required_risk or len(risk_keys) != len(self.risk_metrics):
            raise ValueError("Area risk metrics must cover five methods at two levels.")
        return self
