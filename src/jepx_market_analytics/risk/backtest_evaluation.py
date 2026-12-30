"""Align rolling VaR forecasts with realized losses and summarize tests."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

import numpy as np

from jepx_market_analytics.risk.backtest_models import (
    BacktestOutcome,
    DailyRiskForecast,
    MethodBacktestSummary,
    RealizedLoss,
    RollingBacktest,
)
from jepx_market_analytics.risk.backtesting import (
    christoffersen_coverage_test,
    kupiec_coverage_test,
)
from jepx_market_analytics.risk.measures import TailRiskMethod


def _applicable_losses(
    forecast: DailyRiskForecast,
    daily: list[RealizedLoss],
) -> list[RealizedLoss]:
    """Select realized losses for a daily forecast or a specified time band."""
    start = forecast.time_block_start_hour
    end = forecast.time_block_end_hour
    if start is None and end is None:
        return daily
    if start is None or end is None or not 0 <= start < end <= 24:
        raise ValueError("Risk forecast time block must be absent or a valid hour range.")
    selected = [row for row in daily if start <= row.delivery_start.hour < end]
    if not selected:
        raise ValueError(
            f"No realized loss for {forecast.delivery_date.isoformat()} in {start:02d}-{end:02d}."
        )
    return selected


def build_backtest_outcomes(backtest: RollingBacktest) -> tuple[BacktestOutcome, ...]:
    """Match forecasts to slots and test for strict VaR exceedance."""
    realized_by_date: dict[date, list[RealizedLoss]] = defaultdict(list)
    for realized in backtest.realized_losses:
        realized_by_date[realized.delivery_start.date()].append(realized)
    outcomes: list[BacktestOutcome] = []
    for forecast in backtest.forecasts:
        daily = realized_by_date.get(forecast.delivery_date, [])
        if not daily:
            raise ValueError(f"No realized loss for {forecast.delivery_date.isoformat()}.")
        for realized in _applicable_losses(forecast, daily):
            outcomes.append(
                BacktestOutcome(
                    delivery_start=realized.delivery_start,
                    method=forecast.method,
                    confidence_level=forecast.confidence_level,
                    realized_loss_yen=realized.loss_yen,
                    var_yen=forecast.var_yen,
                    expected_shortfall_yen=forecast.expected_shortfall_yen,
                    # Only losses strictly above VaR count as right-tail exceedances.
                    is_exceedance=realized.loss_yen > forecast.var_yen,
                )
            )
    return tuple(outcomes)


def _exceedance_episode_lengths(rows: list[BacktestOutcome]) -> tuple[int, ...]:
    """Return lengths of consecutive half-hourly VaR exceedance episodes."""
    lengths: list[int] = []
    current_length = 0
    previous_start = None
    for row in sorted(rows, key=lambda item: item.delivery_start):
        is_next_interval = (
            previous_start is not None
            and row.delivery_start - previous_start == timedelta(minutes=30)
        )
        if row.is_exceedance:
            # Start a new episode across gaps because persistence is unobserved.
            if current_length and not is_next_interval:
                lengths.append(current_length)
                current_length = 0
            current_length += 1
        elif current_length:
            lengths.append(current_length)
            current_length = 0
        previous_start = row.delivery_start
    if current_length:
        lengths.append(current_length)
    return tuple(lengths)


def _forecast_groups(
    forecasts: tuple[DailyRiskForecast, ...],
) -> dict[tuple[TailRiskMethod, float], list[DailyRiskForecast]]:
    """Group forecasts by method and confidence level."""
    grouped: dict[tuple[TailRiskMethod, float], list[DailyRiskForecast]] = defaultdict(list)
    for forecast in forecasts:
        grouped[(forecast.method, forecast.confidence_level)].append(forecast)
    return grouped


def summarize_backtest(
    backtest: RollingBacktest,
    outcomes: tuple[BacktestOutcome, ...],
) -> tuple[MethodBacktestSummary, ...]:
    """
    Compare exceedance frequency, independence and conditional coverage for five methods over one
    period.
    """
    outcome_groups: dict[tuple[TailRiskMethod, float], list[BacktestOutcome]] = defaultdict(list)
    for outcome in outcomes:
        outcome_groups[(outcome.method, outcome.confidence_level)].append(outcome)
    forecast_groups = _forecast_groups(backtest.forecasts)
    summaries: list[MethodBacktestSummary] = []
    for key in sorted(outcome_groups, key=lambda item: (item[1], item[0])):
        method, confidence_level = key
        rows = sorted(outcome_groups[key], key=lambda item: item.delivery_start)
        forecasts = forecast_groups[key]
        realized = np.asarray([row.realized_loss_yen for row in rows])
        thresholds = np.asarray([row.var_yen for row in rows])
        exceedance_rows = [row for row in rows if row.is_exceedance]
        episode_lengths = _exceedance_episode_lengths(rows)
        if exceedance_rows:
            # Assess ES against mean loss on exceedances separately from exceedance frequency.
            mean_exceedance_loss = float(
                np.mean([row.realized_loss_yen for row in exceedance_rows])
            )
            mean_es_on_exceedance = float(
                np.mean([row.expected_shortfall_yen for row in exceedance_rows])
            )
            mean_es_residual = mean_exceedance_loss - mean_es_on_exceedance
            excesses_over_var = [row.realized_loss_yen - row.var_yen for row in exceedance_rows]
            mean_excess_over_var = float(np.mean(excesses_over_var))
            max_excess_over_var = float(np.max(excesses_over_var))
            mean_episode_length = float(np.mean(episode_lengths))
            max_episode_length = max(episode_lengths)
            multi_interval_share = sum(length for length in episode_lengths if length > 1) / len(
                exceedance_rows
            )
        else:
            mean_exceedance_loss = None
            mean_es_on_exceedance = None
            mean_es_residual = None
            mean_excess_over_var = None
            max_excess_over_var = None
            mean_episode_length = None
            max_episode_length = None
            multi_interval_share = None
        summaries.append(
            MethodBacktestSummary(
                method=method,
                confidence_level=confidence_level,
                forecast_days=len({forecast.delivery_date for forecast in forecasts}),
                observations=len(rows),
                exceedance_episode_count=len(episode_lengths),
                mean_exceedance_episode_length_intervals=mean_episode_length,
                max_exceedance_episode_length_intervals=max_episode_length,
                multi_interval_exceedance_share=multi_interval_share,
                # Average aligned thresholds so each realized slot carries equal weight across time
                # bands.
                mean_var_yen=float(np.mean([row.var_yen for row in rows])),
                mean_expected_shortfall_yen=float(
                    np.mean([row.expected_shortfall_yen for row in rows])
                ),
                mean_exceedance_loss_yen=mean_exceedance_loss,
                mean_expected_shortfall_on_exceedance_yen=mean_es_on_exceedance,
                mean_es_residual_yen=mean_es_residual,
                mean_excess_over_var_yen=mean_excess_over_var,
                max_excess_over_var_yen=max_excess_over_var,
                kupiec=kupiec_coverage_test(realized, thresholds, confidence_level),
                christoffersen=christoffersen_coverage_test(realized, thresholds, confidence_level),
            )
        )
    return tuple(summaries)
