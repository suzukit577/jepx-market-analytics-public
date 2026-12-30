"""Save traceable artifacts for the nine-area comparison."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    write_json,
    write_rows,
)
from jepx_market_analytics.core.calendar import calendar_provenance
from jepx_market_analytics.data.contracts import SourceRecord
from jepx_market_analytics.forecasting.config import ForecastConfig
from jepx_market_analytics.risk.backtest_config import RiskBacktestConfig
from jepx_market_analytics.studies.config import AreaComparisonConfig
from jepx_market_analytics.studies.models import (
    AreaDescription,
    AreaForecastMetric,
    AreaRiskMetric,
)


def write_area_comparison_artifact(
    config_path: Path,
    config: AreaComparisonConfig,
    forecast_config: ForecastConfig,
    risk_config: RiskBacktestConfig,
    records: Sequence[SourceRecord],
    descriptions: Sequence[AreaDescription],
    forecasts: Sequence[AreaForecastMetric],
    risks: Sequence[AreaRiskMetric],
    started_at: datetime,
) -> Path:
    """Save verified comparisons and input versions together as one completed run."""
    run = begin_artifact_run(
        config.output.run_dir,
        config.analysis_id,
        started_at=started_at,
    )
    run_id = run.run_id
    output = run.output
    provenance = run.capture_provenance(
        config_path,
        {
            "forecast-config.toml": config.forecast_config,
            "risk-backtest-config.toml": config.risk_backtest_config,
        },
    )
    write_rows(output / "area_description.csv", descriptions)
    write_rows(output / "area_forecast_metrics.csv", forecasts)
    write_rows(output / "area_risk_backtest.csv", risks)
    write_json(
        output / "area_comparison_summary.json",
        {
            "schema_version": 2,
            "analysis_id": config.analysis_id,
            "run_id": run_id,
            "areas": config.areas,
            "forecast_window": forecast_config.window.model_dump(mode="json"),
            "risk_window": risk_config.window.model_dump(mode="json"),
            "calendar": calendar_provenance(),
            "descriptions": [asdict(row) for row in descriptions],
            "forecast_metrics": [asdict(row) for row in forecasts],
            "risk_metrics": [asdict(row) for row in risks],
            "provenance": {
                "database_fingerprint": forecast_config.database_fingerprint,
                **calendar_provenance(),
                "config_sha256": provenance["config_sha256"],
                "forecast_config_sha256": config.forecast_config_sha256,
                "risk_backtest_config_sha256": config.risk_backtest_config_sha256,
                "source_snapshots": [asdict(record) for record in records],
            },
        },
    )
    write_json(
        output / "input_manifest.json",
        {
            "config_sha256": provenance["config_sha256"],
            "forecast_config_sha256": config.forecast_config_sha256,
            "risk_backtest_config_sha256": config.risk_backtest_config_sha256,
            **calendar_provenance(),
            "source_records": [asdict(record) for record in records],
        },
    )
    run.complete({"analysis_id": config.analysis_id, **calendar_provenance(), **provenance})
    return output
