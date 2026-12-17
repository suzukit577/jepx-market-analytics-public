"""有限なpersistence diagram間のbottleneck距離と類似順位を計算する"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
from gudhi import bottleneck_distance as gudhi_bottleneck_distance  # type: ignore[import-untyped]
from numpy.typing import NDArray

from jepx_market_analytics.topology.daily_curve import DailyCurveTopology


@dataclass(frozen=True)
class SimilarDay:
    """照会日と候補日の谷・山の距離、および合成距離を表す"""

    query_date: date
    similar_date: date
    rank: int
    combined_distance: float
    valley_distance: float
    peak_distance: float


def bottleneck_distance(
    left: NDArray[np.float64],
    right: NDArray[np.float64],
) -> float:
    """GUDHIで、対角線への対応を許した有限diagram間距離を返す"""
    first = np.asarray(left, dtype=np.float64).reshape(-1, 2)
    second = np.asarray(right, dtype=np.float64).reshape(-1, 2)
    if not np.isfinite(first).all() or not np.isfinite(second).all():
        raise ValueError("Bottleneck distance requires finite diagrams.")
    # essential成分は日内最大値で有限化済みなので、無限点の黙示的除外は起きない
    return float(gudhi_bottleneck_distance(first, second, e=0.0))


def combined_curve_distance(
    left: DailyCurveTopology,
    right: DailyCurveTopology,
) -> tuple[float, float, float]:
    """谷と山の距離を別々に計算し、その大きい方を曲線全体の距離とする"""
    valley = bottleneck_distance(left.valley_diagram, right.valley_diagram)
    peak = bottleneck_distance(left.peak_diagram, right.peak_diagram)
    # 積空間のL-infinity距離なら、片方の構造差を平均で薄めずに順位へ反映できる
    return max(valley, peak), valley, peak


def find_similar_days(
    query_date: date,
    diagrams: dict[date, DailyCurveTopology],
    top_k: int,
) -> list[SimilarDay]:
    """照会日自身を除き、谷と山のdiagramが近い日を上位から返す"""
    if query_date not in diagrams:
        raise ValueError(f"Query date is not available: {query_date}.")
    if top_k <= 0 or top_k >= len(diagrams):
        raise ValueError("top_k must be positive and smaller than the number of days.")
    query = diagrams[query_date]
    distances: list[tuple[float, date, float, float]] = []
    for candidate_date, candidate in diagrams.items():
        if candidate_date == query_date:
            continue
        combined, valley, peak = combined_curve_distance(query, candidate)
        distances.append((combined, candidate_date, valley, peak))
    distances.sort(key=lambda item: (item[0], item[1]))
    return [
        SimilarDay(query_date, candidate_date, rank, combined, valley, peak)
        for rank, (combined, candidate_date, valley, peak) in enumerate(distances[:top_k], start=1)
    ]
