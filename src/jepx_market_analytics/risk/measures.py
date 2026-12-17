"""経験分布と正規近似からVaRおよびExpected Shortfallを計算する"""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

FloatVector = NDArray[np.float64]
type TailRiskMethod = Literal[
    "historical",
    "season_time_historical",
    "ewma_filtered_historical",
    "variance_covariance",
    "gaussian_monte_carlo",
]


@dataclass(frozen=True)
class TailRiskEstimate:
    """1つの方式と信頼水準に対する損失分布の要約を表す"""

    method: TailRiskMethod
    confidence_level: float
    observations: int
    mean_loss_yen: float
    volatility_yen: float
    var_yen: float
    expected_shortfall_yen: float


def validated_losses(losses: ArrayLike) -> FloatVector:
    """統計量が定義できる1次元の有限損失標本へ変換する"""
    values = np.asarray(losses, dtype=np.float64)
    if values.ndim != 1 or values.size < 2:
        raise ValueError("Losses must be a one-dimensional sample with at least two values.")
    if not np.isfinite(values).all():
        raise ValueError("Losses must contain only finite values.")
    return values


def validate_confidence_level(confidence_level: float) -> None:
    """右裾リスクとして意味のある開区間の信頼水準を要求する"""
    if not math.isfinite(confidence_level) or not 0.5 < confidence_level < 1.0:
        raise ValueError("confidence_level must lie strictly between 0.5 and 1.0.")


def empirical_tail_risk(
    losses: ArrayLike,
    confidence_level: float,
    *,
    method: Literal[
        "historical",
        "season_time_historical",
        "ewma_filtered_historical",
        "gaussian_monte_carlo",
    ] = "historical",
) -> TailRiskEstimate:
    """損失標本の順位からnearest-rank法のVaRと上側の平均損失を求める"""
    values = validated_losses(losses)
    validate_confidence_level(confidence_level)
    ordered = np.sort(values)
    # VaRはnearest-rank、ESはその分位点より上の観測平均という公開定義へ固定する
    var_index = math.ceil(confidence_level * values.size) - 1
    tail_start = math.floor(confidence_level * values.size)
    return TailRiskEstimate(
        method=method,
        confidence_level=confidence_level,
        observations=int(values.size),
        mean_loss_yen=float(np.mean(values)),
        volatility_yen=float(np.std(values, ddof=1)),
        var_yen=float(ordered[var_index]),
        expected_shortfall_yen=float(np.mean(ordered[tail_start:])),
    )


def ewma_filtered_scenarios(
    losses: ArrayLike,
    half_life_observations: float,
    initialization_observations: int,
) -> FloatVector:
    """EWMA分散で標準化した経験残差を、直近の分散へ再尺度化する"""
    values = validated_losses(losses)
    if not math.isfinite(half_life_observations) or half_life_observations <= 0:
        raise ValueError("half_life_observations must be finite and positive.")
    if not 2 <= initialization_observations < values.size:
        raise ValueError("initialization_observations must lie between 2 and sample size - 1.")

    mean = float(np.mean(values))
    centered = values - mean
    variance = float(np.var(centered[:initialization_observations], ddof=1))
    if not math.isfinite(variance) or variance <= 0:
        # 全標本が同じ値なら、条件付き分散も裾もゼロの退化分布として扱える
        if np.all(centered == 0.0):
            return np.full_like(values, mean)
        raise ValueError("EWMA initialization sample must have positive volatility.")
    decay = math.exp(math.log(0.5) / half_life_observations)
    residuals = np.empty_like(centered)
    initial_volatility = math.sqrt(variance)
    residuals[:initialization_observations] = (
        centered[:initialization_observations] / initial_volatility
    )
    for index in range(initialization_observations, centered.size):
        volatility = math.sqrt(variance)
        residuals[index] = centered[index] / volatility
        # 当該コマの損失は残差を作った後に分散へ反映し、先読みを防ぐ
        variance = decay * variance + (1.0 - decay) * centered[index] ** 2

    # 平均は固定長標本全体から推定し、EWMAには分散状態への追随だけを担わせる
    return np.asarray(mean + math.sqrt(variance) * residuals, dtype=np.float64)


def gaussian_tail_risk(losses: ArrayLike, confidence_level: float) -> TailRiskEstimate:
    """標本平均と不偏標準偏差を使う分散共分散法のVaRとESを返す"""
    values = validated_losses(losses)
    validate_confidence_level(confidence_level)
    mean = float(np.mean(values))
    volatility = float(np.std(values, ddof=1))
    standard_normal = NormalDist()
    quantile = standard_normal.inv_cdf(confidence_level)
    # 標準正規密度を使う閉形式により、乱数誤差なしで分散共分散法のESを計算する
    density = math.exp(-(quantile**2) / 2.0) / math.sqrt(2.0 * math.pi)
    return TailRiskEstimate(
        method="variance_covariance",
        confidence_level=confidence_level,
        observations=int(values.size),
        mean_loss_yen=mean,
        volatility_yen=volatility,
        var_yen=mean + quantile * volatility,
        expected_shortfall_yen=mean + volatility * density / (1.0 - confidence_level),
    )
