"""翌日価格曲線の確率予測スコアを既知の分布で検証する"""

import numpy as np
import pytest

from jepx_market_analytics.risk.path_scoring import (
    energy_score,
    mean_offdiagonal_correlation,
    mean_pointwise_crps,
    variogram_score,
)


def test_scores_are_zero_for_a_degenerate_correct_ensemble() -> None:
    """全経路が実現曲線と一致する予測分布のスコアを0にする"""
    realized = np.linspace(10.0, 20.0, 48)
    paths = np.repeat(realized[np.newaxis, :], 100, axis=0)

    assert mean_pointwise_crps(paths, realized) == pytest.approx(0.0)
    assert energy_score(paths, realized) == pytest.approx(0.0)
    assert variogram_score(paths, realized) == pytest.approx(0.0)


def test_marginal_and_energy_scores_detect_shift_missed_by_variogram() -> None:
    """コマ共通の2円移動はCRPS・Energy Scoreに表れ、variogramには表れない"""
    realized = np.linspace(10.0, 20.0, 48)
    paths = np.repeat((realized + 2.0)[np.newaxis, :], 100, axis=0)

    assert mean_pointwise_crps(paths, realized) == pytest.approx(2.0)
    assert energy_score(paths, realized) == pytest.approx(2.0)
    # コマ共通の平行移動はvariogramに表れず、周辺分布スコアの代わりにはならない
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
