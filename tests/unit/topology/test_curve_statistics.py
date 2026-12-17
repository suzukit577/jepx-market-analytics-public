"""PH特徴の比較対象とする日次曲線統計量を検査する"""

import numpy as np

from jepx_market_analytics.topology.curve_statistics import (
    CURVE_STATISTIC_NAMES,
    summarize_curve_statistics,
)


def test_curve_statistics_identify_daily_harmonics() -> None:
    """1日1周期の合成波では第1高調波が主要な電力を持つ"""
    slots = np.arange(48, dtype=np.float64)
    curve = np.sin(2.0 * np.pi * slots / 48.0)

    summary = summarize_curve_statistics(curve)
    metrics = dict(zip(CURVE_STATISTIC_NAMES, summary, strict=True))

    assert metrics["first_harmonic_power_ratio"] > 0.99
    assert metrics["second_harmonic_power_ratio"] < 1e-12
    assert metrics["lag_1_autocorrelation"] > 0.98


def test_curve_statistics_keep_constant_curve_finite() -> None:
    """形状情報のない定数曲線でも比較モデルへ有限値だけを渡す"""
    summary = summarize_curve_statistics(np.full(48, 7.0, dtype=np.float64))

    np.testing.assert_allclose(summary, np.zeros(len(CURVE_STATISTIC_NAMES)))


def test_curve_statistics_reject_incomplete_day() -> None:
    """48コマ未満の曲線を日次形状として比較しない"""
    with np.testing.assert_raises_regex(ValueError, "48-slot"):
        summarize_curve_statistics(np.ones(47, dtype=np.float64))
