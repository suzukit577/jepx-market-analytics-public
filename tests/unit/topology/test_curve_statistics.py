"""Test daily statistics used as the baseline for PH features."""

import numpy as np

from jepx_market_analytics.topology.curve_statistics import (
    CURVE_STATISTIC_NAMES,
    summarize_curve_statistics,
)


def test_curve_statistics_identify_daily_harmonics() -> None:
    """Check that the first harmonic dominates a synthetic wave with one cycle per day."""
    slots = np.arange(48, dtype=np.float64)
    curve = np.sin(2.0 * np.pi * slots / 48.0)

    summary = summarize_curve_statistics(curve)
    metrics = dict(zip(CURVE_STATISTIC_NAMES, summary, strict=True))

    assert metrics["first_harmonic_power_ratio"] > 0.99
    assert metrics["second_harmonic_power_ratio"] < 1e-12
    assert metrics["lag_1_autocorrelation"] > 0.98


def test_curve_statistics_keep_constant_curve_finite() -> None:
    """Keep comparison inputs finite for a constant curve with no shape information."""
    summary = summarize_curve_statistics(np.full(48, 7.0, dtype=np.float64))

    np.testing.assert_allclose(summary, np.zeros(len(CURVE_STATISTIC_NAMES)))


def test_curve_statistics_reject_incomplete_day() -> None:
    """Reject incomplete curves with fewer than 48 slots."""
    with np.testing.assert_raises_regex(ValueError, "48-slot"):
        summarize_curve_statistics(np.ones(47, dtype=np.float64))
