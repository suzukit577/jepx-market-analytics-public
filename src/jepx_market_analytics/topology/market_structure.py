"""Describe H0 of nine-area correlation distances through single linkage."""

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
    """Represent an MST edge joining two components as correlation distance increases."""

    period_start: date
    area_left: str
    area_right: str
    merge_distance: float


@dataclass(frozen=True)
class MarketStructureSummary:
    """Summarize area correlations and H0 persistence for one period."""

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
    """Return one minus correlation across areas from preprocessed observations."""
    values = np.asarray(prices, dtype=np.float64)
    if values.ndim != 2 or values.shape[1] < 2 or not np.isfinite(values).all():
        raise ValueError("Area structure requires a finite observation-by-area matrix.")
    transformed = np.column_stack(
        [normalize_curve(values[:, index], preprocessing) for index in range(values.shape[1])]
    )
    if np.any(np.isclose(np.std(transformed, axis=0), 0.0)):
        raise ValueError("Correlation is undefined for a constant area series.")
    correlation = np.asarray(np.corrcoef(transformed, rowvar=False), dtype=np.float64)
    # Clamp correlations to their valid interval before conversion to prevent negative distances
    # from rounding.
    distance = 1.0 - np.clip(correlation, -1.0, 1.0)
    np.fill_diagonal(distance, 0.0)
    return distance


def _minimum_spanning_edges(
    distance: NDArray[np.float64],
    area_ids: tuple[str, ...],
    period_start: date,
) -> list[AreaMerge]:
    """Recover H0 merge distances and area names with Kruskal's algorithm."""
    count = len(area_ids)
    parent = list(range(count))

    def root(index: int) -> int:
        """Find a component root with path compression during MST construction."""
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
        # Kruskal edges recover Rips H0 merge times while retaining area names.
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
    """Return correlation distances, final H0 merge and isolated areas for one period."""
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
    # Ripser omits zero-lifetime components that merge at distance zero.
    if len(finite_deaths):
        if not np.isclose(float(np.max(finite_deaths)), edges[-1].merge_distance):
            raise AssertionError("Rips H0 and the labeled single-linkage tree disagree.")
    elif not np.isclose(edges[-1].merge_distance, 0.0):
        raise AssertionError("Ripser omitted a positive H0 merge distance.")
    upper = distance[np.triu_indices(len(area_ids), k=1)]
    nearest_distance = distance.copy()
    # Measure isolation by distance to the nearest other area, excluding self-distance.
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
    """Compute monthly H0 from daily prices across 48 slots and all areas."""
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
        # Keep partial months but distinguish them from full months in comparisons.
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
