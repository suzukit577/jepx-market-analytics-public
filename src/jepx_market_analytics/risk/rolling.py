"""受渡日より前の固定長標本だけで時間順のVaR予測を作る"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime, timedelta

import numpy as np

from jepx_market_analytics.analytics.factors import FactorChanges
from jepx_market_analytics.risk.backtest_models import (
    DailyRiskForecast,
    RealizedLoss,
    RollingBacktest,
)
from jepx_market_analytics.risk.exposure import LinearExposure, linear_losses
from jepx_market_analytics.risk.measures import (
    TailRiskEstimate,
    empirical_tail_risk,
    ewma_filtered_scenarios,
    gaussian_tail_risk,
)

_INTERVALS_PER_DAY = 48
_SEASON_MONTHS = ((12, 1, 2), (3, 4, 5), (6, 7, 8), (9, 10, 11))


def _dates(start: date, end: date) -> tuple[date, ...]:
    """両端を含む連続した日付を返す"""
    return tuple(start + timedelta(days=offset) for offset in range((end - start).days + 1))


def _index_by_date(changes: FactorChanges) -> dict[date, tuple[int, ...]]:
    """因子変化の行番号を受渡日ごとに時刻順でまとめる"""
    grouped: dict[date, list[int]] = {}
    for index, observed_at in enumerate(changes.observed_at):
        grouped.setdefault(observed_at.date(), []).append(index)
    return {day: tuple(indices) for day, indices in grouped.items()}


def _complete_day_indices(
    by_date: dict[date, tuple[int, ...]], days: Sequence[date]
) -> tuple[int, ...]:
    """欠測日や不完全日を推定標本へ黙って混ぜず、行番号を返す"""
    indices: list[int] = []
    for day in days:
        daily = by_date.get(day, ())
        if len(daily) != _INTERVALS_PER_DAY:
            raise ValueError(f"Risk backtest requires 48 factor changes on {day.isoformat()}.")
        indices.extend(daily)
    return tuple(indices)


def _monte_carlo_estimates(
    training_losses: np.ndarray,
    confidence_levels: Sequence[float],
    simulations: int,
    random_seed: int,
    forecast_date: date,
) -> tuple[TailRiskEstimate, ...]:
    """線形損失の正規分布から、日付に固定した乱数で裾リスクを推定する"""
    mean = float(np.mean(training_losses))
    volatility = float(np.std(training_losses, ddof=1))
    # 線形変換後の正規分布は1変量正規分布になるため、同じ平均・分散から直接生成する
    seed = np.random.SeedSequence((random_seed, forecast_date.toordinal()))
    simulated = np.random.default_rng(seed).normal(mean, volatility, simulations)
    return tuple(
        empirical_tail_risk(simulated, level, method="gaussian_monte_carlo")
        for level in confidence_levels
    )


def _unconditional_estimates(
    training_losses: np.ndarray,
    confidence_levels: Sequence[float],
    simulations: int,
    random_seed: int,
    forecast_date: date,
    filtered_half_life_days: float,
    filtered_initialization_days: int,
) -> tuple[TailRiskEstimate, ...]:
    """同じ無条件標本から従来3方式と時変分散方式の計測値を作る"""
    analytical = tuple(
        estimate
        for level in confidence_levels
        for estimate in (
            empirical_tail_risk(training_losses, level),
            gaussian_tail_risk(training_losses, level),
        )
    )
    simulated = _monte_carlo_estimates(
        training_losses, confidence_levels, simulations, random_seed, forecast_date
    )
    filtered_scenarios = ewma_filtered_scenarios(
        training_losses,
        half_life_observations=filtered_half_life_days * _INTERVALS_PER_DAY,
        initialization_observations=filtered_initialization_days * _INTERVALS_PER_DAY,
    )
    filtered = tuple(
        empirical_tail_risk(
            filtered_scenarios,
            level,
            method="ewma_filtered_historical",
        )
        for level in confidence_levels
    )
    return analytical + simulated + filtered


def _season_months(month: int) -> tuple[int, ...]:
    """予測時点で確定している暦月を三か月の季節へ対応付ける"""
    return next(months for months in _SEASON_MONTHS if month in months)


def _conditioned_estimates(
    training_losses: np.ndarray,
    training_times: tuple[datetime, ...],
    forecast_date: date,
    confidence_levels: Sequence[float],
    time_block_hours: int,
) -> tuple[tuple[int, int, TailRiskEstimate], ...]:
    """予測日の季節と受渡時間帯が同じ過去標本だけでヒストリカル法を推定する"""
    season_months = _season_months(forecast_date.month)
    estimates: list[tuple[int, int, TailRiskEstimate]] = []
    for block_start in range(0, 24, time_block_hours):
        block_end = block_start + time_block_hours
        positions = [
            index
            for index, observed_at in enumerate(training_times)
            if observed_at.month in season_months and block_start <= observed_at.hour < block_end
        ]
        # 季節と時間帯は受渡前に確定するため、実現価格を条件選択へ使わない
        conditioned_losses = training_losses[np.asarray(positions, dtype=np.int64)]
        estimates.extend(
            (
                block_start,
                block_end,
                empirical_tail_risk(
                    conditioned_losses,
                    level,
                    method="season_time_historical",
                ),
            )
            for level in confidence_levels
        )
    return tuple(estimates)


def build_rolling_backtest(
    changes: FactorChanges,
    exposure: LinearExposure,
    evaluation_start: date,
    evaluation_end: date,
    estimation_window_days: int,
    confidence_levels: Sequence[float],
    simulations: int,
    random_seed: int,
    time_block_hours: int,
    filtered_half_life_days: float,
    filtered_initialization_days: int,
) -> RollingBacktest:
    """各評価日の直前標本で5方式の裾リスク予測を計算する。

    推定窓を1日ずつ移動し、評価日の損失を閾値推定へ含めない
    """
    if evaluation_start > evaluation_end or estimation_window_days < 2:
        raise ValueError("Risk backtest period and estimation window must be valid.")
    if time_block_hours <= 0 or 24 % time_block_hours:
        raise ValueError("time_block_hours must be a positive divisor of 24.")
    if filtered_half_life_days <= 0:
        raise ValueError("filtered_half_life_days must be positive.")
    if not 1 <= filtered_initialization_days < estimation_window_days:
        raise ValueError("filtered_initialization_days must be shorter than the estimation window.")
    losses = linear_losses(changes, exposure)
    by_date = _index_by_date(changes)
    forecasts: list[DailyRiskForecast] = []
    realized: list[RealizedLoss] = []
    for forecast_date in _dates(evaluation_start, evaluation_end):
        # calendar dayで窓を切り、欠測日を別日の48コマで埋め合わせない
        training_start = forecast_date - timedelta(days=estimation_window_days)
        training_days = _dates(training_start, forecast_date - timedelta(days=1))
        training_indices = _complete_day_indices(by_date, training_days)
        evaluation_indices = _complete_day_indices(by_date, (forecast_date,))
        training_losses = losses[np.asarray(training_indices)]
        training_times = tuple(changes.observed_at[index] for index in training_indices)
        estimates = _unconditional_estimates(
            training_losses,
            confidence_levels,
            simulations,
            random_seed,
            forecast_date,
            filtered_half_life_days,
            filtered_initialization_days,
        )
        # 無条件方式は1日共通の閾値として48コマすべてへ対応付ける
        forecasts.extend(
            DailyRiskForecast(
                delivery_date=forecast_date,
                estimation_start=training_start,
                estimation_end=forecast_date - timedelta(days=1),
                training_observations=len(training_indices),
                method=estimate.method,
                confidence_level=estimate.confidence_level,
                time_block_start_hour=None,
                time_block_end_hour=None,
                var_yen=estimate.var_yen,
                expected_shortfall_yen=estimate.expected_shortfall_yen,
            )
            for estimate in estimates
        )
        conditioned = _conditioned_estimates(
            training_losses,
            training_times,
            forecast_date,
            confidence_levels,
            time_block_hours,
        )
        # 条件付き方式は時間帯ごとに標本数が異なるため、その実数を成果物へ残す
        forecasts.extend(
            DailyRiskForecast(
                delivery_date=forecast_date,
                estimation_start=training_start,
                estimation_end=forecast_date - timedelta(days=1),
                training_observations=estimate.observations,
                method=estimate.method,
                confidence_level=estimate.confidence_level,
                time_block_start_hour=block_start,
                time_block_end_hour=block_end,
                var_yen=estimate.var_yen,
                expected_shortfall_yen=estimate.expected_shortfall_yen,
            )
            for block_start, block_end, estimate in conditioned
        )
        realized.extend(
            RealizedLoss(changes.observed_at[index], float(losses[index]))
            for index in evaluation_indices
        )
    return RollingBacktest(tuple(forecasts), tuple(realized))
