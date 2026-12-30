"""Test probabilistic day-ahead curve scores on known distributions."""

import numpy as np
import pytest

from jepx_market_analytics.risk.path_scoring import (
    energy_score,
    mean_offdiagonal_correlation,
    mean_pointwise_crps,
    variogram_score,
)


def test_scores_are_zero_for_a_degenerate_correct_ensemble() -> None:
    """Score zero when every simulated path matches the observed curve."""
    realized = np.linspace(10.0, 20.0, 48)
    paths = np.repeat(realized[np.newaxis, :], 100, axis=0)

    assert mean_pointwise_crps(paths, realized) == pytest.approx(0.0)
    assert energy_score(paths, realized) == pytest.approx(0.0)
    assert variogram_score(paths, realized) == pytest.approx(0.0)


def test_marginal_and_energy_scores_detect_shift_missed_by_variogram() -> None:
    """
    Check that a uniform two-yen shift affects CRPS and energy score but leaves the variogram
    unchanged.
    """
    realized = np.linspace(10.0, 20.0, 48)
    paths = np.repeat((realized + 2.0)[np.newaxis, :], 100, axis=0)

    assert mean_pointwise_crps(paths, realized) == pytest.approx(2.0)
    assert energy_score(paths, realized) == pytest.approx(2.0)
    # A uniform shift leaves the variogram unchanged, so marginal scores remain necessary.
    assert variogram_score(paths, realized) == pytest.approx(0.0)


def test_variogram_averages_unordered_pairs_with_power_one_half() -> None:
    paths = np.zeros((2, 3))
    assert variogram_score(paths, np.array([0.0, 0.0, 4.0])) == pytest.approx(8.0 / 3.0)
    assert variogram_score(np.array([[0.0, 0.0], [0.0, 4.0]]), np.array([0.0, 4.0])) == 1.0


def test_variogram_distinguishes_dependence_with_identical_marginals() -> None:
    correlated = np.vstack((np.full(48, 8.0), np.full(48, 12.0)))
    reversed_half = correlated.copy()
    reversed_half[:, 24:] = correlated[::-1, 24:]
    realized = np.full(48, 12.0)
    assert mean_pointwise_crps(correlated, realized) == mean_pointwise_crps(reversed_half, realized)
    assert variogram_score(correlated, realized) == 0.0
    assert variogram_score(reversed_half, realized) > 0.0


def test_correlation_excludes_constant_slots_and_reports_undefined_cases() -> None:
    paths = np.array([[1.0, 3.0, 0.01], [2.0, 2.0, 0.01], [3.0, 1.0, 0.01]])
    mean, pairs = mean_offdiagonal_correlation(paths)
    assert mean == pytest.approx(-1.0)
    assert pairs == 1
    assert mean_offdiagonal_correlation(np.full((2_000, 48), 0.01)) == (None, 0)
    assert mean_offdiagonal_correlation(paths[:, 1:]) == (None, 0)
