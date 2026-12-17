"""市場因子の価格変化を線形ポジションの損失へ換算する"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from jepx_market_analytics.analytics.factors import FactorChanges

FloatVector = NDArray[np.float64]


@dataclass(frozen=True)
class LinearExposure:
    """市場因子の価格変化へ割り当てるMWh単位の数量を表す"""

    name: str
    factor_ids: tuple[str, ...]
    weights_mwh: tuple[float, ...]

    def __post_init__(self) -> None:
        """曖昧な空ポジションと、計算不能なエクスポージャー係数を拒否する"""
        if not self.name.strip() or not self.factor_ids:
            raise ValueError("Exposure name and factor_ids must not be empty.")
        if len(self.factor_ids) != len(self.weights_mwh):
            raise ValueError("Exposure factor_ids and weights_mwh must have equal length.")
        if len(set(self.factor_ids)) != len(self.factor_ids):
            raise ValueError("Exposure factor_ids must be unique.")
        if not all(math.isfinite(weight) for weight in self.weights_mwh):
            raise ValueError("Exposure weights must be finite.")
        if not any(weight != 0.0 for weight in self.weights_mwh):
            raise ValueError("Exposure must contain a non-zero weight.")


def area_purchase_exposure(area: str, quantity_mwh: float = 1.0) -> LinearExposure:
    """エリア価格上昇を損失とする比較用の単位購入ポジションを作る"""
    if not math.isfinite(quantity_mwh) or quantity_mwh <= 0.0:
        raise ValueError("quantity_mwh must be finite and positive.")
    return LinearExposure(
        name=f"{area}_purchase_{quantity_mwh:g}_mwh",
        factor_ids=("system_price", f"{area}_basis"),
        weights_mwh=(quantity_mwh, quantity_mwh),
    )


def factor_weights(changes: FactorChanges, exposure: LinearExposure) -> FloatVector:
    """分析行列の列順へ数量係数を合わせ、存在しない因子を拒否する"""
    index = {factor_id: position for position, factor_id in enumerate(changes.factor_ids)}
    unknown = set(exposure.factor_ids) - set(index)
    if unknown:
        raise ValueError(f"Exposure refers to unknown factors: {sorted(unknown)}")
    weights = np.zeros(len(changes.factor_ids), dtype=np.float64)
    for factor_id, weight in zip(exposure.factor_ids, exposure.weights_mwh, strict=True):
        weights[index[factor_id]] = weight
    return weights


def linear_losses(changes: FactorChanges, exposure: LinearExposure) -> FloatVector:
    """円/kWhの因子変化とMWh数量から円建て損失変化を計算する"""
    # 1 MWh = 1,000 kWhなので、単位変換を評価式に閉じ込めて二重換算を防ぐ
    return changes.values_yen_per_kwh @ factor_weights(changes, exposure) * 1_000.0


def cumulative_purchase_cost_yen(price_path: ArrayLike, mwh_per_interval: float) -> float:
    """48コマの価格経路と一様な購入量から翌日の累積購入コストを求める"""
    prices = np.asarray(price_path, dtype=np.float64)
    if prices.shape != (48,) or not np.isfinite(prices).all():
        raise ValueError("Price path must contain 48 finite intervals.")
    if not math.isfinite(mwh_per_interval) or mwh_per_interval <= 0.0:
        raise ValueError("mwh_per_interval must be finite and positive.")
    # 購入量を全コマで固定し、過程間の差が価格分布だけに由来するようにする
    return float(np.sum(prices) * mwh_per_interval * 1_000.0)


def cumulative_purchase_losses_yen(
    price_paths: ArrayLike,
    reference_price_path: ArrayLike,
    mwh_per_interval: float,
) -> FloatVector:
    """複数の48コマ価格経路を直前日基準の累積購入コスト損失へ換算する"""
    paths = np.asarray(price_paths, dtype=np.float64)
    if paths.ndim != 2 or paths.shape[1] != 48 or not np.isfinite(paths).all():
        raise ValueError("Price paths must be a finite matrix with 48 intervals per path.")
    reference_cost = cumulative_purchase_cost_yen(reference_price_path, mwh_per_interval)
    # 基準コストとシナリオコストで同じ数量・単位換算を使い、符号規約を固定する
    simulated_costs = np.sum(paths, axis=1) * mwh_per_interval * 1_000.0
    return np.asarray(simulated_costs - reference_cost, dtype=np.float64)
