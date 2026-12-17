"""VaR超過率とKupiec無条件カバレッジ検定を検証する"""

import pytest

from jepx_market_analytics.risk.backtesting import (
    christoffersen_coverage_test,
    kupiec_coverage_test,
)


def test_kupiec_backtest_counts_strict_exceedances() -> None:
    result = kupiec_coverage_test([1.0, 3.0, 2.0, 5.0], [2.0, 2.0, 2.0, 6.0], 0.75)
    assert result.exceedances == 1
    assert result.observed_rate == 0.25
    assert result.likelihood_ratio == pytest.approx(0.0)
    assert result.p_value == pytest.approx(1.0)


def test_christoffersen_backtest_counts_exceedance_transitions() -> None:
    """連続する超過と非超過の遷移を時系列順に数える"""
    result = christoffersen_coverage_test(
        [0.0, 0.0, 2.0, 2.0, 0.0, 2.0],
        [1.0] * 6,
        0.75,
    )
    assert result.no_exceedance_to_no_exceedance == 1
    assert result.no_exceedance_to_exceedance == 2
    assert result.exceedance_to_no_exceedance == 1
    assert result.exceedance_to_exceedance == 1
    assert result.independence_likelihood_ratio == pytest.approx(0.13844293808390606)
    assert result.independence_p_value == pytest.approx(0.7098338753206082)
    assert result.conditional_coverage_likelihood_ratio == pytest.approx(1.8645353727945908)
    assert result.conditional_coverage_p_value == pytest.approx(0.3936600000000002)


def test_kupiec_matches_published_binomial_likelihood_formula() -> None:
    """250観測中10超過の既知値で尤度比とp値を数式単位に固定する"""
    result = kupiec_coverage_test([2.0] * 10 + [0.0] * 240, [1.0] * 250, 0.99)
    assert result.likelihood_ratio == pytest.approx(12.955491062356032)
    assert result.p_value == pytest.approx(0.0003189845082133811)
