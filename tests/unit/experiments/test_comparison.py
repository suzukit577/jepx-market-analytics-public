"""Verify metric matching and difference conventions."""

import pytest

from jepx_market_analytics.experiments.comparison import compare_metrics
from jepx_market_analytics.experiments.contracts import MetricRecord


def _metric(run_id: str, name: str, value: float) -> MetricRecord:
    return MetricRecord(run_id, "summary.json", 0, name, "{}", value)


def test_compare_metrics_uses_only_shared_metric_definitions() -> None:
    comparisons = compare_metrics(
        "left",
        (_metric("left", "mae", 2.0), _metric("left", "left_only", 1.0)),
        "right",
        (_metric("right", "mae", 1.5), _metric("right", "right_only", 1.0)),
    )

    assert len(comparisons) == 1
    assert comparisons[0].metric_name == "mae"
    assert comparisons[0].difference == -0.5
    assert comparisons[0].relative_difference == -0.25


def test_compare_metrics_does_not_define_relative_change_from_zero() -> None:
    comparisons = compare_metrics(
        "left",
        (_metric("left", "crossing_rate", 0.0),),
        "right",
        (_metric("right", "crossing_rate", 0.1),),
    )

    assert comparisons[0].difference == 0.1
    assert comparisons[0].relative_difference is None


def test_compare_metrics_rejects_duplicate_dimension_keys() -> None:
    duplicated = (_metric("left", "mae", 1.0), _metric("left", "mae", 2.0))

    with pytest.raises(ValueError, match="Duplicate metric"):
        compare_metrics("left", duplicated, "right", (_metric("right", "mae", 1.0),))
