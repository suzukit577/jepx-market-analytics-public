"""Derive persistent homology features from past market state point clouds."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from ripser import ripser  # type: ignore[import-untyped]

TOPOLOGY_FEATURE_NAMES = (
    "ph_h0_total_persistence",
    "ph_h0_max_persistence",
    "ph_h1_component_count",
    "ph_h1_total_persistence",
    "ph_h1_max_persistence",
    "ph_h1_persistence_entropy",
)


def build_daily_market_states(
    target_price: NDArray[np.float64],
    system_price: NDArray[np.float64],
    matched_mwh: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Summarize 48 slots by daily price level, variation, area spread and cleared volume."""
    basis = target_price - system_price
    return np.column_stack(
        (
            np.mean(target_price, axis=1),
            np.std(target_price, axis=1),
            np.max(target_price, axis=1),
            np.mean(system_price, axis=1),
            np.std(system_price, axis=1),
            np.max(system_price, axis=1),
            np.mean(np.abs(basis), axis=1),
            np.max(np.abs(basis), axis=1),
            np.mean(matched_mwh, axis=1),
        )
    )


def _finite_lifetimes(diagram: NDArray[np.float64]) -> NDArray[np.float64]:
    """Return finite birth-death intervals excluding components that persist indefinitely."""
    if diagram.size == 0:
        return np.empty(0, dtype=np.float64)
    finite = diagram[np.isfinite(diagram[:, 1])]
    return finite[:, 1] - finite[:, 0]


def _persistence_entropy(lifetimes: NDArray[np.float64]) -> float:
    """Calculate normalized topological complexity only for positive total lifetime."""
    total = float(np.sum(lifetimes))
    if total <= 0.0 or len(lifetimes) <= 1:
        return 0.0
    probabilities = lifetimes / total
    return float(-np.sum(probabilities * np.log(probabilities)) / np.log(len(probabilities)))


def summarize_persistence(cloud: NDArray[np.float64]) -> NDArray[np.float64]:
    """Summarize zero- and one-dimensional persistent homology for one market state point cloud."""
    if cloud.ndim != 2 or cloud.shape[0] < 2:
        raise ValueError("Persistent homology requires at least two state observations.")
    scale = np.std(cloud, axis=0)
    # Standardize on each historical window so units and price levels cannot dominate distances.
    normalized = (cloud - np.mean(cloud, axis=0)) / np.where(scale > 0.0, scale, 1.0)
    diagrams = ripser(normalized, maxdim=1)["dgms"]
    connected_component_lifetimes = _finite_lifetimes(np.asarray(diagrams[0], dtype=np.float64))
    loop_lifetimes = _finite_lifetimes(np.asarray(diagrams[1], dtype=np.float64))
    return np.asarray(
        (
            float(np.sum(connected_component_lifetimes)),
            (
                float(np.max(connected_component_lifetimes))
                if connected_component_lifetimes.size
                else 0.0
            ),
            float(len(loop_lifetimes)),
            float(np.sum(loop_lifetimes)),
            float(np.max(loop_lifetimes)) if loop_lifetimes.size else 0.0,
            _persistence_entropy(loop_lifetimes),
        ),
        dtype=np.float64,
    )


def build_rolling_topology_features(
    states: NDArray[np.float64],
    lookback_days: int,
) -> NDArray[np.float64]:
    """Build point clouds strictly before each forecast date to avoid temporal leakage."""
    if states.ndim != 2 or len(states) <= lookback_days:
        raise ValueError("Market states must be longer than topology_lookback_days.")
    features = np.full((len(states), len(TOPOLOGY_FEATURE_NAMES)), np.nan, dtype=np.float64)
    for index in range(lookback_days, len(states)):
        # Exclude the target date at index and use only the preceding lookback_days for the point
        # cloud.
        features[index] = summarize_persistence(states[index - lookback_days : index])
    return features
