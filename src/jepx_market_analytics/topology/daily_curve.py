"""日次48コマ価格を1次元関数として扱い、谷と山の0次PHを計算する"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from gudhi import CubicalComplex  # type: ignore[import-untyped]
from numpy.typing import NDArray

type NormalizationMode = Literal["raw", "log", "mean_ratio", "zscore", "rank"]

DAILY_TOPOLOGY_FEATURE_NAMES = (
    "valley_count",
    "valley_total_persistence",
    "valley_max_persistence",
    "valley_persistence_entropy",
    "peak_count",
    "peak_total_persistence",
    "peak_max_persistence",
    "peak_persistence_entropy",
)


@dataclass(frozen=True)
class DailyCurveTopology:
    """1日の正規化済み価格曲線と、谷・山に対応する図を保持する"""

    normalized_curve: NDArray[np.float64]
    valley_diagram: NDArray[np.float64]
    peak_diagram: NDArray[np.float64]


def _average_ranks(values: NDArray[np.float64]) -> NDArray[np.float64]:
    """同値へ平均順位を与え、価格水準を捨てた0から1の順位へ変換する"""
    order = np.argsort(values, kind="stable")
    ranks = np.empty(len(values), dtype=np.float64)
    start = 0
    while start < len(values):
        end = start + 1
        while end < len(values) and values[order[end]] == values[order[start]]:
            end += 1
        # 同値に異なる順位を与えると、元データにない微小な凹凸をPHへ持ち込んでしまう
        ranks[order[start:end]] = (start + end - 1) / 2.0
        start = end
    denominator = max(len(values) - 1, 1)
    return ranks / denominator


def normalize_curve(
    curve: NDArray[np.float64],
    mode: NormalizationMode,
) -> NDArray[np.float64]:
    """生価格、水準比、標準化値など、意味の異なる前処理を明示して返す"""
    values = np.asarray(curve, dtype=np.float64)
    if values.ndim != 1 or len(values) < 2:
        raise ValueError("A daily curve must be a one-dimensional array with at least two slots.")
    if not np.isfinite(values).all():
        raise ValueError("A daily curve contains a non-finite value.")
    if mode == "raw":
        return values.copy()
    if mode == "log":
        if np.any(values <= 0.0):
            raise ValueError("Log normalization requires strictly positive prices.")
        return np.log(values)
    if mode == "mean_ratio":
        mean = float(np.mean(values))
        if np.isclose(mean, 0.0):
            raise ValueError("Mean-ratio normalization requires a non-zero daily mean.")
        return values / mean
    if mode == "zscore":
        scale = float(np.std(values))
        if np.isclose(scale, 0.0):
            # 定数曲線は形状情報を持たないため、任意の小さな分母で増幅せずゼロへ写す
            return np.zeros_like(values)
        return (values - np.mean(values)) / scale
    if mode == "rank":
        return _average_ranks(values)
    raise ValueError(f"Unsupported curve normalization: {mode}.")


def sublevel_h0_diagram(values: NDArray[np.float64]) -> NDArray[np.float64]:
    """GUDHIの1次元cubical complexから有限化した0次diagramを返す"""
    function = np.asarray(values, dtype=np.float64)
    if function.ndim != 1 or len(function) < 2:
        raise ValueError("Sublevel persistence requires a one-dimensional function.")
    if not np.isfinite(function).all():
        raise ValueError("Sublevel persistence received a non-finite value.")

    complex_ = CubicalComplex(vertices=function)
    # 1次元曲線の谷の結合だけが対象なので、0次以外の複体情報は成果物へ残さない
    complex_.persistence(homology_coeff_field=2, min_persistence=0.0)
    diagram = np.asarray(complex_.persistence_intervals_in_dimension(0), dtype=np.float64)
    cap = float(np.max(function))
    # 本来は無限に残る成分を日内最大値で打ち切り、日ごとの距離を有限にする
    diagram[:, 1] = np.where(np.isfinite(diagram[:, 1]), diagram[:, 1], cap)
    diagram = diagram[diagram[:, 1] > diagram[:, 0]]
    if not len(diagram):
        return diagram.reshape(-1, 2)
    order = np.lexsort((diagram[:, 1], diagram[:, 0]))
    return diagram[order]


def daily_curve_topology(
    curve: NDArray[np.float64],
    normalization: NormalizationMode = "zscore",
) -> DailyCurveTopology:
    """日次曲線を前処理し、価格の谷と符号反転で得る山を別々に計算する。

    山を別diagramにすることで、上昇方向と下落方向の形状差を1つの符号へ相殺しない
    """
    normalized = normalize_curve(curve, normalization)
    return DailyCurveTopology(
        normalized_curve=normalized,
        valley_diagram=sublevel_h0_diagram(normalized),
        peak_diagram=sublevel_h0_diagram(-normalized),
    )


def _diagram_summary(diagram: NDArray[np.float64]) -> tuple[float, float, float, float]:
    """1つのdiagramを点数、寿命合計、最大寿命、正規化entropyへ要約する"""
    if diagram.size == 0:
        return 0.0, 0.0, 0.0, 0.0
    lifetimes = diagram[:, 1] - diagram[:, 0]
    total = float(np.sum(lifetimes))
    entropy = 0.0
    if total > 0.0 and len(lifetimes) > 1:
        probabilities = lifetimes / total
        entropy = float(-np.sum(probabilities * np.log(probabilities)) / np.log(len(lifetimes)))
    return float(len(lifetimes)), total, float(np.max(lifetimes)), entropy


def summarize_daily_curve(topology: DailyCurveTopology) -> NDArray[np.float64]:
    """谷と山を混同せず、予測へ渡せる8つの要約統計を返す"""
    return np.asarray(
        (*_diagram_summary(topology.valley_diagram), *_diagram_summary(topology.peak_diagram)),
        dtype=np.float64,
    )
