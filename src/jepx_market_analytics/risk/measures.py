"""Calculate VaR and expected shortfall using empirical and normal distributions."""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

FloatVector = NDArray[np.float64]
type TailRiskMethod = Literal[
    "historical",
    "season_time_historical",
    "ewma_filtered_historical",
    "variance_covariance",
    "gaussian_monte_carlo",
]


@dataclass(frozen=True)
class TailRiskEstimate:
    """Summarize the loss distribution for one method and confidence level."""

    method: TailRiskMethod
    confidence_level: float
    observations: int
    mean_loss_yen: float
    volatility_yen: float
    var_yen: float
    expected_shortfall_yen: float


def validated_losses(losses: ArrayLike) -> FloatVector:
    """Create a finite one-dimensional loss sample with enough observations for estimation."""
    values = np.asarray(losses, dtype=np.float64)
    if values.ndim != 1 or values.size < 2:
        raise ValueError("Losses must be a one-dimensional sample with at least two values.")
    if not np.isfinite(values).all():
        raise ValueError("Losses must contain only finite values.")
    return values


def validate_confidence_level(confidence_level: float) -> None:
    """Require a confidence level in the open interval for right-tail risk."""
    if not math.isfinite(confidence_level) or not 0.5 < confidence_level < 1.0:
        raise ValueError("confidence_level must lie strictly between 0.5 and 1.0.")


def empirical_tail_risk(
    losses: ArrayLike,
    confidence_level: float,
    *,
    method: Literal[
        "historical",
        "season_time_historical",
        "ewma_filtered_historical",
        "gaussian_monte_carlo",
    ] = "historical",
) -> TailRiskEstimate:
    """Compute nearest-rank VaR and the mean of the upper tail by rank."""
    values = validated_losses(losses)
    validate_confidence_level(confidence_level)
    ordered = np.sort(values)
    # Use nearest-rank VaR and average sorted losses from zero-based index floor(confidence * n) for
    # ES.
    var_index = math.ceil(confidence_level * values.size) - 1
    tail_start = math.floor(confidence_level * values.size)
    return TailRiskEstimate(
        method=method,
        confidence_level=confidence_level,
        observations=int(values.size),
        mean_loss_yen=float(np.mean(values)),
        volatility_yen=float(np.std(values, ddof=1)),
        var_yen=float(ordered[var_index]),
        expected_shortfall_yen=float(np.mean(ordered[tail_start:])),
    )


def ewma_filtered_scenarios(
    losses: ArrayLike,
    half_life_observations: float,
    initialization_observations: int,
) -> FloatVector:
    """Rescale empirical residuals standardized by EWMA variance to the latest variance."""
    values = validated_losses(losses)
    if not math.isfinite(half_life_observations) or half_life_observations <= 0:
        raise ValueError("half_life_observations must be finite and positive.")
    if not 2 <= initialization_observations < values.size:
        raise ValueError("initialization_observations must lie between 2 and sample size - 1.")

    mean = float(np.mean(values))
    centered = values - mean
    variance = float(np.var(centered[:initialization_observations], ddof=1))
    if not math.isfinite(variance) or variance <= 0:
        # A constant sample has no dispersion. Its filtered scenarios all equal the sample mean.
        if np.all(centered == 0.0):
            return np.full_like(values, mean)
        raise ValueError("EWMA initialization sample must have positive volatility.")
    decay = math.exp(math.log(0.5) / half_life_observations)
    residuals = np.empty_like(centered)
    initial_volatility = math.sqrt(variance)
    residuals[:initialization_observations] = (
        centered[:initialization_observations] / initial_volatility
    )
    for index in range(initialization_observations, centered.size):
        volatility = math.sqrt(variance)
        residuals[index] = centered[index] / volatility
        # Update variance only after computing the slot residual to prevent look-ahead.
        variance = decay * variance + (1.0 - decay) * centered[index] ** 2

    # Estimate the mean over the fixed window and use EWMA only to track variance.
    return np.asarray(mean + math.sqrt(variance) * residuals, dtype=np.float64)


def gaussian_tail_risk(losses: ArrayLike, confidence_level: float) -> TailRiskEstimate:
    """Return variance-covariance VaR and ES using the sample mean and sample standard deviation."""
    values = validated_losses(losses)
    validate_confidence_level(confidence_level)
    mean = float(np.mean(values))
    volatility = float(np.std(values, ddof=1))
    standard_normal = NormalDist()
    quantile = standard_normal.inv_cdf(confidence_level)
    # Use the standard normal density for closed-form variance-covariance ES without simulation
    # noise.
    density = math.exp(-(quantile**2) / 2.0) / math.sqrt(2.0 * math.pi)
    return TailRiskEstimate(
        method="variance_covariance",
        confidence_level=confidence_level,
        observations=int(values.size),
        mean_loss_yen=mean,
        volatility_yen=volatility,
        var_yen=mean + quantile * volatility,
        expected_shortfall_yen=mean + volatility * density / (1.0 - confidence_level),
    )
