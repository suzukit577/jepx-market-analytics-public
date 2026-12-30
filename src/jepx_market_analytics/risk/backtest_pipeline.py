"""Generate rolling VaR backtest artifacts from pinned JEPX data."""

from __future__ import annotations

import logging
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from jepx_market_analytics.analytics.factors import build_factor_changes
from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    write_json,
    write_rows,
)
from jepx_market_analytics.data.market import load_market_data
from jepx_market_analytics.risk.backtest_config import (
    load_risk_backtest_config,
    load_risk_backtest_source,
)
from jepx_market_analytics.risk.backtest_evaluation import (
    build_backtest_outcomes,
    summarize_backtest,
)
from jepx_market_analytics.risk.diagnostics import summarize_conditions
from jepx_market_analytics.risk.exposure import LinearExposure
from jepx_market_analytics.risk.rolling import build_rolling_backtest
from jepx_market_analytics.risk.state_diagnostics import (
    load_interconnector_states,
    summarize_interconnector_conditions,
)

logger = logging.getLogger(__name__)


def run_risk_backtest(config_path: Path) -> Path:
    """Backtest five methods chronologically with identical fixed windows and realized losses."""
    started_at = datetime.now(UTC)
    config = load_risk_backtest_config(config_path)
    source = load_risk_backtest_source(config)
    table, records = load_market_data(source.data)
    selected = table.between(config.window.delivery_start, config.window.delivery_end)
    changes = build_factor_changes(selected, config.window.lag_intervals)
    exposure = LinearExposure(
        name=config.exposure.name,
        factor_ids=tuple(config.exposure.factor_ids),
        weights_mwh=tuple(config.exposure.weights_mwh),
    )
    backtest = build_rolling_backtest(
        changes=changes,
        exposure=exposure,
        evaluation_start=config.window.evaluation_start,
        evaluation_end=config.window.evaluation_end,
        estimation_window_days=config.window.estimation_window_days,
        confidence_levels=config.methods.confidence_levels,
        simulations=config.methods.monte_carlo_simulations,
        random_seed=config.methods.random_seed,
        time_block_hours=config.conditional_historical.time_block_hours,
        filtered_half_life_days=config.filtered_historical.half_life_days,
        filtered_initialization_days=config.filtered_historical.initialization_days,
    )
    outcomes = build_backtest_outcomes(backtest)
    summaries = summarize_backtest(backtest, outcomes)
    conditions = summarize_conditions(outcomes, selected, config.basis_tolerance_yen_per_kwh)
    market_state_database_fingerprint = None
    if config.market_state is not None:
        states = load_interconnector_states(
            config.market_state.database, config.market_state.interconnector_codes
        )
        conditions += summarize_interconnector_conditions(outcomes, states)
        market_state_database_fingerprint = config.market_state.database_fingerprint

    run = begin_artifact_run(
        config.output.run_dir,
        config.analysis_id,
        started_at=started_at,
    )
    run_id = run.run_id
    output = run.output
    provenance = run.capture_provenance(
        config_path,
        {"source-config.toml": config.jepx_source_config},
    )
    write_rows(output / "daily_risk_forecasts.csv", backtest.forecasts)
    write_rows(output / "interval_backtest_outcomes.csv", outcomes)
    write_rows(output / "condition_summary.csv", conditions)
    write_json(
        output / "input_manifest.json",
        {
            "config_sha256": provenance["config_sha256"],
            "source_config_sha256": provenance["source_config_sha256"],
            "source_records": [asdict(record) for record in records],
            "market_state_database_fingerprint": market_state_database_fingerprint,
        },
    )
    write_json(
        output / "risk_backtest_summary.json",
        {
            "analysis_id": config.analysis_id,
            "run_id": run_id,
            "window": config.window.model_dump(mode="json"),
            "exposure": asdict(exposure),
            "methods": [asdict(summary) for summary in summaries],
            "conditions": [asdict(summary) for summary in conditions],
        },
    )
    run.complete({"analysis_id": config.analysis_id, **provenance})
    logger.info("Saved rolling risk validation: run_id=%s", run_id)
    return output
