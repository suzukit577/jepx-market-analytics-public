"""エリア相関距離のRips H0と欠損扱いを検査する"""

from datetime import date

import numpy as np

from jepx_market_analytics.topology.market_structure import summarize_market_structure


def test_correlated_pair_merges_before_independent_area() -> None:
    """よく連動する二エリアが先に結合し、独立系列が最も孤立する"""
    base = np.linspace(-1.0, 1.0, 200)
    rng = np.random.default_rng(577)
    prices = np.column_stack(
        (base, base + rng.normal(0.0, 0.01, len(base)), rng.normal(size=len(base)))
    )

    summary, edges = summarize_market_structure(
        date(2026, 1, 1), prices, ("east", "central", "west")
    )

    assert summary.valid
    assert len(edges) == 2
    assert {edges[0].area_left, edges[0].area_right} == {"east", "central"}
    assert summary.most_isolated_area == "west"
    assert edges[0].merge_distance < edges[1].merge_distance


def test_constant_area_marks_period_invalid() -> None:
    """相関が定義できない定数列を補完せず、期間全体を無効として残す"""
    prices = np.column_stack((np.arange(20, dtype=np.float64), np.ones(20)))

    summary, edges = summarize_market_structure(date(2026, 1, 1), prices, ("moving", "constant"))

    assert not summary.valid
    assert summary.constant_areas == "constant"
    assert edges == []
