"""VaR予測の超過頻度と連続性を二項尤度で検証する"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike

from jepx_market_analytics.risk.measures import validate_confidence_level, validated_losses


@dataclass(frozen=True)
class KupiecTestResult:
    """VaR超過率とKupiec無条件カバレッジ検定の結果を保持する"""

    observations: int
    exceedances: int
    expected_rate: float
    observed_rate: float
    likelihood_ratio: float
    p_value: float


@dataclass(frozen=True)
class ChristoffersenTestResult:
    """VaR超過の独立性と条件付きカバレッジ検定の結果を保持する"""

    no_exceedance_to_no_exceedance: int
    no_exceedance_to_exceedance: int
    exceedance_to_no_exceedance: int
    exceedance_to_exceedance: int
    independence_likelihood_ratio: float
    independence_p_value: float
    conditional_coverage_likelihood_ratio: float
    conditional_coverage_p_value: float


def _log_bernoulli_likelihood(successes: int, total: int, probability: float) -> float:
    """境界確率でも未定義な対数を評価せず二項対数尤度を返す"""
    failures = total - successes
    result = 0.0
    if successes:
        result += successes * math.log(probability)
    if failures:
        result += failures * math.log1p(-probability)
    return result


def kupiec_coverage_test(
    realized_losses: ArrayLike,
    forecast_var: ArrayLike,
    confidence_level: float,
) -> KupiecTestResult:
    """実現損失がVaRを超えた比率の無条件カバレッジを検定する"""
    losses = validated_losses(realized_losses)
    thresholds = validated_losses(forecast_var)
    validate_confidence_level(confidence_level)
    if losses.shape != thresholds.shape:
        raise ValueError("Realized losses and forecast VaR must have the same shape.")
    exceedances = int(np.count_nonzero(losses > thresholds))
    observations = int(losses.size)
    expected_rate = 1.0 - confidence_level
    observed_rate = exceedances / observations
    null_log_likelihood = _log_bernoulli_likelihood(exceedances, observations, expected_rate)
    if exceedances in (0, observations):
        alternative_log_likelihood = 0.0
    else:
        alternative_log_likelihood = _log_bernoulli_likelihood(
            exceedances, observations, observed_rate
        )
    likelihood_ratio = max(0.0, 2.0 * (alternative_log_likelihood - null_log_likelihood))
    # 自由度1のカイ二乗分布の生存関数はerfcで依存追加なしに厳密計算できる
    p_value = math.erfc(math.sqrt(likelihood_ratio / 2.0))
    return KupiecTestResult(
        observations=observations,
        exceedances=exceedances,
        expected_rate=expected_rate,
        observed_rate=observed_rate,
        likelihood_ratio=likelihood_ratio,
        p_value=p_value,
    )


def christoffersen_coverage_test(
    realized_losses: ArrayLike,
    forecast_var: ArrayLike,
    confidence_level: float,
) -> ChristoffersenTestResult:
    """VaR超過列の1次マルコフ独立性と条件付きカバレッジを検定する"""
    losses = validated_losses(realized_losses)
    thresholds = validated_losses(forecast_var)
    validate_confidence_level(confidence_level)
    if losses.shape != thresholds.shape:
        raise ValueError("Realized losses and forecast VaR must have the same shape.")
    indicators = losses > thresholds
    previous = indicators[:-1]
    current = indicators[1:]
    n00 = int(np.count_nonzero(~previous & ~current))
    n01 = int(np.count_nonzero(~previous & current))
    n10 = int(np.count_nonzero(previous & ~current))
    n11 = int(np.count_nonzero(previous & current))
    transitions = n00 + n01 + n10 + n11
    pooled_rate = (n01 + n11) / transitions
    rate_after_no_exceedance = n01 / (n00 + n01) if n00 + n01 else 0.0
    rate_after_exceedance = n11 / (n10 + n11) if n10 + n11 else 0.0
    null_log_likelihood = _log_bernoulli_likelihood(n01 + n11, transitions, pooled_rate)
    alternative_log_likelihood = _log_bernoulli_likelihood(
        n01, n00 + n01, rate_after_no_exceedance
    ) + _log_bernoulli_likelihood(n11, n10 + n11, rate_after_exceedance)
    independence_lr = max(0.0, 2.0 * (alternative_log_likelihood - null_log_likelihood))
    independence_p_value = math.erfc(math.sqrt(independence_lr / 2.0))
    unconditional = kupiec_coverage_test(losses, thresholds, confidence_level)
    conditional_lr = unconditional.likelihood_ratio + independence_lr
    # 自由度2のカイ二乗分布では生存関数がexp(-x/2)となる
    conditional_p_value = math.exp(-conditional_lr / 2.0)
    return ChristoffersenTestResult(
        no_exceedance_to_no_exceedance=n00,
        no_exceedance_to_exceedance=n01,
        exceedance_to_no_exceedance=n10,
        exceedance_to_exceedance=n11,
        independence_likelihood_ratio=independence_lr,
        independence_p_value=independence_p_value,
        conditional_coverage_likelihood_ratio=conditional_lr,
        conditional_coverage_p_value=conditional_p_value,
    )
