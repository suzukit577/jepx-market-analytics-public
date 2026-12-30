"""Compute conventional daily curve statistics for comparison with topology."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

CURVE_STATISTIC_NAMES = (
    "value_range",
    "mean_absolute_ramp",
    "maximum_absolute_ramp",
    "ramp_reversal_rate",
    "lag_1_autocorrelation",
    "spectral_entropy",
    "first_harmonic_power_ratio",
    "second_harmonic_power_ratio",
)


def _safe_correlation(left: NDArray[np.float64], right: NDArray[np.float64]) -> float:
    """Use zero for a constant series to represent absent shape information."""
    if np.isclose(np.std(left), 0.0) or np.isclose(np.std(right), 0.0):
        return 0.0
    return float(np.corrcoef(left, right)[0, 1])


def summarize_curve_statistics(curve: NDArray[np.float64]) -> NDArray[np.float64]:
    """Summarize a daily curve by level, slope and periodicity.

    Use the same normalized curve to distinguish incremental PH value from variance or
    periodicity effects.
    """
    values = np.asarray(curve, dtype=np.float64)
    if values.ndim != 1 or len(values) != 48:
        raise ValueError("Curve statistics require one complete 48-slot day.")
    if not np.isfinite(values).all():
        raise ValueError("Curve statistics received a non-finite value.")

    ramps = np.diff(values)
    nonzero_ramps = ramps[~np.isclose(ramps, 0.0)]
    if len(nonzero_ramps) < 2:
        reversal_rate = 0.0
    else:
        # Measure local roughness by the proportion of sign changes excluding flat segments.
        reversal_rate = float(np.mean(np.sign(nonzero_ramps[1:]) != np.sign(nonzero_ramps[:-1])))

    centered = values - np.mean(values)
    power = np.abs(np.fft.rfft(centered)) ** 2
    positive_frequency_power = power[1:]
    total_power = float(np.sum(positive_frequency_power))
    if np.isclose(total_power, 0.0):
        spectral_entropy = 0.0
        first_harmonic_ratio = 0.0
        second_harmonic_ratio = 0.0
    else:
        proportions = positive_frequency_power / total_power
        positive = proportions[proportions > 0.0]
        denominator = np.log(len(positive_frequency_power))
        spectral_entropy = (
            float(-np.sum(positive * np.log(positive)) / denominator) if denominator > 0.0 else 0.0
        )
        # The first two harmonics over 48 slots capture one and two cycles per day.
        first_harmonic_ratio = float(proportions[0])
        second_harmonic_ratio = float(proportions[1])

    return np.asarray(
        (
            float(np.ptp(values)),
            float(np.mean(np.abs(ramps))),
            float(np.max(np.abs(ramps))),
            reversal_rate,
            _safe_correlation(values[1:], values[:-1]),
            spectral_entropy,
            first_harmonic_ratio,
            second_harmonic_ratio,
        ),
        dtype=np.float64,
    )
