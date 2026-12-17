"""9エリア相関距離の0次PHをsingle linkageの結合過程として記述する"""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from typing import Literal

import numpy as np
from numpy.typing import NDArray
from ripser import ripser  # type: ignore[import-untyped]

from jepx_market_analytics.topology.daily_curve import normalize_curve

type MarketPreprocessing = Literal["raw", "log", "rank"]


@dataclass(frozen=True)
class AreaMerge:
    """相関距離の増加に伴って2つの連結成分を結ぶMST辺を表す"""

    period_start: date
    area_left: str
    area_right: str
    merge_distance: float


@dataclass(frozen=True)
class MarketStructureSummary:
    """1期間のエリア相関と0次persistenceの主要な値を表す"""

    period_start: date
    observation_count: int
    complete_period: bool
    valid: bool
    constant_areas: str
    mean_pairwise_correlation: float | None
    last_merge_distance: float | None
    most_isolated_area: str | None
    most_isolated_nearest_distance: float | None


def correlation_distance(
    prices: NDArray[np.float64],
    preprocessing: MarketPreprocessing = "raw",
) -> NDArray[np.float64]:
    """前処理した観測×エリア価格から、距離行列1-correlationを返す"""
    values = np.asarray(prices, dtype=np.float64)
    if values.ndim != 2 or values.shape[1] < 2 or not np.isfinite(values).all():
        raise ValueError("Area structure requires a finite observation-by-area matrix.")
    transformed = np.column_stack(
        [normalize_curve(values[:, index], preprocessing) for index in range(values.shape[1])]
    )
    if np.any(np.isclose(np.std(transformed, axis=0), 0.0)):
        raise ValueError("Correlation is undefined for a constant area series.")
    correlation = np.asarray(np.corrcoef(transformed, rowvar=False), dtype=np.float64)
    # 浮動小数誤差で相関が範囲外へ出ると負距離になるため、距離化の直前に閉区間へ収める
    distance = 1.0 - np.clip(correlation, -1.0, 1.0)
    np.fill_diagonal(distance, 0.0)
    return distance


def _minimum_spanning_edges(
    distance: NDArray[np.float64],
    area_ids: tuple[str, ...],
    period_start: date,
) -> list[AreaMerge]:
    """Kruskal法で0次成分が結合する距離とエリア名を復元する"""
    count = len(area_ids)
    parent = list(range(count))

    def root(index: int) -> int:
        """MST構築中の連結成分を経路圧縮して返す"""
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    candidates = sorted(
        (float(distance[left, right]), left, right)
        for left in range(count)
        for right in range(left + 1, count)
    )
    edges: list[AreaMerge] = []
    for weight, left, right in candidates:
        left_root = root(left)
        right_root = root(right)
        if left_root == right_root:
            continue
        # Kruskalの辺はRips H0の結合時刻と一致し、同時にエリア名を保持できる
        parent[right_root] = left_root
        edges.append(AreaMerge(period_start, area_ids[left], area_ids[right], weight))
        if len(edges) == count - 1:
            break
    return edges


def summarize_market_structure(
    period_start: date,
    prices: NDArray[np.float64],
    area_ids: tuple[str, ...],
    *,
    complete_period: bool = True,
    preprocessing: MarketPreprocessing = "raw",
) -> tuple[MarketStructureSummary, list[AreaMerge]]:
    """1期間の相関距離、H0の最終結合、孤立しやすいエリアを返す"""
    values = np.asarray(prices, dtype=np.float64)
    if values.ndim != 2 or values.shape[1] != len(area_ids):
        raise ValueError("Area names and price columns must have the same length.")
    scales = np.std(values, axis=0)
    constant = tuple(area for area, scale in zip(area_ids, scales, strict=True) if scale <= 0.0)
    if constant:
        return (
            MarketStructureSummary(
                period_start,
                len(values),
                complete_period,
                False,
                ",".join(constant),
                None,
                None,
                None,
                None,
            ),
            [],
        )
    distance = correlation_distance(values, preprocessing)
    edges = _minimum_spanning_edges(distance, area_ids, period_start)
    connected_component_diagram = np.asarray(
        ripser(distance, distance_matrix=True, maxdim=0)["dgms"][0],
        dtype=np.float64,
    )
    finite_deaths = connected_component_diagram[np.isfinite(connected_component_diagram[:, 1]), 1]
    # Ripserは距離0で即時に結合する寿命0の成分をdiagramから省略する
    if len(finite_deaths):
        if not np.isclose(float(np.max(finite_deaths)), edges[-1].merge_distance):
            raise AssertionError("Rips H0 and the labeled single-linkage tree disagree.")
    elif not np.isclose(edges[-1].merge_distance, 0.0):
        raise AssertionError("Ripser omitted a positive H0 merge distance.")
    upper = distance[np.triu_indices(len(area_ids), k=1)]
    nearest_distance = distance.copy()
    # 自分自身の距離0を除き、最も近い他エリアまでの距離で孤立度を定義する
    np.fill_diagonal(nearest_distance, np.inf)
    nearest = np.min(nearest_distance, axis=1)
    isolated_index = int(np.argmax(nearest))
    return (
        MarketStructureSummary(
            period_start=period_start,
            observation_count=len(values),
            complete_period=complete_period,
            valid=True,
            constant_areas="",
            mean_pairwise_correlation=float(np.mean(1.0 - upper)),
            last_merge_distance=float(edges[-1].merge_distance),
            most_isolated_area=area_ids[isolated_index],
            most_isolated_nearest_distance=float(nearest[isolated_index]),
        ),
        edges,
    )


def monthly_market_structures(
    dates: tuple[date, ...],
    area_prices: NDArray[np.float64],
    area_ids: tuple[str, ...],
    preprocessing: MarketPreprocessing = "raw",
) -> tuple[list[MarketStructureSummary], list[AreaMerge]]:
    """日付×48コマ×エリア価格を月ごとの0次PHへ集約する"""
    if area_prices.shape != (len(dates), 48, len(area_ids)):
        raise ValueError("Monthly area prices have an invalid shape.")
    months = sorted({date(current.year, current.month, 1) for current in dates})
    summaries: list[MarketStructureSummary] = []
    edges: list[AreaMerge] = []
    for month in months:
        selected = np.asarray(
            [current.year == month.year and current.month == month.month for current in dates],
            dtype=np.bool_,
        )
        selected_dates = tuple(
            current
            for current in dates
            if current.year == month.year and current.month == month.month
        )
        expected_days = monthrange(month.year, month.month)[1]
        # 月途中のデータも保存するが、完全月と同じ条件の比較対象にはしない
        complete_period = len(selected_dates) == expected_days
        summary, monthly_edges = summarize_market_structure(
            month,
            area_prices[selected].reshape(-1, len(area_ids)),
            area_ids,
            complete_period=complete_period,
            preprocessing=preprocessing,
        )
        summaries.append(summary)
        edges.extend(monthly_edges)
    return summaries, edges
