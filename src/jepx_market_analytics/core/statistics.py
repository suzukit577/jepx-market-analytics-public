"""Provide statistical routines shared across analyses."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True)
class PairedBootstrapInterval:
    """Store the paired mean difference and its bootstrap confidence interval."""

    mean_difference: float
    lower_bound: float
    upper_bound: float
    confidence_level: float
    sample_size: int
    block_length: int
    resamples: int
    random_seed: int


def _validated_paired_series(
    reference_values: NDArray[np.float64],
    candidate_values: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Check finite one-dimensional pairs and subtract baseline from candidate."""
    if reference_values.ndim != 1 or candidate_values.ndim != 1:
        raise ValueError("Paired bootstrap requires one-dimensional series.")
    if reference_values.shape != candidate_values.shape or not len(reference_values):
        raise ValueError("Paired bootstrap requires equally sized non-empty series.")
    if not np.isfinite(reference_values).all() or not np.isfinite(candidate_values).all():
        raise ValueError("Paired bootstrap requires finite observations.")
    return np.asarray(candidate_values - reference_values, dtype=np.float64)


def _block_starts(
    sample_size: int,
    block_length: int,
    segment_lengths: tuple[int, ...],
) -> list[int]:
    """List moving block starts that stay within the series."""
    if not segment_lengths or any(length < block_length for length in segment_lengths):
        raise ValueError("Each bootstrap segment must contain at least one complete block.")
    if sum(segment_lengths) != sample_size:
        raise ValueError("Bootstrap segment lengths must sum to the sample size.")
    starts: list[int] = []
    offset = 0
    for length in segment_lengths:
        starts.extend(range(offset, offset + length - block_length + 1))
        offset += length
    return starts


def paired_moving_block_bootstrap(
    reference_values: NDArray[np.float64],
    candidate_values: NDArray[np.float64],
    *,
    confidence_level: float,
    block_length: int,
    resamples: int,
    random_seed: int,
    segment_lengths: tuple[int, ...] | None = None,
) -> PairedBootstrapInterval:
    """Estimate an interval for the mean difference using a moving block bootstrap.

    Difference the two series at matching times before resampling date blocks.
    This preserves shared shocks when estimating uncertainty in the mean difference.
    """
    differences = _validated_paired_series(reference_values, candidate_values)
    sample_size = len(differences)
    if not 0.0 < confidence_level < 1.0:
        raise ValueError("Bootstrap confidence level must lie strictly between zero and one.")
    if block_length <= 0 or block_length > sample_size:
        raise ValueError("Bootstrap block length must lie inside the paired series.")
    if resamples <= 0:
        raise ValueError("Bootstrap resamples must be positive.")
    if random_seed < 0:
        raise ValueError("Bootstrap random seed must be non-negative.")

    segments = segment_lengths if segment_lengths is not None else (sample_size,)
    starts = np.asarray(_block_starts(sample_size, block_length, segments), dtype=np.int64)
    blocks_per_resample = (sample_size + block_length - 1) // block_length
    generator = np.random.default_rng(random_seed)
    bootstrap_means = np.empty(resamples, dtype=np.float64)
    offsets = np.arange(block_length, dtype=np.int64)
    for sample_index in range(resamples):
        # Preserve order within blocks to avoid counting correlated half-hours as independent
        # samples.
        selected_starts = generator.choice(starts, size=blocks_per_resample, replace=True)
        selected_indices = (selected_starts[:, np.newaxis] + offsets).reshape(-1)[:sample_size]
        bootstrap_means[sample_index] = np.mean(differences[selected_indices])

    tail_probability = (1.0 - confidence_level) / 2.0
    lower, upper = np.quantile(
        bootstrap_means,
        (tail_probability, 1.0 - tail_probability),
    )
    return PairedBootstrapInterval(
        mean_difference=float(np.mean(differences)),
        lower_bound=float(lower),
        upper_bound=float(upper),
        confidence_level=confidence_level,
        sample_size=sample_size,
        block_length=block_length,
        resamples=resamples,
        random_seed=random_seed,
    )
