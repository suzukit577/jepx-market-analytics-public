"""
Compare distributions, forecasts and VaR tests across nine areas using public market data alone.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from jepx_market_analytics.analytics.factors import FactorChanges, build_factor_changes
from jepx_market_analytics.analytics.market_frame import DailyMarketData, load_daily_market_data
from jepx_market_analytics.analytics.statistics import pearson_autocorrelation
from jepx_market_analytics.data.market import load_market_data
from jepx_market_analytics.forecasting.config import ForecastConfig
from jepx_market_analytics.forecasting.evaluation import evaluate_forecast
from jepx_market_analytics.forecasting.features import build_forecast_dataset
from jepx_market_analytics.forecasting.models import build_naive_forecasts
from jepx_market_analytics.forecasting.runner import fit_model_comparison
from jepx_market_analytics.forecasting.splits import selected_dates, split_forecast_dataset
from jepx_market_analytics.risk.backtest_config import (
    RiskBacktestConfig,
    load_risk_backtest_source,
)
from jepx_market_analytics.risk.backtest_evaluation import (
    build_backtest_outcomes,
    summarize_backtest,
)
from jepx_market_analytics.risk.exposure import area_purchase_exposure
from jepx_market_analytics.risk.rolling import build_rolling_backtest
from jepx_market_analytics.studies.artifacts import write_area_comparison_artifact
from jepx_market_analytics.studies.config import (
    load_area_comparison_config,
    load_area_comparison_inputs,
)
from jepx_market_analytics.studies.models import (
    AreaDescription,
    AreaForecastMetric,
    AreaRiskMetric,
)

logger = logging.getLogger(__name__)


def _describe_area(area: str, market: DailyMarketData) -> AreaDescription:
    """Flatten 48 daily slots to calculate comparable statistics across nine areas."""
    values = market.target_price.reshape(-1)
    return AreaDescription(
        area=area,
        observations=len(values),
        mean_yen_per_kwh=float(np.mean(values)),
        standard_deviation_yen_per_kwh=float(np.std(values)),
        q99_yen_per_kwh=float(np.quantile(values, 0.99)),
        maximum_yen_per_kwh=float(np.max(values)),
        lag_1_day_autocorrelation=pearson_autocorrelation(values, 48),
        lag_1_week_autocorrelation=pearson_autocorrelation(values, 48 * 7),
    )


def _forecast_area(
    area: str,
    base: ForecastConfig,
) -> tuple[AreaDescription, list[AreaForecastMetric]]:
    """Run market EDA and the fixed chronological forecast comparison for one area."""
    market = load_daily_market_data(
        base.database,
        area,
        base.window.delivery_start,
        base.window.evaluation_end,
    )
    # Vary only the area to isolate regional differences from model settings.
    features = base.features.model_copy(update={"target_area": area, "include_fundamentals": False})
    dataset = build_forecast_dataset(market, features, include_topology=False)
    training, validation, evaluation = split_forecast_dataset(
        dataset,
        base.window.training_end,
        base.window.validation_end,
        base.window.evaluation_end,
    )
    training_dates = selected_dates(dataset.dates, training)
    validation_dates = selected_dates(dataset.dates, validation)
    evaluation_dates = selected_dates(dataset.dates, evaluation)
    forecasts = list(
        build_naive_forecasts(
            evaluation_dates,
            dataset.base_features[evaluation],
            dataset.base_feature_names,
            (*training_dates, *validation_dates),
            np.concatenate((dataset.targets[training], dataset.targets[validation]), axis=0),
        )
    )
    forecasts.extend(
        fit_model_comparison(
            dataset,
            training,
            validation,
            evaluation,
            base.models,
            include_topology_variant=False,
            include_fundamental_variant=False,
        )
    )
    spike_threshold = float(np.quantile(dataset.targets[training], 0.99))
    rows = []
    for forecast in forecasts:
        metric = evaluate_forecast(
            forecast,
            dataset.targets[evaluation],
            tuple(base.models.quantiles),
            spike_threshold,
        )
        rows.append(
            AreaForecastMetric(
                area=area,
                model_name=metric.model_name,
                mae_yen_per_kwh=metric.mae_yen_per_kwh,
                rmse_yen_per_kwh=metric.rmse_yen_per_kwh,
                spike_mae_yen_per_kwh=metric.spike_mae_yen_per_kwh,
                mean_pinball_loss=metric.mean_pinball_loss,
                central_interval_coverage=metric.central_interval_coverage,
                fit_seconds=metric.fit_seconds,
            )
        )
    rows.sort(key=lambda item: item.mae_yen_per_kwh)
    return _describe_area(area, market), rows


def _risk_area(
    area: str,
    changes: FactorChanges,
    base: RiskBacktestConfig,
) -> list[AreaRiskMetric]:
    """Summarize five rolling evaluations of a 1 MWh purchase in one area."""
    exposure = area_purchase_exposure(area)
    backtest = build_rolling_backtest(
        changes=changes,
        exposure=exposure,
        evaluation_start=base.window.evaluation_start,
        evaluation_end=base.window.evaluation_end,
        estimation_window_days=base.window.estimation_window_days,
        confidence_levels=base.methods.confidence_levels,
        simulations=base.methods.monte_carlo_simulations,
        random_seed=base.methods.random_seed,
        time_block_hours=base.conditional_historical.time_block_hours,
        filtered_half_life_days=base.filtered_historical.half_life_days,
        filtered_initialization_days=base.filtered_historical.initialization_days,
    )
    summaries = summarize_backtest(backtest, build_backtest_outcomes(backtest))
    return [
        AreaRiskMetric(
            area=area,
            method=summary.method,
            confidence_level=summary.confidence_level,
            observations=summary.kupiec.observations,
            exceedances=summary.kupiec.exceedances,
            observed_rate=summary.kupiec.observed_rate,
            kupiec_p_value=summary.kupiec.p_value,
            christoffersen_independence_p_value=summary.christoffersen.independence_p_value,
            mean_var_yen=summary.mean_var_yen,
            mean_expected_shortfall_yen=summary.mean_expected_shortfall_yen,
        )
        for summary in summaries
    ]


def run_area_comparison(config_path: Path) -> Path:
    """
    Compare descriptive statistics, day-ahead forecasts and rolling VaR under the same conditions
    across nine areas.
    """
    started_at = datetime.now(UTC)
    config = load_area_comparison_config(config_path)
    forecast_config, risk_config = load_area_comparison_inputs(config, verify_database=True)
    source = load_risk_backtest_source(risk_config)
    market, records = load_market_data(source.data)
    selected = market.between(
        risk_config.window.delivery_start,
        risk_config.window.delivery_end,
    )
    changes = build_factor_changes(selected, risk_config.window.lag_intervals)

    descriptions: list[AreaDescription] = []
    forecasts: list[AreaForecastMetric] = []
    risks: list[AreaRiskMetric] = []
    for area in config.areas:
        logger.info("Running area comparison: area=%s", area)
        description, area_forecasts = _forecast_area(
            area,
            forecast_config,
        )
        descriptions.append(description)
        forecasts.extend(area_forecasts)
        risks.extend(_risk_area(area, changes, risk_config))

    output = write_area_comparison_artifact(
        config_path,
        config,
        forecast_config,
        risk_config,
        records,
        descriptions,
        forecasts,
        risks,
        started_at,
    )
    logger.info("Saved nine-area comparison: path=%s", output)
    return output
