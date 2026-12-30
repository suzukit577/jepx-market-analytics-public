"""Calculate valley and peak H0 for daily prices treated as a function over 48 slots."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from gudhi import CubicalComplex  # type: ignore[import-untyped]
from numpy.typing import NDArray

type NormalizationMode = Literal["raw", "log", "mean_ratio", "zscore", "rank"]

DAILY_TOPOLOGY_FEATURE_NAMES = (
    "valley_count",
    "valley_total_persistence",
    "valley_max_persistence",
    "valley_persistence_entropy",
    "peak_count",
    "peak_total_persistence",
    "peak_max_persistence",
    "peak_persistence_entropy",
)


@dataclass(frozen=True)
class DailyCurveTopology:
    """Pair a normalized daily price curve with its valley and peak diagrams."""

    normalized_curve: NDArray[np.float64]
    valley_diagram: NDArray[np.float64]
    peak_diagram: NDArray[np.float64]


def _average_ranks(values: NDArray[np.float64]) -> NDArray[np.float64]:
    """Average ranks for ties and rescale to [0, 1] to remove price levels."""
    order = np.argsort(values, kind="stable")
    ranks = np.empty(len(values), dtype=np.float64)
    start = 0
    while start < len(values):
        end = start + 1
        while end < len(values) and values[order[end]] == values[order[start]]:
            end += 1
        # Assigning different ranks to ties would introduce artificial features into PH.
        ranks[order[start:end]] = (start + end - 1) / 2.0
        start = end
    denominator = max(len(values) - 1, 1)
    return ranks / denominator


def normalize_curve(
    curve: NDArray[np.float64],
    mode: NormalizationMode,
) -> NDArray[np.float64]:
    """
    Distinguish preprocessing choices including raw prices, level ratios and standardized values.
    """
    values = np.asarray(curve, dtype=np.float64)
    if values.ndim != 1 or len(values) < 2:
        raise ValueError("A daily curve must be a one-dimensional array with at least two slots.")
    if not np.isfinite(values).all():
        raise ValueError("A daily curve contains a non-finite value.")
    if mode == "raw":
        return values.copy()
    if mode == "log":
        if np.any(values <= 0.0):
            raise ValueError("Log normalization requires strictly positive prices.")
        return np.log(values)
    if mode == "mean_ratio":
        mean = float(np.mean(values))
        if np.isclose(mean, 0.0):
            raise ValueError("Mean-ratio normalization requires a non-zero daily mean.")
        return values / mean
    if mode == "zscore":
        scale = float(np.std(values))
        if np.isclose(scale, 0.0):
            # Map constant curves to zero without amplifying noise through an arbitrary small
            # denominator.
            return np.zeros_like(values)
        return (values - np.mean(values)) / scale
    if mode == "rank":
        return _average_ranks(values)
    raise ValueError(f"Unsupported curve normalization: {mode}.")


def sublevel_h0_diagram(values: NDArray[np.float64]) -> NDArray[np.float64]:
    """Return a finite H0 diagram from a one-dimensional GUDHI cubical complex."""
    function = np.asarray(values, dtype=np.float64)
    if function.ndim != 1 or len(function) < 2:
        raise ValueError("Sublevel persistence requires a one-dimensional function.")
    if not np.isfinite(function).all():
        raise ValueError("Sublevel persistence received a non-finite value.")

    complex_ = CubicalComplex(vertices=function)
    # Keep only H0 data because the analysis tracks valley mergers on a one-dimensional curve.
    complex_.persistence(homology_coeff_field=2, min_persistence=0.0)
    diagram = np.asarray(complex_.persistence_intervals_in_dimension(0), dtype=np.float64)
    cap = float(np.max(function))
    # Cap the essential component at the daily maximum to keep distances between days finite.
    diagram[:, 1] = np.where(np.isfinite(diagram[:, 1]), diagram[:, 1], cap)
    diagram = diagram[diagram[:, 1] > diagram[:, 0]]
    if not len(diagram):
        return diagram.reshape(-1, 2)
    order = np.lexsort((diagram[:, 1], diagram[:, 0]))
    return diagram[order]


def daily_curve_topology(
    curve: NDArray[np.float64],
    normalization: NormalizationMode = "zscore",
) -> DailyCurveTopology:
    """Preprocess daily curves and compute valleys and sign-reversed peaks separately.

    Separate diagrams prevent upward and downward shape differences from canceling each other.
    """
    normalized = normalize_curve(curve, normalization)
    return DailyCurveTopology(
        normalized_curve=normalized,
        valley_diagram=sublevel_h0_diagram(normalized),
        peak_diagram=sublevel_h0_diagram(-normalized),
    )


def _diagram_summary(diagram: NDArray[np.float64]) -> tuple[float, float, float, float]:
    """Summarize one diagram by count, total lifetime, maximum lifetime and normalized entropy."""
    if diagram.size == 0:
        return 0.0, 0.0, 0.0, 0.0
    lifetimes = diagram[:, 1] - diagram[:, 0]
    total = float(np.sum(lifetimes))
    entropy = 0.0
    if total > 0.0 and len(lifetimes) > 1:
        probabilities = lifetimes / total
        entropy = float(-np.sum(probabilities * np.log(probabilities)) / np.log(len(lifetimes)))
    return float(len(lifetimes)), total, float(np.max(lifetimes)), entropy


def summarize_daily_curve(topology: DailyCurveTopology) -> NDArray[np.float64]:
    """Return eight predictive statistics keeping valleys and peaks distinct."""
    return np.asarray(
        (*_diagram_summary(topology.valley_diagram), *_diagram_summary(topology.peak_diagram)),
        dtype=np.float64,
    )
