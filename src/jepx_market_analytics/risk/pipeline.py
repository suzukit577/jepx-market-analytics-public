"""Generate risk results for three methods from pinned JEPX inputs."""

from __future__ import annotations

import logging
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from jepx_market_analytics.analytics.factors import build_factor_changes
from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    write_json,
)
from jepx_market_analytics.data.market import load_market_data
from jepx_market_analytics.risk.config import load_risk_config, load_risk_source
from jepx_market_analytics.risk.exposure import LinearExposure, linear_losses
from jepx_market_analytics.risk.measures import (
    TailRiskEstimate,
    empirical_tail_risk,
    gaussian_tail_risk,
)
from jepx_market_analytics.risk.simulation import gaussian_monte_carlo_losses

logger = logging.getLogger(__name__)


def run_risk_analysis(config_path: Path) -> Path:
    """
    Compare historical, variance-covariance and Gaussian Monte Carlo estimates under common
    conditions.
    """
    started_at = datetime.now(UTC)
    config = load_risk_config(config_path)
    source = load_risk_source(config)
    table, records = load_market_data(source.data)
    selected = table.between(config.window.delivery_start, config.window.delivery_end)
    changes = build_factor_changes(selected, config.window.lag_intervals)
    exposure = LinearExposure(
        name=config.exposure.name,
        factor_ids=tuple(config.exposure.factor_ids),
        weights_mwh=tuple(config.exposure.weights_mwh),
    )
    historical_losses = linear_losses(changes, exposure)
    simulated_losses = gaussian_monte_carlo_losses(
        changes,
        exposure,
        config.methods.monte_carlo_simulations,
        config.methods.random_seed,
    )
    estimates: list[TailRiskEstimate] = []
    for level in config.methods.confidence_levels:
        estimates.extend(
            (
                empirical_tail_risk(historical_losses, level),
                gaussian_tail_risk(historical_losses, level),
                empirical_tail_risk(
                    simulated_losses,
                    level,
                    method="gaussian_monte_carlo",
                ),
            )
        )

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
    write_json(
        output / "input_manifest.json",
        {
            "config_sha256": provenance["config_sha256"],
            "source_config_sha256": provenance["source_config_sha256"],
            "source_records": [asdict(record) for record in records],
        },
    )
    write_json(
        output / "risk_summary.json",
        {
            "analysis_id": config.analysis_id,
            "run_id": run_id,
            "window": config.window.model_dump(mode="json"),
            "factor_observations": len(changes.observed_at),
            "exposure": asdict(exposure),
            "estimates": [asdict(estimate) for estimate in estimates],
        },
    )
    run.complete({"analysis_id": config.analysis_id, **provenance})
    logger.info("Saved risk estimates: run_id=%s, path=%s", run_id, output)
    return output
