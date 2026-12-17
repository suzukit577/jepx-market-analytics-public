"""日次曲線PHを使う予測特徴と時間順評価による追加効果の比較を検査する"""

from datetime import date, timedelta

import numpy as np

from jepx_market_analytics.topology.curve_statistics import summarize_curve_statistics
from jepx_market_analytics.topology.daily_curve import (
    daily_curve_topology,
    summarize_daily_curve,
)
from jepx_market_analytics.topology.forecast import build_daily_forecast_dataset
from jepx_market_analytics.topology.forecast_evaluation import evaluate_topology_ablation
from jepx_market_analytics.topology.forecast_inference import compare_topology_losses


def _inputs(
    day_count: int = 180,
) -> tuple[tuple[date, ...], np.ndarray, np.ndarray, np.ndarray]:
    """暦と周期性を持つ小さい日次価格標本を作る"""
    dates = tuple(date(2025, 1, 1) + timedelta(days=index) for index in range(day_count))
    slots = np.arange(48, dtype=np.float64)
    prices = np.asarray(
        [
            10.0
            + 2.0 * np.sin(2.0 * np.pi * slots / 48.0)
            + 0.01 * index
            + (4.0 if index % 23 == 0 else 0.0)
            for index in range(day_count)
        ]
    )
    topologies = [daily_curve_topology(curve, "zscore") for curve in prices]
    curve_statistics = np.stack(
        [summarize_curve_statistics(topology.normalized_curve) for topology in topologies]
    )
    summaries = np.stack([summarize_daily_curve(topology) for topology in topologies])
    return dates, prices, curve_statistics, summaries


def test_forecast_features_do_not_use_target_day_price() -> None:
    """対象日の実績を変えても、その日の予測特徴は変わらない"""
    dates, prices, curve_statistics, summaries = _inputs()
    changed_prices = prices.copy()
    changed_prices[-1] += 100.0
    changed_statistics = curve_statistics.copy()
    changed_statistics[-1] += 100.0
    changed_summaries = summaries.copy()
    changed_summaries[-1] += 100.0

    baseline = build_daily_forecast_dataset(dates, prices, curve_statistics, summaries)
    changed = build_daily_forecast_dataset(
        dates,
        changed_prices,
        changed_statistics,
        changed_summaries,
    )

    np.testing.assert_allclose(baseline.base_features[-1], changed.base_features[-1])
    np.testing.assert_allclose(
        baseline.curve_statistic_features[-1], changed.curve_statistic_features[-1]
    )
    np.testing.assert_allclose(baseline.topology_features[-1], changed.topology_features[-1])
    assert baseline.target_daily_max[-1] != changed.target_daily_max[-1]
    assert baseline.base_feature_names[:7] == (
        "weekday_sin",
        "weekday_cos",
        "year_sin",
        "year_cos",
        "is_weekend",
        "is_holiday",
        "is_weekend_or_holiday",
    )


def test_ablation_uses_expanding_time_ordered_folds() -> None:
    """各foldの学習末日が評価開始日より前にあり、特徴ありなしを同数返す"""
    dates, prices, curve_statistics, summaries = _inputs()
    dataset = build_daily_forecast_dataset(dates, prices, curve_statistics, summaries)

    result = evaluate_topology_ablation(dataset, split_count=3, spike_quantile=0.9)

    assert len(result.metrics) == 24
    assert all(row.training_end < row.evaluation_start for row in result.metrics)
    assert {row.feature_set for row in result.metrics} == {
        "base",
        "base_plus_curve_statistics",
        "base_plus_daily_curve_ph",
        "base_plus_curve_statistics_and_ph",
    }
    assert len(result.predictions) == 2 * 4 * sum(
        row.evaluation_observations
        for row in result.metrics
        if row.task == "daily_max_regression" and row.feature_set == "base"
    )


def test_incremental_ph_test_uses_paired_daily_losses_and_fold_boundaries() -> None:
    """通常統計ありを対照にPH追加後の損失差を2タスクで区間推定する"""
    dates, prices, curve_statistics, summaries = _inputs()
    dataset = build_daily_forecast_dataset(dates, prices, curve_statistics, summaries)
    evaluation = evaluate_topology_ablation(dataset, split_count=3, spike_quantile=0.9)

    comparisons = compare_topology_losses(
        evaluation.predictions,
        confidence_level=0.95,
        block_length_days=7,
        bootstrap_resamples=1_000,
        random_seed=577,
    )

    assert {row.task for row in comparisons} == {
        "daily_max_regression",
        "spike_classification",
    }
    assert all(row.reference_feature_set == "base_plus_curve_statistics" for row in comparisons)
    assert all(
        row.candidate_feature_set == "base_plus_curve_statistics_and_ph" for row in comparisons
    )
    assert all(row.evaluation_days > row.block_length_days for row in comparisons)
    assert all(row.confidence_lower <= row.confidence_upper for row in comparisons)


def test_forecast_windows_do_not_treat_missing_date_as_lag() -> None:
    """欠損日の影響が28日履歴から外れるまで予測標本を作らない"""
    dates, prices, curve_statistics, summaries = _inputs(day_count=80)
    missing_date = dates[35]
    kept = np.asarray([current != missing_date for current in dates], dtype=np.bool_)
    filtered_dates = tuple(current for current in dates if current != missing_date)

    dataset = build_daily_forecast_dataset(
        filtered_dates,
        prices[kept],
        curve_statistics[kept],
        summaries[kept],
    )

    blocked_start = missing_date + timedelta(days=1)
    blocked_end = missing_date + timedelta(days=28)
    assert all(not blocked_start <= current <= blocked_end for current in dataset.dates)
