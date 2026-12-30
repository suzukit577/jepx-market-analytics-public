"""Calculate bottleneck distances and similarity ranks for finite persistence diagrams."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
from gudhi import bottleneck_distance as gudhi_bottleneck_distance  # type: ignore[import-untyped]
from numpy.typing import NDArray

from jepx_market_analytics.topology.daily_curve import DailyCurveTopology


@dataclass(frozen=True)
class SimilarDay:
    """Store valley, peak and combined distances between query and candidate days."""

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
    """Compute distance between finite diagrams in GUDHI allowing matches to the diagonal."""
    first = np.asarray(left, dtype=np.float64).reshape(-1, 2)
    second = np.asarray(right, dtype=np.float64).reshape(-1, 2)
    if not np.isfinite(first).all() or not np.isfinite(second).all():
        raise ValueError("Bottleneck distance requires finite diagrams.")
    # The daily maximum already caps essential components, so no infinite points are silently
    # discarded.
    return float(gudhi_bottleneck_distance(first, second, e=0.0))


def combined_curve_distance(
    left: DailyCurveTopology,
    right: DailyCurveTopology,
) -> tuple[float, float, float]:
    """Take the greater of the separate valley and peak distances as the curve distance."""
    valley = bottleneck_distance(left.valley_diagram, right.valley_diagram)
    peak = bottleneck_distance(left.peak_diagram, right.peak_diagram)
    # The product space's maximum distance preserves a large difference in either diagram when
    # ranking.
    return max(valley, peak), valley, peak


def find_similar_days(
    query_date: date,
    diagrams: dict[date, DailyCurveTopology],
    top_k: int,
) -> list[SimilarDay]:
    """Rank days by diagram similarity while excluding the query day."""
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
