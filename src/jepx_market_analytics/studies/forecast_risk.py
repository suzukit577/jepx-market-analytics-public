"""Combine point forecasts and daily error distributions for the same 48 Tokyo slots."""

from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Literal, Self

import numpy as np
from numpy.typing import NDArray
from pydantic import model_validator

from jepx_market_analytics.analytics.market_frame import load_daily_market_data
from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    PositiveFloat,
    PositiveInt,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)
from jepx_market_analytics.core.statistics import paired_moving_block_bootstrap
from jepx_market_analytics.risk.exposure import cumulative_purchase_losses_yen
from jepx_market_analytics.risk.measures import empirical_tail_risk
from jepx_market_analytics.risk.path_processes import filtered_daily_changes
from jepx_market_analytics.risk.path_scoring import (
    empirical_energy_score,
    mean_pointwise_crps,
    variogram_score,
)

type Array = NDArray[np.float64]
DAY = timedelta(days=1)


class Study(ConfigSection):
    """
    Use identical training and calibration periods for retrospective and prospective evaluation.
    """

    analysis_id: Literal["forecast-risk-v1"]
    database: ConfigPath
    database_fingerprint: Sha256
    history_start: IsoDate
    fit_end: IsoDate
    calibration_end: IsoDate
    historical_end: IsoDate
    forward_start: IsoDate
    forward_end: IsoDate
    ridge_penalty: PositiveFloat
    block_days: PositiveInt
    resamples: PositiveInt
    seed: PositiveInt

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        """
        Separate training and calibration and restrict future deliveries to 90 consecutive days in
        fiscal 2026.
        """
        if not (
            self.history_start + 7 * DAY < self.fit_end
            and self.calibration_end - self.fit_end == 365 * DAY
            and self.calibration_end + self.block_days * DAY
            <= self.historical_end
            < self.forward_start
            and self.block_days <= 90
        ):
            raise ValueError("Invalid fit, calibration or test interval.")
        if (self.forward_start, self.forward_end) != (date(2027, 1, 1), date(2027, 3, 31)):
            raise ValueError("The prospective window must cover all of 2027 Q1.")
        return self


def read_study(path: Path) -> Study:
    """Resolve the relative path to pinned market history."""
    source, spec = load_toml_model(path, Study, label="forecast-risk")
    spec.database = (source.parent / spec.database).resolve()
    return spec


def history(spec: Study) -> Array:
    """Verify the logical version and both date boundaries before reading prices."""
    verify_database_fingerprint(spec.database, spec.database_fingerprint, label=spec.analysis_id)
    market = load_daily_market_data(spec.database, "tokyo", spec.history_start, spec.historical_end)
    if market.dates[0] != spec.history_start or market.dates[-1] != spec.historical_end:
        raise ValueError("The pinned market window is incomplete.")
    return market.target_price


@dataclass(frozen=True)
class Forecast:
    """Store equally probable price curves for the point forecast date."""

    point: Array
    paths: Array


def _ridge(inputs: Array, coefficients: Array, intercept: Array) -> Array:
    """
    Apply each slot's intercept and coefficients using historical prices for the corresponding slot.
    """
    return np.asarray(intercept + (inputs * coefficients).sum(axis=-1), dtype=np.float64)


@dataclass(frozen=True)
class Calibrated:
    """
    Store regression coefficients, error distributions and initial EWMA state estimated before
    evaluation.
    """

    coefficients: Array
    intercept: Array
    errors: dict[str, Array]
    standardized: Array
    mean_change: Array
    scale: float
    origin: int

    def predict(self, past: Array) -> dict[str, Forecast]:
        """
        Update only point forecasts and variance using prior prices while keeping residuals fixed.
        """
        if (
            past.ndim != 2
            or past.shape[1] != 48
            or len(past) < self.origin
            or not np.isfinite(past).all()
        ):
            raise ValueError("Prediction needs complete 48-slot history through yesterday.")
        lagged = np.stack((past[-1], past[-7]), axis=-1)
        ridge = _ridge(lagged, self.coefficients, self.intercept)
        variance = self.scale**2
        decay = 0.5 ** (1 / 30)
        for change in np.diff(past[self.origin - 1 :], axis=0):
            variance = decay * variance + (1 - decay) * float(
                np.mean((change - self.mean_change) ** 2)
            )
        ewma = self.mean_change + np.sqrt(variance) * self.standardized
        cases = {
            "previous_day": (past[-1], self.errors["previous_day"]),
            "previous_week": (past[-7], self.errors["previous_week"]),
            "ridge": (ridge, self.errors["ridge"]),
            "ridge_additive": (ridge, self.errors["previous_day"]),
            "ewma": (past[-1], ewma),
        }
        return {
            name: Forecast(point, np.clip(point + errors, 0.01, 1000.0))
            for name, (point, errors) in cases.items()
        }


def calibrate(prices: Array, spec: Study) -> Calibrated:
    """Sample daily curves by method using only forecast errors from the 365 days after training."""
    origin = (spec.calibration_end - spec.history_start).days + 1
    fit = (spec.fit_end - spec.history_start).days + 1
    data = prices[:origin]
    if data.shape != (origin, 48) or not np.isfinite(data).all():
        raise ValueError("Incomplete calibration prices.")
    features = np.stack((data[6:-1], data[:-7]), axis=-1)
    x = features[: fit - 7]
    y = data[7:fit]
    centered = x - x.mean(axis=0)
    gram = np.einsum("thi,thj->hij", centered, centered)
    rhs = np.einsum("thi,th->hi", centered, y - y.mean(axis=0))
    coefficients = np.linalg.solve(gram + spec.ridge_penalty * np.eye(2), rhs[..., None])[..., 0]
    intercept = y.mean(axis=0) - (x.mean(axis=0) * coefficients).sum(axis=-1)
    ridge = _ridge(features[fit - 7 :], coefficients, intercept)
    errors = {
        "previous_day": data[fit:] - data[fit - 1 : -1],
        "previous_week": data[fit:] - data[fit - 7 : -7],
        "ridge": data[fit:] - ridge,
    }
    standardized, mean_change, scale = filtered_daily_changes(errors["previous_day"], 30.0, 20)
    return Calibrated(coefficients, intercept, errors, standardized, mean_change, scale, origin)


@dataclass(frozen=True)
class Score:
    """Evaluate one day's marginal and joint distributions and additional purchase costs in yen."""

    day: date
    method: str
    mae: float
    crps: float
    energy: float
    variogram: float
    coverage95: float
    width95: float
    realized_yen: float
    var95_yen: float
    var99_yen: float
    pinball95_yen: float
    excess95: bool
    excess99: bool
    es95_yen: float


def score_day(
    day: date, forecasts: dict[str, Forecast], previous: Array, actual: Array
) -> list[Score]:
    """Compare all methods with the same previous-day cost and exclude ties from exceedances."""
    loss = float(cumulative_purchase_losses_yen(actual[None, :], previous, 1.0)[0])
    rows = []
    for name, forecast in forecasts.items():
        paths = forecast.paths
        losses = cumulative_purchase_losses_yen(paths, previous, 1.0)
        tail = empirical_tail_risk(losses, 0.95)
        q = tail.var_yen
        q99 = empirical_tail_risk(losses, 0.99).var_yen
        low, high = np.quantile(paths, [0.025, 0.975], axis=0)
        rows.append(
            Score(
                day,
                name,
                float(np.mean(np.abs(actual - forecast.point))),
                mean_pointwise_crps(paths, actual),
                empirical_energy_score(paths, actual),
                variogram_score(paths, actual),
                float(np.mean((low <= actual) & (actual <= high))),
                float(np.mean(high - low)),
                loss,
                q,
                q99,
                (loss - q) * (0.95 if loss >= q else -0.05),
                loss > q,
                loss > q99,
                tail.expected_shortfall_yen,
            )
        )
    return rows


def _summary(rows: list[Score]) -> dict[str, float | int | None]:
    """Separate mean scores and exceedance counts from ES residuals on exceedance days."""
    tails = [r.realized_yen - r.es95_yen for r in rows if r.excess95]
    return {
        "days": len(rows),
        **{
            key: float(np.mean([getattr(r, key) for r in rows]))
            for key in (
                "mae",
                "crps",
                "energy",
                "variogram",
                "coverage95",
                "width95",
                "pinball95_yen",
            )
        },
        "exceedances95": sum(r.excess95 for r in rows),
        "exceedances99": sum(r.excess99 for r in rows),
        "mean_excess_over_es95_yen": float(np.mean(tails)) if tails else None,
    }


def summarize(rows: list[Score], spec: Study) -> dict[str, object]:
    """Aggregate the main comparison on shared dates and auxiliary quarterly diagnostics."""
    by_method = {
        name: [row for row in rows if row.method == name]
        for name in sorted({row.method for row in rows})
    }
    days = [r.day for r in by_method["previous_day"]]
    if any([r.day for r in group] != days for group in by_method.values()) or any(
        b - a != DAY for a, b in zip(days, days[1:], strict=False)
    ):
        raise ValueError("Paired methods must cover identical consecutive days.")
    comparisons = {}
    for key in ("mae", "crps", "energy", "pinball95_yen"):
        ref, candidate = [
            np.array([getattr(r, key) for r in by_method[method]])
            for method in ("previous_day", "ridge")
        ]
        interval = paired_moving_block_bootstrap(
            ref,
            candidate,
            confidence_level=0.95,
            block_length=spec.block_days,
            resamples=spec.resamples,
            random_seed=spec.seed,
        )
        comparisons[key] = asdict(interval)
    quarters = sorted({(d.year, (d.month - 1) // 3 + 1) for d in days})
    return {
        "start": days[0],
        "end": days[-1],
        "methods": {m: _summary(group) for m, group in by_method.items()},
        "ridge_minus_previous_day": comparisons,
        "quarters": {
            f"{year}-Q{quarter}": {
                m: _summary(
                    [
                        r
                        for r in group
                        if r.day.year == year and (r.day.month - 1) // 3 + 1 == quarter
                    ]
                )
                for m, group in by_method.items()
            }
            for year, quarter in quarters
        },
    }
