"""Verify chronological backtest artifacts from synthetic JEPX inputs."""

import json
from pathlib import Path

from jepx_market_analytics.risk.backtest_pipeline import run_risk_backtest


def test_risk_backtest_pipeline_writes_forecasts_and_diagnostics(
    risk_backtest_config_path: Path,
) -> None:
    """Align five methods and two levels to the same 48 slots for one day."""
    output = run_risk_backtest(risk_backtest_config_path)
    summary = json.loads((output / "risk_backtest_summary.json").read_text(encoding="utf-8"))
    assert summary["analysis_id"] == "risk-backtest-v1"
    assert len(summary["methods"]) == 10
    assert {row["observations"] for row in summary["methods"]} == {48}
    assert {row["forecast_days"] for row in summary["methods"]} == {1}
    assert {row["exceedance_episode_count"] for row in summary["methods"]} == {0}
    assert {row["max_exceedance_episode_length_intervals"] for row in summary["methods"]} == {None}
    assert {row["dimension"] for row in summary["conditions"]} == {
        "season",
        "time_block",
        "area_price_separation",
    }
    assert (output / "daily_risk_forecasts.csv").is_file()
    assert (output / "interval_backtest_outcomes.csv").is_file()
    assert (output / "condition_summary.csv").is_file()
    assert (output / "run.json").is_file()
