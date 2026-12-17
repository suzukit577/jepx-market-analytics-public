"""公開した東京予測の機械可読結果が固定したモデル集合を保持することを検査する"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SUMMARY = ROOT / "docs" / "results" / "price-forecast-v1.json"
METRICS = ROOT / "docs" / "results" / "price-forecast-metrics-v1.csv"
AREA_COMPARISON = ROOT / "docs" / "results" / "area-comparison-v1.json"


def test_market_forecast_public_result_covers_all_models() -> None:
    """要約JSONとCSVが同じ8モデルを持ち、全国比較と入力版が一致する"""
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    area_comparison = json.loads(AREA_COMPARISON.read_text(encoding="utf-8"))
    with METRICS.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))

    names = {row["model_name"] for row in summary["metrics"]}
    assert names == {
        "naive_previous_day",
        "naive_previous_week",
        "naive_seasonal_median",
        "ridge",
        "ridge_ph",
        "lightgbm",
        "lightgbm_ph",
        "mlp",
    }
    assert names == {row["model_name"] for row in rows}
    assert summary["database_fingerprint"] == area_comparison["provenance"]["database_fingerprint"]
