"""永続化方式に依存せず、同じ定義の実験指標だけを比較する"""

from __future__ import annotations

from collections.abc import Sequence

from jepx_market_analytics.experiments.contracts import MetricComparison, MetricRecord


def _metric_key(metric: MetricRecord) -> tuple[str, str, str]:
    """表示順やDB上の行番号に依存しない指標の対応キーを返す"""
    return metric.source_artifact, metric.metric_name, metric.dimensions_json


def _metrics_by_key(metrics: Sequence[MetricRecord]) -> dict[tuple[str, str, str], MetricRecord]:
    """次元が不足した重複指標を黙って上書きせず、比較不能として拒否する"""
    indexed: dict[tuple[str, str, str], MetricRecord] = {}
    for metric in metrics:
        key = _metric_key(metric)
        if key in indexed:
            raise ValueError(f"Duplicate metric comparison key: {key}")
        indexed[key] = metric
    return indexed


def compare_metrics(
    left_run_id: str,
    left_metrics: Sequence[MetricRecord],
    right_run_id: str,
    right_metrics: Sequence[MetricRecord],
) -> tuple[MetricComparison, ...]:
    """両runに存在する同一定義の指標について右から左への変化を返す"""
    left_by_key = _metrics_by_key(left_metrics)
    right_by_key = _metrics_by_key(right_metrics)
    shared_keys = sorted(left_by_key.keys() & right_by_key.keys())
    comparisons: list[MetricComparison] = []
    for source_artifact, metric_name, dimensions_json in shared_keys:
        left_value = left_by_key[(source_artifact, metric_name, dimensions_json)].metric_value
        right_value = right_by_key[(source_artifact, metric_name, dimensions_json)].metric_value
        difference = right_value - left_value
        # 基準値が0の場合は比率が定義できないため、0や無限大で代用しない
        relative_difference = difference / abs(left_value) if left_value != 0.0 else None
        comparisons.append(
            MetricComparison(
                left_run_id=left_run_id,
                right_run_id=right_run_id,
                source_artifact=source_artifact,
                metric_name=metric_name,
                dimensions_json=dimensions_json,
                left_value=left_value,
                right_value=right_value,
                difference=difference,
                relative_difference=relative_difference,
            )
        )
    return tuple(comparisons)
