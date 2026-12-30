"""Aggregate rolling scenario results by model and confidence level."""

from __future__ import annotations

import numpy as np

from jepx_market_analytics.risk.backtesting import (
    christoffersen_coverage_test,
    kupiec_coverage_test,
)
from jepx_market_analytics.risk.diagnostics import season_name
from jepx_market_analytics.risk.path_backtest_models import (
    PathModelBacktestSummary,
    PathOriginBacktest,
    PathPeriodDiagnostic,
    PathTailBacktestEstimate,
    RollingPathBacktest,
)
from jepx_market_analytics.risk.path_processes import PATH_PROCESS_NAMES, ProcessName


def summarize_path_backtest(
    backtest: RollingPathBacktest,
) -> tuple[PathModelBacktestSummary, ...]:
    """Summarize cumulative daily loss exceedances, coverage and ES residuals by model and level."""
    grouped: dict[
        tuple[ProcessName, float],
        list[tuple[PathOriginBacktest, PathTailBacktestEstimate]],
    ] = {}
    for origin in backtest.origins:
        for estimate in origin.estimates:
            grouped.setdefault((origin.model, estimate.confidence_level), []).append(
                (origin, estimate)
            )

    summaries: list[PathModelBacktestSummary] = []
    for model in PATH_PROCESS_NAMES:
        model_keys = sorted(key for key in grouped if key[0] == model)
        for key in model_keys:
            rows = sorted(grouped[key], key=lambda item: item[0].delivery_date)
            if len(rows) < 2:
                raise ValueError("Path backtest summary requires at least two origins per group.")
            confidence_level = key[1]
            realized = np.asarray([origin.realized_loss_yen for origin, _ in rows])
            forecast_var = np.asarray([estimate.var_yen for _, estimate in rows])
            forecast_es = np.asarray([estimate.expected_shortfall_yen for _, estimate in rows])
            coverages = np.asarray(
                [estimate.pointwise_interval_coverage_rate for _, estimate in rows]
            )
            crps_values = np.asarray([origin.mean_pointwise_crps_yen_per_kwh for origin, _ in rows])
            energy_scores = np.asarray([origin.energy_score_yen_per_kwh for origin, _ in rows])
            exceedance_mask = realized > forecast_var
            # Measure ES residuals only on VaR exceedance days as a separate tail severity
            # diagnostic.
            mean_es_residual = (
                float(np.mean(realized[exceedance_mask] - forecast_es[exceedance_mask]))
                if np.any(exceedance_mask)
                else None
            )
            kupiec = kupiec_coverage_test(realized, forecast_var, confidence_level)
            summaries.append(
                PathModelBacktestSummary(
                    model=model,
                    confidence_level=confidence_level,
                    observations=len(rows),
                    exceedances=kupiec.exceedances,
                    exceedance_rate=kupiec.observed_rate,
                    mean_var_yen=float(np.mean(forecast_var)),
                    mean_expected_shortfall_yen=float(np.mean(forecast_es)),
                    mean_pointwise_interval_coverage_rate=float(np.mean(coverages)),
                    mean_pointwise_crps_yen_per_kwh=float(np.mean(crps_values)),
                    mean_energy_score_yen_per_kwh=float(np.mean(energy_scores)),
                    mean_es_residual_on_exceedance_yen=mean_es_residual,
                    kupiec=kupiec,
                    christoffersen=christoffersen_coverage_test(
                        realized, forecast_var, confidence_level
                    ),
                )
            )
    return tuple(summaries)


def summarize_path_periods(backtest: RollingPathBacktest) -> tuple[PathPeriodDiagnostic, ...]:
    """
    Compute descriptive statistics for the same daily results overall, by quarter and by season.
    """
    grouped: dict[
        tuple[str, str, ProcessName, float],
        list[tuple[PathOriginBacktest, PathTailBacktestEstimate]],
    ] = {}
    for origin in backtest.origins:
        day = origin.delivery_date
        periods = (
            ("all", "all"),
            ("quarter", f"{day.year}-Q{(day.month - 1) // 3 + 1}"),
            ("season", season_name(day.month)),
        )
        for period_kind, period in periods:
            for estimate in origin.estimates:
                key = (period_kind, period, origin.model, estimate.confidence_level)
                grouped.setdefault(key, []).append((origin, estimate))

    summaries: list[PathPeriodDiagnostic] = []
    for (period_kind, period, model, level), rows in sorted(grouped.items()):
        origins = [origin for origin, _ in rows]
        correlations = [
            origin.mean_offdiagonal_correlation
            for origin in origins
            if origin.mean_offdiagonal_correlation is not None
        ]
        exceedances = sum(estimate.is_var_exceedance for _, estimate in rows)
        # Seasonal slicing breaks date continuity. Avoid tests on small subsets.
        summaries.append(
            PathPeriodDiagnostic(
                period_kind=period_kind,
                period=period,
                model=model,
                confidence_level=level,
                observations=len(rows),
                exceedances=exceedances,
                exceedance_rate=exceedances / len(rows),
                mean_pointwise_interval_coverage_rate=float(
                    np.mean([estimate.pointwise_interval_coverage_rate for _, estimate in rows])
                ),
                mean_pointwise_crps_yen_per_kwh=float(
                    np.mean([origin.mean_pointwise_crps_yen_per_kwh for origin in origins])
                ),
                mean_energy_score_yen_per_kwh=float(
                    np.mean([origin.energy_score_yen_per_kwh for origin in origins])
                ),
                mean_variogram_score_yen_per_kwh=float(
                    np.mean([origin.variogram_score_yen_per_kwh for origin in origins])
                ),
                mean_offdiagonal_correlation=(
                    float(np.mean(correlations)) if correlations else None
                ),
                correlation_origins=len(correlations),
                min_valid_correlation_pairs=min(
                    origin.valid_correlation_pairs for origin in origins
                ),
                mean_forecast_spike_probability=float(
                    np.mean([origin.forecast_spike_probability for origin in origins])
                ),
                realized_spike_rate=float(
                    np.mean([origin.is_realized_spike for origin in origins])
                ),
            )
        )
    return tuple(summaries)
