"""Test the shared paired moving block bootstrap."""

import numpy as np
import pytest

from jepx_market_analytics.core.statistics import paired_moving_block_bootstrap


def test_paired_moving_block_bootstrap_preserves_difference_direction() -> None:
    """Check candidate minus baseline signs and the interval for constant differences."""
    reference = np.arange(12, dtype=np.float64)
    candidate = reference + 2.0

    interval = paired_moving_block_bootstrap(
        reference,
        candidate,
        confidence_level=0.95,
        block_length=3,
        resamples=200,
        random_seed=17,
        segment_lengths=(6, 6),
    )

    assert interval.mean_difference == pytest.approx(2.0)
    assert interval.lower_bound == pytest.approx(2.0)
    assert interval.upper_bound == pytest.approx(2.0)
    assert interval.sample_size == 12


def test_paired_moving_block_bootstrap_is_reproducible_from_seed() -> None:
    """Reproduce exactly the same bootstrap interval on identical seeds and series."""
    reference = np.zeros(16, dtype=np.float64)
    candidate = np.asarray([0.0, 1.0, 2.0, 3.0] * 4, dtype=np.float64)
    first = paired_moving_block_bootstrap(
        reference,
        candidate,
        confidence_level=0.8,
        block_length=2,
        resamples=250,
        random_seed=23,
    )
    second = paired_moving_block_bootstrap(
        reference,
        candidate,
        confidence_level=0.8,
        block_length=2,
        resamples=250,
        random_seed=23,
    )

    assert first == second


def test_paired_moving_block_bootstrap_rejects_short_segment() -> None:
    """Prevent artificial time blocks spanning different origins."""
    reference = np.zeros(8, dtype=np.float64)
    candidate = np.ones(8, dtype=np.float64)

    with pytest.raises(ValueError, match="segment"):
        paired_moving_block_bootstrap(
            reference,
            candidate,
            confidence_level=0.95,
            block_length=3,
            resamples=100,
            random_seed=1,
            segment_lengths=(2, 6),
        )
