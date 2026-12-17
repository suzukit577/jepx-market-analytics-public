"""遅延埋め込み点群とRips H1の合成信号上の挙動を検査する"""

from datetime import date, timedelta

import numpy as np

from jepx_market_analytics.topology.regime import (
    delay_embedding,
    rolling_regime_indicators,
    summarize_regime_cloud,
)


def test_periodic_signal_has_more_persistent_loop_than_noise() -> None:
    """周期信号の主要な1次穴が、同じ長さの乱数系列より長く残る"""
    time = np.arange(14 * 48, dtype=np.float64)
    periodic = np.sin(2.0 * np.pi * time / 48.0)
    noise = np.random.default_rng(577).normal(size=len(time))

    periodic_summary = summarize_regime_cloud(delay_embedding(periodic, 4, 4, 4))
    noise_summary = summarize_regime_cloud(delay_embedding(noise, 4, 4, 4))

    assert periodic_summary[2] > 1.0
    assert periodic_summary[2] > noise_summary[2]


def test_delay_embedding_uses_only_past_coordinates() -> None:
    """各点が現在値と指定lagの過去値だけを含むことを確かめる"""
    series = np.arange(10, dtype=np.float64)

    cloud = delay_embedding(series, dimension=3, delay=2, stride=2)

    np.testing.assert_array_equal(cloud, [[4.0, 2.0, 0.0], [6.0, 4.0, 2.0], [8.0, 6.0, 4.0]])


def test_regime_windows_do_not_cross_missing_dates() -> None:
    """欠損日の前後を連続系列として結ばず、連続した履歴窓だけを返す"""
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
