"""Verify three risk estimates on pinned synthetic JEPX data."""

import json
from pathlib import Path

from jepx_market_analytics.risk.pipeline import run_risk_analysis


def test_risk_pipeline_writes_traceable_comparison(risk_config_path: Path) -> None:
    output = run_risk_analysis(risk_config_path)
    summary = json.loads((output / "risk_summary.json").read_text(encoding="utf-8"))
    manifest = json.loads((output / "input_manifest.json").read_text(encoding="utf-8"))
    assert summary["analysis_id"] == "risk-baseline-v1"
    assert summary["factor_observations"] == 365 * 48
    assert summary["exposure"]["factor_ids"] == ["system_price", "tokyo_basis"]
    assert {row["method"] for row in summary["estimates"]} == {
        "historical",
        "variance_covariance",
        "gaussian_monte_carlo",
    }
    assert {row["confidence_level"] for row in summary["estimates"]} == {0.95, 0.99}
    assert manifest["source_records"][0]["rows"] == 366 * 48
    assert (output / "config.toml").is_file()
    assert (output / "source-config.toml").is_file()
    assert (output / "environment.json").is_file()
