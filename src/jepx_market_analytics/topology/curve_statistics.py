"""日次価格曲線を位相特徴と比較するための通常統計量を計算する"""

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
    """定数系列では未定義値を作らず、形状情報がないことを0で表す"""
    if np.isclose(np.std(left), 0.0) or np.isclose(np.std(right), 0.0):
        return 0.0
    return float(np.corrcoef(left, right)[0, 1])


def summarize_curve_statistics(curve: NDArray[np.float64]) -> NDArray[np.float64]:
    """水準・傾き・周期性を表す通常統計量へ1日の曲線を要約する

    PHの追加価値を分散や周期性の代理変数と区別するため、同じ正規化済み曲線から計算する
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
        # 平坦区間を除き、符号が反転した割合で曲線の細かな凸凹を測る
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
        # 48コマの第1・第2高調波は、1日1周期と2周期の形状を直接表す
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
