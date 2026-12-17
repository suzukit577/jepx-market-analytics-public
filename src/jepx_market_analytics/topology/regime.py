"""遅延埋め込み点群の1次PHから日次リズムの規則性を測る"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
from numpy.typing import NDArray
from ripser import ripser  # type: ignore[import-untyped]

from jepx_market_analytics.topology.daily_curve import NormalizationMode, normalize_curve


@dataclass(frozen=True)
class RegimeIndicator:
    """1つの履歴窓について1次の穴の数、寿命、entropyを表す"""

    window_end: date
    point_count: int
    h1_component_count: int
    h1_total_persistence: float
    h1_max_persistence: float
    h1_persistence_entropy: float


def delay_embedding(
    series: NDArray[np.float64],
    dimension: int,
    delay: int,
    stride: int = 1,
) -> NDArray[np.float64]:
    """1変量系列を現在値から過去へ並ぶ遅延座標の点群へ変換する"""
    values = np.asarray(series, dtype=np.float64)
    if values.ndim != 1 or not np.isfinite(values).all():
        raise ValueError("Delay embedding requires a finite one-dimensional series.")
    if dimension < 2 or delay < 1 or stride < 1:
        raise ValueError("Embedding dimension, delay, and stride must be positive and valid.")
    first = (dimension - 1) * delay
    if first >= len(values):
        raise ValueError("The series is too short for the configured delay embedding.")
    # 最古の座標が系列内に収まる点から始め、未来側の値は座標へ含めない
    indices = np.arange(first, len(values), stride)
    return np.column_stack(
        [values[indices - coordinate * delay] for coordinate in range(dimension)]
    )


def summarize_regime_cloud(cloud: NDArray[np.float64]) -> tuple[int, float, float, float]:
    """Vietoris--Rips filtrationの有限な1次成分を4つの指標へ要約する"""
    points = np.asarray(cloud, dtype=np.float64)
    if points.ndim != 2 or len(points) < 3 or not np.isfinite(points).all():
        raise ValueError("Regime persistence requires at least three finite points.")
    diagram = np.asarray(ripser(points, maxdim=1)["dgms"][1], dtype=np.float64)
    if diagram.size == 0:
        return 0, 0.0, 0.0, 0.0
    finite = diagram[np.isfinite(diagram[:, 1])]
    lifetimes = finite[:, 1] - finite[:, 0]
    lifetimes = lifetimes[lifetimes > 0.0]
    if not len(lifetimes):
        return 0, 0.0, 0.0, 0.0
    total = float(np.sum(lifetimes))
    entropy = 0.0
    if len(lifetimes) > 1:
        # 点数に依存しにくい0〜1の尺度にし、窓間で複雑さを比較できるようにする
        probabilities = lifetimes / total
        entropy = float(-np.sum(probabilities * np.log(probabilities)) / np.log(len(lifetimes)))
    return len(lifetimes), total, float(np.max(lifetimes)), entropy


def rolling_regime_indicators(
    dates: tuple[date, ...],
    prices: NDArray[np.float64],
    *,
    window_days: int,
    dimension: int,
    delay_slots: int,
    subsample_stride: int,
    normalization: NormalizationMode = "zscore",
) -> list[RegimeIndicator]:
    """履歴窓を1日ずつ動かし、窓内だけで標準化した1次PH指標を返す"""
    values = np.asarray(prices, dtype=np.float64)
    if values.shape != (len(dates), 48):
        raise ValueError("Regime prices must have one 48-slot row per date.")
    if window_days < 2 or len(dates) < window_days:
        raise ValueError("Regime history is shorter than the configured window.")
    rows: list[RegimeIndicator] = []
    for end in range(window_days - 1, len(dates)):
        window_dates = dates[end - window_days + 1 : end + 1]
        if any(
            (current - previous).days != 1
            for previous, current in zip(window_dates, window_dates[1:], strict=False)
        ):
            # 日付の切れ目を連続した30分系列とみなすと、存在しない遷移が点群へ入る
            continue
        window = values[end - window_days + 1 : end + 1].reshape(-1)
        # 価格水準ではなく窓内の周期形状を比較するため、各窓を独立に正規化する
        normalized = normalize_curve(window, normalization)
        cloud = delay_embedding(normalized, dimension, delay_slots, subsample_stride)
        count, total, maximum, entropy = summarize_regime_cloud(cloud)
        rows.append(
            RegimeIndicator(
                window_end=dates[end],
                point_count=len(cloud),
                h1_component_count=count,
                h1_total_persistence=total,
                h1_max_persistence=maximum,
                h1_persistence_entropy=entropy,
            )
        )
    return rows
