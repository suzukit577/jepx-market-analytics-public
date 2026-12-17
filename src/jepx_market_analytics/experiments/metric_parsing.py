"""JSON要約とmetrics CSVから比較可能な有限数値を取り出す"""

from __future__ import annotations

import csv
import io
import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path

from jepx_market_analytics.experiments.contracts import MetricRecord
from jepx_market_analytics.experiments.documents import (
    Document,
    is_absolute_local_path,
    is_sensitive_parameter_name,
    read_bounded_text,
)

MAX_METRIC_ROWS = 100_000
METRIC_DIMENSIONS = frozenset(
    {
        "area",
        "confidence_level",
        "dimension",
        "fold",
        "full_model_area",
        "group",
        "horizon",
        "method",
        "model",
        "model_name",
        "origin",
        "quantile",
        "uses_topology",
    }
)


def _walk_numeric_metrics(value: object, prefix: str = "") -> list[tuple[str, float]]:
    """要約objectから有限な数値だけをパス付きで取り出す"""
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, (int, float)):
        metric_value = float(value)
        if not math.isfinite(metric_value):
            raise ValueError("Metric numbers must be finite")
        return [(prefix, metric_value)] if prefix else []
    if isinstance(value, Mapping):
        metrics: list[tuple[str, float]] = []
        for key, child in sorted(value.items()):
            child_prefix = f"{prefix}.{key}" if prefix else str(key)
            metrics.extend(_walk_numeric_metrics(child, child_prefix))
        return metrics
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        metrics = []
        for index, child in enumerate(value):
            metrics.extend(_walk_numeric_metrics(child, f"{prefix}[{index}]"))
        return metrics
    return []


def summary_metric_records(
    run_id: str,
    source_artifact: str,
    document: Document,
) -> tuple[MetricRecord, ...]:
    """JSON要約の数値葉を、名前が衝突しない1指標1行へ変換する"""
    return tuple(
        MetricRecord(run_id, source_artifact, 0, name, "{}", value)
        for name, value in _walk_numeric_metrics(document)
    )


def _finite_number(value: str) -> float | None:
    """空欄と非数値を次元として残し、有限な数値だけを指標候補にする"""
    if not value.strip():
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def csv_metric_records(
    run_id: str,
    source_artifact: str,
    path: Path,
) -> tuple[MetricRecord, ...]:
    """metrics CSVの識別次元を保ったまま、数値列を比較可能な行へ変換する"""
    reader = csv.DictReader(io.StringIO(read_bounded_text(path), newline=""))
    if (
        reader.fieldnames is None
        or any(not field for field in reader.fieldnames)
        or len(set(reader.fieldnames)) != len(reader.fieldnames)
    ):
        raise ValueError("Metrics CSV must have unique column names")
    rows = list(reader)
    if len(rows) > MAX_METRIC_ROWS:
        raise ValueError(f"Metrics CSV exceeds {MAX_METRIC_ROWS} rows")
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError("Metrics CSV rows must match the header")
    fields = tuple(field for field in reader.fieldnames if not is_sensitive_parameter_name(field))
    numeric_fields = {
        field
        for field in fields
        if field not in METRIC_DIMENSIONS
        and any(row[field].strip() for row in rows)
        and all(not row[field].strip() or _finite_number(row[field]) is not None for row in rows)
    }
    dimension_fields = tuple(field for field in fields if field not in numeric_fields)
    records: list[MetricRecord] = []
    for row_index, row in enumerate(rows):
        dimensions: dict[str, object] = {
            field: row[field]
            for field in dimension_fields
            if row[field].strip() and not is_absolute_local_path(row[field])
        }
        if not dimensions:
            # 次元列のない表でも行順を指標の意味へ含め、別行を誤って同一視しない
            dimensions["row_index"] = row_index
        dimensions_json = json.dumps(
            dimensions,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        for field in sorted(numeric_fields):
            metric_value = _finite_number(row[field])
            if metric_value is not None:
                records.append(
                    MetricRecord(
                        run_id,
                        source_artifact,
                        row_index,
                        field,
                        dimensions_json,
                        metric_value,
                    )
                )
    return tuple(records)
