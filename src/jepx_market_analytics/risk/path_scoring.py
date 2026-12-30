"""Diagnose the joint day-ahead price distribution using scores and correlations across 48 slots."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

FloatMatrix = NDArray[np.float64]


def mean_pointwise_crps(
    simulated_paths: FloatMatrix,
    realized_path: NDArray[np.float64],
) -> float:
    """Average empirical CRPS over 48 slots to measure marginal accuracy."""
    simulations = len(simulated_paths)
    ordered = np.sort(simulated_paths, axis=0)
    weights = 2.0 * np.arange(1, simulations + 1, dtype=np.float64) - simulations - 1.0
    absolute_error = np.mean(np.abs(simulated_paths - realized_path), axis=0)
    ensemble_spread = np.sum(ordered * weights[:, np.newaxis], axis=0) / simulations**2
    return float(np.mean(absolute_error - ensemble_spread))


def energy_score(
    simulated_paths: FloatMatrix,
    realized_path: NDArray[np.float64],
) -> float:
    """Estimate the joint 48-slot energy score with deterministic pairs."""
    scale = np.sqrt(simulated_paths.shape[1])
    distance_to_realized = np.linalg.norm(simulated_paths - realized_path, axis=1) / scale
    # Approximate the second term with fixed cyclic pairs to avoid quadratic pair enumeration.
    paired_distance = (
        np.linalg.norm(simulated_paths - np.roll(simulated_paths, 1, axis=0), axis=1) / scale
    )
    return float(np.mean(distance_to_realized) - 0.5 * np.mean(paired_distance))


def variogram_score(
    simulated_paths: FloatMatrix,
    realized_path: NDArray[np.float64],
) -> float:
    """Average the order-0.5 variogram score equally across slot pairs."""
    left, right = np.triu_indices(simulated_paths.shape[1], k=1)
    observed = np.sqrt(np.abs(realized_path[left] - realized_path[right]))
    predicted = np.mean(
        np.sqrt(np.abs(simulated_paths[:, left] - simulated_paths[:, right])), axis=0
    )
    return float(np.mean((observed - predicted) ** 2))


def mean_offdiagonal_correlation(paths: FloatMatrix) -> tuple[float | None, int]:
    """Average correlations over varying slot pairs and return the valid pair count."""
    centered = paths - np.mean(paths, axis=0)
    sums_of_squares = np.sum(centered**2, axis=0)
    # Exclude undefined correlations involving constant slots from the mean.
    valid = np.ptp(paths, axis=0) > 0.0
    indices = np.flatnonzero(valid)
    if len(indices) < 2:
        return None, 0
    standardized = centered[:, indices] / np.sqrt(sums_of_squares[indices])
    correlations = standardized.T @ standardized
    pairs = correlations[np.triu_indices(len(indices), k=1)]
    return float(np.mean(np.clip(pairs, -1.0, 1.0))), len(pairs)


def empirical_energy_score(paths: FloatMatrix, actual: NDArray[np.float64]) -> float:
    """
    Evaluate chronological error samples with all pairs to avoid an adjacent-pair approximation.
    """
    scale = np.sqrt(paths.shape[1])
    norms = np.sum(paths**2, axis=1)
    squared = norms[:, None] + norms[None, :] - 2 * (paths @ paths.T)
    np.fill_diagonal(squared, 0.0)
    distances = np.sqrt(np.maximum(squared, 0.0))
    return float(
        (np.mean(np.linalg.norm(paths - actual, axis=1)) - 0.5 * np.mean(distances)) / scale
    )
