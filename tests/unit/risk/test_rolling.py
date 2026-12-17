"""未来の実現値を使わないローリングVaR予測を検証する"""

from datetime import date, datetime, time, timedelta

import numpy as np

from jepx_market_analytics.analytics.factors import FactorChanges
from jepx_market_analytics.data.contracts import JST
from jepx_market_analytics.risk.backtest_evaluation import (
    _exceedance_episode_lengths,
    build_backtest_outcomes,
    summarize_backtest,
)
from jepx_market_analytics.risk.backtest_models import BacktestOutcome
from jepx_market_analytics.risk.exposure import LinearExposure
from jepx_market_analytics.risk.rolling import build_rolling_backtest


def _changes(last_day_value: float) -> FactorChanges:
    """4日目だけ値を変えられる、4日分の完全な30分系列を作る"""
    start = date(2024, 1, 1)
    observed_at = []
    values = []
    for day_offset in range(4):
        midnight = datetime.combine(start + timedelta(days=day_offset), time(), JST)
        for slot in range(48):
            observed_at.append(midnight + timedelta(minutes=30 * slot))
            value = last_day_value if day_offset == 3 else day_offset + slot / 100.0
            values.append((value,))
    return FactorChanges(tuple(observed_at), ("test_factor",), np.asarray(values))


def _run(changes: FactorChanges):  # type: ignore[no-untyped-def]
    """共通条件で4日目を評価する"""
    return build_rolling_backtest(
        changes=changes,
        exposure=LinearExposure("test", ("test_factor",), (1.0,)),
        evaluation_start=date(2024, 1, 4),
        evaluation_end=date(2024, 1, 4),
        estimation_window_days=2,
        confidence_levels=(0.95,),
        simulations=1_000,
        random_seed=42,
        time_block_hours=6,
        filtered_half_life_days=1.0,
        filtered_initialization_days=1,
    )


def test_rolling_forecasts_exclude_evaluation_day() -> None:
    """評価日の極端な実現値を変えても、その日の予測値が変わらない"""
    ordinary = _run(_changes(3.0))
    stressed = _run(_changes(100.0))
    assert ordinary.forecasts == stressed.forecasts
    assert ordinary.realized_losses != stressed.realized_losses
    assert {forecast.training_observations for forecast in ordinary.forecasts} == {24, 96}


def test_rolling_backtest_compares_five_methods_on_same_outcomes() -> None:
    """5方式を同じ48個の実現損失へ対応付けて検定する"""
    backtest = _run(_changes(100.0))
    outcomes = build_backtest_outcomes(backtest)
    summaries = summarize_backtest(backtest, outcomes)
    assert len(backtest.forecasts) == 8
    assert len(outcomes) == 5 * 48
    assert {summary.method for summary in summaries} == {
        "historical",
        "season_time_historical",
        "ewma_filtered_historical",
        "variance_covariance",
        "gaussian_monte_carlo",
    }
    assert {summary.observations for summary in summaries} == {48}
    assert all(summary.mean_es_residual_yen is not None for summary in summaries)
    assert {summary.exceedance_episode_count for summary in summaries} == {1}
    assert {summary.mean_exceedance_episode_length_intervals for summary in summaries} == {48.0}
    assert {summary.max_exceedance_episode_length_intervals for summary in summaries} == {48}
    assert {summary.multi_interval_exceedance_share for summary in summaries} == {1.0}
    assert all(
        summary.mean_excess_over_var_yen is not None and summary.mean_excess_over_var_yen > 0
        for summary in summaries
    )


def test_exceedance_episode_does_not_cross_missing_intervals() -> None:
    """連続する2コマと、欠測後の超過を別episodeとして数える"""
    start = datetime(2024, 1, 1, tzinfo=JST)
    rows = [
        BacktestOutcome(
            delivery_start=start + timedelta(minutes=offset),
            method="historical",
            confidence_level=0.99,
            realized_loss_yen=2.0,
            var_yen=1.0,
            expected_shortfall_yen=1.5,
            is_exceedance=True,
        )
        for offset in (0, 30, 90)
    ]
    assert _exceedance_episode_lengths(rows) == (2, 1)


def test_conditioned_forecasts_use_known_season_and_time_blocks() -> None:
    """条件付き方式が各時間帯の過去標本だけを使い、12コマずつ評価する"""
    backtest = _run(_changes(100.0))
    forecasts = [
        forecast for forecast in backtest.forecasts if forecast.method == "season_time_historical"
    ]
    assert [(row.time_block_start_hour, row.time_block_end_hour) for row in forecasts] == [
        (0, 6),
        (6, 12),
        (12, 18),
        (18, 24),
    ]
    assert {row.training_observations for row in forecasts} == {24}
    outcomes = [
        row for row in build_backtest_outcomes(backtest) if row.method == "season_time_historical"
    ]
    assert len(outcomes) == 48
    assert len({row.delivery_start for row in outcomes}) == 48
