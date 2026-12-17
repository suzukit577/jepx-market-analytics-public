"""過去の市場状態点群からPersistent Homologyの要約特徴を作る"""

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
    """48コマを、価格水準・変動・エリア差・約定量の日次状態へ要約する"""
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
    """無限遠で残る連結成分を除き、有限なbirth-death間隔だけを返す"""
    if diagram.size == 0:
        return np.empty(0, dtype=np.float64)
    finite = diagram[np.isfinite(diagram[:, 1])]
    return finite[:, 1] - finite[:, 0]


def _persistence_entropy(lifetimes: NDArray[np.float64]) -> float:
    """寿命の総量が正の場合だけ、正規化した位相的複雑さを計算する"""
    total = float(np.sum(lifetimes))
    if total <= 0.0 or len(lifetimes) <= 1:
        return 0.0
    probabilities = lifetimes / total
    return float(-np.sum(probabilities * np.log(probabilities)) / np.log(len(probabilities)))


def summarize_persistence(cloud: NDArray[np.float64]) -> NDArray[np.float64]:
    """1つの市場状態点群について、0次・1次Persistent Homologyを要約する"""
    if cloud.ndim != 2 or cloud.shape[0] < 2:
        raise ValueError("Persistent homology requires at least two state observations.")
    scale = np.std(cloud, axis=0)
    # 単位や価格水準で距離が支配されないよう、各履歴窓の過去値だけで標準化する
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
    """各予測日の直前だけを点群とし、時間漏洩のない位相特徴を返す"""
    if states.ndim != 2 or len(states) <= lookback_days:
        raise ValueError("Market states must be longer than topology_lookback_days.")
    features = np.full((len(states), len(TOPOLOGY_FEATURE_NAMES)), np.nan, dtype=np.float64)
    for index in range(lookback_days, len(states)):
        # index当日は目的日なので含めず、直前lookback_daysだけで点群を構成する
        features[index] = summarize_persistence(states[index - lookback_days : index])
    return features
