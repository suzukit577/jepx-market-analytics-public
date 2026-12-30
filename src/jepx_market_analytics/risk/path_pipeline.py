"""Compare 48-slot scenarios and tail risk of cumulative next-day purchase costs."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from jepx_market_analytics.analytics.market_frame import load_daily_market_data
from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    write_json,
    write_rows,
)
from jepx_market_analytics.risk.exposure import (
    cumulative_purchase_cost_yen,
    cumulative_purchase_losses_yen,
)
from jepx_market_analytics.risk.measures import empirical_tail_risk
from jepx_market_analytics.risk.path_backtest_artifacts import (
    flatten_path_backtest,
    path_backtest_summary,
)
from jepx_market_analytics.risk.path_backtest_evaluation import (
    summarize_path_backtest,
    summarize_path_periods,
)
from jepx_market_analytics.risk.path_backtest_models import PathBacktestSettings
from jepx_market_analytics.risk.path_backtesting import (
    backtest_price_paths,
)
from jepx_market_analytics.risk.path_behavior import (
    SAMPLE_PATH_COUNT,
    SAMPLE_SELECTION_METHOD,
    PathBehaviorRow,
    PathBehaviorSamplePath,
    PathBehaviorSummary,
    PathSampleSelection,
    equally_spaced_path_indices,
    summarize_price_path_behavior,
)
from jepx_market_analytics.risk.path_config import load_path_risk_config
from jepx_market_analytics.risk.path_processes import (
    ProcessName,
    calibrate_process,
    simulate_price_paths,
)


@dataclass(frozen=True)
class PathRiskRow:
    """Represent cumulative next-day cost loss for one process and confidence level."""

    model: str
    confidence_level: float
    simulations: int
    mean_loss_yen: float
    volatility_yen: float
    var_yen: float
    expected_shortfall_yen: float


def run_path_risk(config_path: Path) -> Path:
    """
    Compare five processes under common history and purchase assumptions and save calibration and
    tail risk.
    """
    started_at = datetime.now(UTC)
    config = load_path_risk_config(config_path)
    market = load_daily_market_data(
        config.database,
        config.target_area,
        config.window.delivery_start,
        config.window.calibration_end,
    )
    # Use the preceding day's observed price at the same slot as the day-ahead baseline.
    reference_cost_yen = cumulative_purchase_cost_yen(
        market.target_price[-1], config.exposure.mwh_per_interval
    )
    calibrations: list[dict[str, object]] = []
    rows: list[PathRiskRow] = []
    behavior_rows: list[PathBehaviorRow] = []
    behavior_sample_paths: list[PathBehaviorSamplePath] = []
    model_seeds: dict[ProcessName, int] = {}
    for offset, process in enumerate(config.methods.processes):
        calibration = calibrate_process(
            market.target_price,
            process,
            ewma_half_life_days=config.methods.ewma_half_life_days,
            ewma_initialization_days=config.methods.ewma_initialization_days,
            factor_count=config.methods.factor_count,
        )
        model_seed = config.methods.random_seed + offset
        model_seeds[process] = model_seed
        paths = simulate_price_paths(
            market.target_price,
            calibration,
            config.methods.simulations,
            model_seed,
            price_floor=config.methods.price_floor_yen_per_kwh,
            price_cap=config.methods.price_cap_yen_per_kwh,
        )
        # Summarize paths in place and retain only the 500 paths selected independently of results.
        model_behavior = summarize_price_path_behavior(
            paths,
            process,
            price_floor_yen_per_kwh=config.methods.price_floor_yen_per_kwh,
            price_cap_yen_per_kwh=config.methods.price_cap_yen_per_kwh,
        )
        behavior_rows.extend(model_behavior.rows)
        behavior_sample_paths.extend(model_behavior.sample_paths)
        losses = cumulative_purchase_losses_yen(
            paths,
            market.target_price[-1],
            config.exposure.mwh_per_interval,
        )
        calibrations.append(calibration.to_dict())
        for confidence_level in config.methods.confidence_levels:
            estimate = empirical_tail_risk(losses, confidence_level)
            rows.append(
                PathRiskRow(
                    model=process,
                    confidence_level=confidence_level,
                    simulations=config.methods.simulations,
                    mean_loss_yen=estimate.mean_loss_yen,
                    volatility_yen=estimate.volatility_yen,
                    var_yen=estimate.var_yen,
                    expected_shortfall_yen=estimate.expected_shortfall_yen,
                )
            )

    # Separate full-period estimates from rolling calibration and validation using only preceding
    # windows.
    rolling_backtest = backtest_price_paths(
        market.dates,
        market.target_price,
        PathBacktestSettings(
            calibration_window_days=config.backtest.calibration_window_days,
            confidence_levels=tuple(config.methods.confidence_levels),
            simulations=config.backtest.simulations,
            random_seed=config.methods.random_seed,
            ewma_half_life_days=config.methods.ewma_half_life_days,
            ewma_initialization_days=config.methods.ewma_initialization_days,
            factor_count=config.methods.factor_count,
            price_floor_yen_per_kwh=config.methods.price_floor_yen_per_kwh,
            price_cap_yen_per_kwh=config.methods.price_cap_yen_per_kwh,
            mwh_per_interval=config.exposure.mwh_per_interval,
        ),
        evaluation_start=config.backtest.evaluation_start,
        evaluation_end=config.backtest.evaluation_end,
    )
    rolling_summaries = summarize_path_backtest(rolling_backtest)
    period_diagnostics = summarize_path_periods(rolling_backtest)
    realized_prices = {
        delivery_date: tuple(float(value) for value in prices)
        for delivery_date, prices in zip(market.dates, market.target_price, strict=True)
    }
    backtest_rows, interval_rows = flatten_path_backtest(rolling_backtest, realized_prices)

    run = begin_artifact_run(
        config.output.run_dir,
        config.analysis_id,
        started_at=started_at,
    )
    output = run.output
    provenance = run.capture_provenance(config_path)
    write_rows(output / "path_risk.csv", rows)
    write_rows(output / "path_backtest.csv", backtest_rows)
    write_rows(output / "path_interval_backtest.csv", interval_rows)
    write_rows(output / "path_period_diagnostics.csv", period_diagnostics)
    write_json(
        output / "path_risk_summary.json",
        {
            "analysis_id": config.analysis_id,
            "database_fingerprint": config.database_fingerprint,
            "calibration_period": [market.dates[0], market.dates[-1]],
            "reference": {
                "description": "直前日同コマ価格による翌日48コマの一様購入コスト",
                "mwh_per_interval": config.exposure.mwh_per_interval,
                "cost_yen": reference_cost_yen,
            },
            "daily_state_parameterization": {
                "change_scale": "additive_yen_per_kwh",
                "ewma_half_life_days": config.methods.ewma_half_life_days,
                "ewma_initialization_days": config.methods.ewma_initialization_days,
                "factor_count": config.methods.factor_count,
            },
            "calibrations": calibrations,
            "estimates": [asdict(row) for row in rows],
            "path_behavior": PathBehaviorSummary(
                conditioning_date=market.dates[-1],
                delivery_date=market.dates[-1] + timedelta(days=1),
                initial_price_yen_per_kwh=float(market.target_price[-1, -1]),
                simulations=config.methods.simulations,
                price_floor_yen_per_kwh=config.methods.price_floor_yen_per_kwh,
                price_cap_yen_per_kwh=config.methods.price_cap_yen_per_kwh,
                model_seeds=model_seeds,
                sample_selection=PathSampleSelection(
                    method=SAMPLE_SELECTION_METHOD,
                    sample_count=SAMPLE_PATH_COUNT,
                    path_indices=equally_spaced_path_indices(config.methods.simulations),
                ),
                rows=tuple(behavior_rows),
                sample_paths=tuple(behavior_sample_paths),
            ).to_dict(),
            "rolling_backtest": {
                "calibration_window_days": config.backtest.calibration_window_days,
                "evaluation_period": [
                    config.backtest.evaluation_start,
                    config.backtest.evaluation_end,
                ],
                "simulations_per_origin": config.backtest.simulations,
                "origin_model_count": len(rolling_backtest.origins),
                "summaries": path_backtest_summary(rolling_summaries),
                "period_diagnostics": [asdict(row) for row in period_diagnostics],
            },
        },
        # Omit whitespace to keep the rounded display paths for 500 curves per method across five
        # methods compact in Git.
        compact=True,
    )
    run.complete({"analysis_id": config.analysis_id, **provenance})
    return output
