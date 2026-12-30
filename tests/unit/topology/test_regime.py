"""Test delay embeddings and Rips H1 on synthetic signals."""

from datetime import date, timedelta

import numpy as np

from jepx_market_analytics.topology.regime import (
    delay_embedding,
    rolling_regime_indicators,
    summarize_regime_cloud,
)


def test_periodic_signal_has_more_persistent_loop_than_noise() -> None:
    """Expect the main loop of a periodic signal to outlast loops in equally long noise."""
    time = np.arange(14 * 48, dtype=np.float64)
    periodic = np.sin(2.0 * np.pi * time / 48.0)
    noise = np.random.default_rng(577).normal(size=len(time))

    periodic_summary = summarize_regime_cloud(delay_embedding(periodic, 4, 4, 4))
    noise_summary = summarize_regime_cloud(delay_embedding(noise, 4, 4, 4))

    assert periodic_summary[2] > 1.0
    assert periodic_summary[2] > noise_summary[2]


def test_delay_embedding_uses_only_past_coordinates() -> None:
    """Check that each point contains only current and specified lagged values."""
    series = np.arange(10, dtype=np.float64)

    cloud = delay_embedding(series, dimension=3, delay=2, stride=2)

    np.testing.assert_array_equal(cloud, [[4.0, 2.0, 0.0], [6.0, 4.0, 2.0], [8.0, 6.0, 4.0]])


def test_regime_windows_do_not_cross_missing_dates() -> None:
    """Return only contiguous windows without bridging missing days."""
    all_dates = tuple(date(2026, 1, 1) + timedelta(days=index) for index in range(8))
    dates = all_dates[:3] + all_dates[4:]
    prices = np.tile(np.arange(48, dtype=np.float64), (len(dates), 1))

    rows = rolling_regime_indicators(
        dates,
        prices,
        window_days=3,
        dimension=3,
        delay_slots=2,
        subsample_stride=4,
    )

    assert [row.window_end for row in rows] == [all_dates[2], all_dates[6], all_dates[7]]
