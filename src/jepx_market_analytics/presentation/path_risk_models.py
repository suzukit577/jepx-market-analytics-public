"""Define snapshots for scenario comparisons and rolling evaluations of day-ahead price curves."""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.presentation.analysis_models import PathRiskEstimate, PathRiskModel
from jepx_market_analytics.presentation.models import (
    ChristoffersenResult,
    KupiecResult,
    StrictModel,
)


class PathRiskReference(StrictModel):
    """Specify common purchase terms and the previous day's reference cost."""

    description: str
    mwh_per_interval: float = Field(gt=0)
    cost_yen: float = Field(gt=0)


class DailyStateParameterization(StrictModel):
    """Store shared scale and dimension settings for 48-dimensional daily changes."""

    change_scale: Literal["additive_yen_per_kwh"]
    ewma_half_life_days: float = Field(gt=0)
    ewma_initialization_days: int = Field(ge=2)
    factor_count: int = Field(gt=0, le=48)


class PathCalibration(StrictModel):
    """Store full-period calibration for one price process."""

    model: PathRiskModel
    parameters: dict[str, object]


class PathBehaviorPoint(StrictModel):
    """Represent pointwise quantiles and boundary hit rates for one process and slot."""

    model: PathRiskModel
    slot: int = Field(ge=1, le=48)
    q05_yen_per_kwh: float = Field(gt=0)
    q25_yen_per_kwh: float = Field(gt=0)
    q50_yen_per_kwh: float = Field(gt=0)
    q75_yen_per_kwh: float = Field(gt=0)
    q95_yen_per_kwh: float = Field(gt=0)
    floor_hit_rate: float = Field(ge=0, le=1)
    cap_hit_rate: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def validate_quantile_order(self) -> Self:
        """
        Check ordered pointwise quantiles and mutually exclusive boundary rates before plotting.
        """
        quantiles = (
            self.q05_yen_per_kwh,
            self.q25_yen_per_kwh,
            self.q50_yen_per_kwh,
            self.q75_yen_per_kwh,
            self.q95_yen_per_kwh,
        )
        if any(left > right for left, right in zip(quantiles[:-1], quantiles[1:], strict=True)):
            raise ValueError("Path-behavior quantiles must be non-decreasing.")
        if self.floor_hit_rate + self.cap_hit_rate > 1.0:
            raise ValueError("Path-behavior boundary hit rates must not overlap.")
        return self


class PathSampleSelection(StrictModel):
    """Specify a fixed value-independent selection rule and path generation order."""

    method: Literal["equally_spaced_indices"]
    sample_count: Literal[500]
    path_indices: tuple[int, ...]


class PathBehaviorSamplePath(StrictModel):
    """Store one fixed sample path of 48 slots for a price process."""

    model: PathRiskModel
    path_index: int = Field(ge=0)
    prices_yen_per_kwh: tuple[float, ...]

    @model_validator(mode="after")
    def validate_prices(self) -> Self:
        """Require finite positive prices in all 48 slots before plotting."""
        if len(self.prices_yen_per_kwh) != 48 or any(
            not math.isfinite(value) or value <= 0.0 for value in self.prices_yen_per_kwh
        ):
            raise ValueError("Sample path must contain 48 finite positive prices.")
        return self


class PathBehavior(StrictModel):
    """Collect next-day bands and sampled paths for 48 slots across five curve generators."""

    conditioning_date: date
    delivery_date: date
    initial_price_yen_per_kwh: float = Field(gt=0)
    simulations: int = Field(gt=0)
    price_floor_yen_per_kwh: float = Field(gt=0)
    price_cap_yen_per_kwh: float = Field(gt=0)
    model_seeds: dict[PathRiskModel, int]
    sample_selection: PathSampleSelection
    sample_path_rounding_decimals: Literal[3]
    rows: tuple[PathBehaviorPoint, ...]
    sample_paths: tuple[PathBehaviorSamplePath, ...]

    @model_validator(mode="after")
    def validate_complete_behavior(self) -> Self:
        """Require complete comparable inputs for five methods and 48 slots."""
        models = {
            "day_vector_bootstrap",
            "day_vector_bootstrap_additive",
            "filtered_day_vector_bootstrap",
            "factor_gaussian",
            "daily_ou",
        }
        expected = {(model, slot) for model in models for slot in range(1, 49)}
        actual = {(row.model, row.slot) for row in self.rows}
        if len(self.rows) != len(expected) or actual != expected:
            raise ValueError("Path behavior must contain five processes and 48 unique slots.")
        if set(self.model_seeds) != models or any(seed < 0 for seed in self.model_seeds.values()):
            raise ValueError("Path behavior must contain one non-negative seed per process.")
        if self.simulations < self.sample_selection.sample_count:
            raise ValueError("Path behavior requires at least 500 simulated paths.")
        if self.delivery_date != self.conditioning_date + timedelta(days=1):
            raise ValueError("Path-behavior delivery date must follow its conditioning date.")
        if self.price_floor_yen_per_kwh >= self.price_cap_yen_per_kwh:
            raise ValueError("Path-behavior price floor must be below its cap.")
        if not (
            self.price_floor_yen_per_kwh
            <= self.initial_price_yen_per_kwh
            <= self.price_cap_yen_per_kwh
        ):
            raise ValueError("Path-behavior initial price must lie inside configured bounds.")
        if any(
            row.q05_yen_per_kwh < self.price_floor_yen_per_kwh
            or row.q95_yen_per_kwh > self.price_cap_yen_per_kwh
            for row in self.rows
        ):
            raise ValueError("Path-behavior quantiles must lie inside configured bounds.")
        # Recheck the fixed selection formula at display time to prevent arbitrary paths in
        # processed JSON.
        expected_indices = tuple(
            position * (self.simulations - 1) // (self.sample_selection.sample_count - 1)
            for position in range(self.sample_selection.sample_count)
        )
        if self.sample_selection.path_indices != expected_indices:
            raise ValueError("Sample-path indices must follow the fixed equally spaced rule.")
        expected_sample_keys = {
            (model, path_index) for model in models for path_index in expected_indices
        }
        actual_sample_keys = {(path.model, path.path_index) for path in self.sample_paths}
        if (
            len(self.sample_paths) != len(expected_sample_keys)
            or actual_sample_keys != expected_sample_keys
        ):
            raise ValueError("Sample paths must cover every process and selected path index.")
        if any(
            min(path.prices_yen_per_kwh) < self.price_floor_yen_per_kwh
            or max(path.prices_yen_per_kwh) > self.price_cap_yen_per_kwh
            for path in self.sample_paths
        ):
            raise ValueError("Sample-path prices must lie inside configured bounds.")
        return self


class RollingPathSummary(StrictModel):
    """Store rolling results for one process and confidence level."""

    model: PathRiskModel
    confidence_level: float = Field(gt=0.5, lt=1)
    observations: int = Field(gt=0)
    exceedances: int = Field(ge=0)
    exceedance_rate: float = Field(ge=0, le=1)
    mean_var_yen: float
    mean_expected_shortfall_yen: float
    mean_pointwise_interval_coverage_rate: float = Field(ge=0, le=1)
    mean_pointwise_crps_yen_per_kwh: float = Field(ge=0)
    mean_energy_score_yen_per_kwh: float = Field(ge=0)
    mean_es_residual_on_exceedance_yen: float | None
    kupiec: KupiecResult
    christoffersen: ChristoffersenResult


class RollingPathBacktest(StrictModel):
    """Collect the common calibration window and rolling results for five scenario methods."""

    calibration_window_days: int = Field(gt=0)
    evaluation_period: tuple[date, date]
    simulations_per_origin: int = Field(gt=0)
    origin_model_count: int = Field(gt=0)
    summaries: tuple[RollingPathSummary, ...]


class PathRiskFigureResult(StrictModel):
    """Validate fixed and rolling scenario comparisons for publication figures."""

    analysis_id: Literal["path-risk-v2"]
    database_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    calibration_period: tuple[date, date]
    reference: PathRiskReference
    daily_state_parameterization: DailyStateParameterization
    calibrations: tuple[PathCalibration, ...]
    estimates: tuple[PathRiskEstimate, ...]
    path_behavior: PathBehavior
    rolling_backtest: RollingPathBacktest

    @model_validator(mode="after")
    def validate_complete_comparison(self) -> Self:
        """Require five methods at two levels in both fixed and rolling comparisons."""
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
        estimate_keys = {(row.model, row.confidence_level) for row in self.estimates}
        backtest_keys = {
            (row.model, row.confidence_level) for row in self.rolling_backtest.summaries
        }
        if estimate_keys != required or backtest_keys != required:
            raise ValueError("Path-risk result must contain five processes at two levels.")
        if {row.model for row in self.calibrations} != {model for model, _ in required}:
            raise ValueError("Path-risk result must contain five full-period calibrations.")
        return self
