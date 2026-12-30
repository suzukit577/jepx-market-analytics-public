"""Generate the next 48 prices jointly as a daily state."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray

FloatMatrix = NDArray[np.float64]
ParameterValue = float | list[float] | list[list[float]]
ProcessName = Literal[
    "day_vector_bootstrap",
    "day_vector_bootstrap_additive",
    "filtered_day_vector_bootstrap",
    "factor_gaussian",
    "daily_ou",
]
PATH_PROCESS_NAMES: tuple[ProcessName, ...] = (
    "day_vector_bootstrap",
    "day_vector_bootstrap_additive",
    "filtered_day_vector_bootstrap",
    "factor_gaussian",
    "daily_ou",
)


@dataclass(frozen=True)
class ProcessCalibration:
    """Store only the daily state estimates needed for reruns and comparison."""

    model: ProcessName
    parameters: dict[str, ParameterValue]

    def to_dict(self) -> dict[str, object]:
        """Convert to a dictionary suitable for JSON artifacts."""
        return asdict(self)


def _validated_prices(prices: FloatMatrix) -> FloatMatrix:
    """Return a finite 48-slot price matrix suitable for estimation across days."""
    values = np.asarray(prices, dtype=np.float64)
    if values.ndim != 2 or values.shape[1] != 48 or values.shape[0] < 30:
        raise ValueError("Price history must contain at least 30 complete 48-interval days.")
    if not np.isfinite(values).all():
        raise ValueError("Price history must contain finite values.")
    return values


def _daily_additive_changes(values: FloatMatrix) -> FloatMatrix:
    """
    Difference matching slots on consecutive calendar days to get additive changes in 48 dimensions.
    """
    return np.diff(values, axis=0)


def _fit_ar1(
    values: NDArray[np.float64],
) -> tuple[float, float, NDArray[np.float64]]:
    """
    Fit a stationary AR(1) with intercept to daily residuals for one slot and return innovations.
    """
    previous = values[:-1]
    current = values[1:]
    design = np.column_stack((np.ones_like(previous), previous))
    intercept, raw_phi = np.linalg.lstsq(design, current, rcond=None)[0]
    phi = float(np.clip(raw_phi, 0.0, 0.9999))
    long_run_mean = float(intercept / (1.0 - phi))
    innovations = current - (intercept + phi * previous)
    return phi, long_run_mean, innovations


def _positive_semidefinite_covariance(values: FloatMatrix) -> FloatMatrix:
    """Clip only negative sample covariance eigenvalues caused by rounding to zero."""
    covariance = np.asarray(np.cov(values, rowvar=False, ddof=1), dtype=np.float64)
    symmetric = (covariance + covariance.T) / 2.0
    eigenvalues, eigenvectors = np.linalg.eigh(symmetric)
    clipped = np.maximum(eigenvalues, 0.0)
    return np.asarray((eigenvectors * clipped) @ eigenvectors.T, dtype=np.float64)


def filtered_daily_changes(
    changes: FloatMatrix,
    half_life_days: float,
    initialization_days: int,
) -> tuple[FloatMatrix, NDArray[np.float64], float]:
    """Standardize daily changes by past EWMA scales and return the most recent daily scale."""
    if not math.isfinite(half_life_days) or half_life_days <= 0.0:
        raise ValueError("EWMA half-life must be finite and positive.")
    if not 2 <= initialization_days < len(changes):
        raise ValueError("EWMA initialization days must lie between 2 and observations - 1.")
    mean_change = np.mean(changes, axis=0)
    centered = changes - mean_change[np.newaxis, :]
    daily_variances = np.mean(centered**2, axis=1)
    variance = float(np.mean(daily_variances[:initialization_days]))
    if not math.isfinite(variance) or variance <= 0.0:
        raise ValueError("EWMA initialization sample must have positive daily volatility.")
    residuals = np.empty_like(centered)
    residuals[:initialization_days] = centered[:initialization_days] / math.sqrt(variance)
    decay = math.exp(math.log(0.5) / half_life_days)
    for index in range(initialization_days, len(centered)):
        residuals[index] = centered[index] / math.sqrt(variance)
        # Standardize daily changes before updating variance to prevent look-ahead.
        variance = decay * variance + (1.0 - decay) * float(daily_variances[index])
    return residuals, mean_change, math.sqrt(variance)


def calibrate_process(
    prices: FloatMatrix,
    model: ProcessName,
    *,
    ewma_half_life_days: float = 30.0,
    ewma_initialization_days: int = 20,
    factor_count: int = 5,
) -> ProcessCalibration:
    """Fit all methods on the same 48-dimensional history and state their distinct assumptions."""
    values = _validated_prices(prices)
    additive_changes = _daily_additive_changes(values)
    if model == "day_vector_bootstrap":
        if np.any(values <= 0.0):
            raise ValueError("Multiplicative daily bootstrap requires positive prices.")
        log_changes = np.diff(np.log(values), axis=0)
        return ProcessCalibration(
            model,
            {
                "daily_change_observations": float(len(log_changes)),
                "mean_daily_log_change_norm": float(np.mean(np.linalg.norm(log_changes, axis=1))),
            },
        )
    if model == "day_vector_bootstrap_additive":
        return ProcessCalibration(
            model,
            {
                "daily_change_observations": float(len(additive_changes)),
                "mean_daily_additive_change_norm": float(
                    np.mean(np.linalg.norm(additive_changes, axis=1))
                ),
            },
        )
    if model == "filtered_day_vector_bootstrap":
        _, mean_change, current_scale = filtered_daily_changes(
            additive_changes,
            ewma_half_life_days,
            ewma_initialization_days,
        )
        return ProcessCalibration(
            model,
            {
                "daily_change_observations": float(len(additive_changes)),
                "ewma_half_life_days": float(ewma_half_life_days),
                "ewma_initialization_days": float(ewma_initialization_days),
                "current_daily_scale": current_scale,
                "mean_daily_change": mean_change.tolist(),
            },
        )
    if model == "factor_gaussian":
        maximum_factors = min(len(additive_changes) - 1, additive_changes.shape[1])
        if not 1 <= factor_count <= maximum_factors:
            raise ValueError("Factor count exceeds the estimable daily-change rank.")
        mean_change = np.mean(additive_changes, axis=0)
        centered = additive_changes - mean_change[np.newaxis, :]
        _, singular_values, right_vectors = np.linalg.svd(centered, full_matrices=False)
        components = right_vectors[:factor_count]
        factor_scales = singular_values[:factor_count] / math.sqrt(len(centered) - 1)
        reconstructed = (centered @ components.T) @ components
        residual = centered - reconstructed
        residual_scales = np.maximum(np.std(residual, axis=0, ddof=1), 1e-8)
        explained_variance = singular_values**2
        total_explained_variance = float(np.sum(explained_variance))
        explained_variance_ratio = (
            float(np.sum(explained_variance[:factor_count]) / total_explained_variance)
            if total_explained_variance > 0.0
            else 0.0
        )
        return ProcessCalibration(
            model,
            {
                "factor_count": float(factor_count),
                "mean_daily_change": mean_change.tolist(),
                "factor_components": components.tolist(),
                "factor_scales": factor_scales.tolist(),
                "residual_scales": residual_scales.tolist(),
                "explained_variance_ratio": explained_variance_ratio,
            },
        )
    if model != "daily_ou":
        raise ValueError(f"Unsupported price process: {model}.")

    seasonal_mean = np.mean(values, axis=0)
    residuals = values - seasonal_mean[np.newaxis, :]
    fitted = tuple(_fit_ar1(residuals[:, slot]) for slot in range(48))
    innovations = np.column_stack([value[2] for value in fitted])
    innovation_covariance = _positive_semidefinite_covariance(innovations)
    return ProcessCalibration(
        model,
        {
            "seasonal_mean": seasonal_mean.tolist(),
            "phi_per_day": [value[0] for value in fitted],
            "long_run_mean_residual": [value[1] for value in fitted],
            "innovation_covariance": innovation_covariance.tolist(),
        },
    )


def _scalar(parameters: dict[str, ParameterValue], key: str) -> float:
    """Validate scalar calibration entries in both type checks and runtime checks."""
    value = parameters[key]
    if not isinstance(value, float) or not math.isfinite(value):
        raise ValueError(f"Calibration parameter {key} must be a finite scalar.")
    return value


def _vector(parameters: dict[str, ParameterValue], key: str) -> NDArray[np.float64]:
    """Return a one-dimensional calibration entry as a finite numeric array."""
    value = np.asarray(parameters[key], dtype=np.float64)
    if value.ndim != 1 or not np.isfinite(value).all():
        raise ValueError(f"Calibration parameter {key} must be a finite vector.")
    return value


def _matrix(parameters: dict[str, ParameterValue], key: str) -> NDArray[np.float64]:
    """Return a two-dimensional calibration entry as a finite numeric array."""
    value = np.asarray(parameters[key], dtype=np.float64)
    if value.ndim != 2 or not np.isfinite(value).all():
        raise ValueError(f"Calibration parameter {key} must be a finite matrix.")
    return value


def _bounded_prices(prices: FloatMatrix, floor: float, cap: float) -> FloatMatrix:
    """
    Bound simulations by the market price floor and an analytical ceiling for numerical stability.
    """
    return np.clip(prices, floor, cap)


def simulate_price_paths(
    prices: FloatMatrix,
    calibration: ProcessCalibration,
    simulations: int,
    random_seed: int,
    *,
    price_floor: float,
    price_cap: float,
) -> FloatMatrix:
    """Generate all 48 next-day slots jointly from a fitted daily state model."""
    values = _validated_prices(prices)
    if simulations < 1_000 or price_floor >= price_cap:
        raise ValueError("Path simulation requires 1000 paths and valid price bounds.")
    generator = np.random.default_rng(random_seed)
    parameters = calibration.parameters
    additive_changes = _daily_additive_changes(values)

    if calibration.model == "day_vector_bootstrap":
        log_changes = np.diff(np.log(values), axis=0)
        indices = generator.integers(0, len(log_changes), size=simulations)
        paths = np.exp(np.log(values[-1])[np.newaxis, :] + log_changes[indices])
        return _bounded_prices(paths, price_floor, price_cap)
    if calibration.model == "day_vector_bootstrap_additive":
        indices = generator.integers(0, len(additive_changes), size=simulations)
        return _bounded_prices(
            values[-1][np.newaxis, :] + additive_changes[indices],
            price_floor,
            price_cap,
        )
    if calibration.model == "filtered_day_vector_bootstrap":
        residuals, mean_change, current_scale = filtered_daily_changes(
            additive_changes,
            _scalar(parameters, "ewma_half_life_days"),
            int(_scalar(parameters, "ewma_initialization_days")),
        )
        indices = generator.integers(0, len(residuals), size=simulations)
        changes = mean_change[np.newaxis, :] + current_scale * residuals[indices]
        return _bounded_prices(values[-1][np.newaxis, :] + changes, price_floor, price_cap)
    if calibration.model == "factor_gaussian":
        mean_change = _vector(parameters, "mean_daily_change")
        components = _matrix(parameters, "factor_components")
        factor_scales = _vector(parameters, "factor_scales")
        residual_scales = _vector(parameters, "residual_scales")
        factor_draws = generator.normal(size=(simulations, len(factor_scales)))
        factor_changes = (factor_draws * factor_scales[np.newaxis, :]) @ components
        residual_changes = generator.normal(size=(simulations, 48)) * residual_scales
        paths = values[-1][np.newaxis, :] + mean_change + factor_changes + residual_changes
        return _bounded_prices(paths, price_floor, price_cap)
    if calibration.model != "daily_ou":
        raise ValueError(f"Unsupported price process: {calibration.model}.")
    seasonal_mean = _vector(parameters, "seasonal_mean")
    phi = _vector(parameters, "phi_per_day")
    long_run_mean = _vector(parameters, "long_run_mean_residual")
    innovation_covariance = _matrix(parameters, "innovation_covariance")
    previous_residual = values[-1] - seasonal_mean
    innovation_draws = generator.multivariate_normal(
        np.zeros(48, dtype=np.float64),
        innovation_covariance,
        size=simulations,
        check_valid="raise",
    )
    residuals = long_run_mean + phi * (previous_residual - long_run_mean) + innovation_draws
    return _bounded_prices(seasonal_mean + residuals, price_floor, price_cap)
