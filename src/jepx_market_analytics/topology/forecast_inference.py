"""通常の曲線統計を基準にPH特徴の予測損失差を区間推定する"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from jepx_market_analytics.core.statistics import paired_moving_block_bootstrap
from jepx_market_analytics.topology.forecast_evaluation import ForecastPredictionRow


@dataclass(frozen=True)
class TopologyLossComparison:
    """通常統計へPHを加えたときの日次損失差と信頼区間を表す"""

    task: str
    loss_name: str
    reference_feature_set: str
    candidate_feature_set: str
    evaluation_days: int
    reference_mean_loss: float
    candidate_mean_loss: float
    mean_candidate_minus_reference: float
    confidence_lower: float
    confidence_upper: float
    confidence_level: float
    block_length_days: int
    bootstrap_resamples: int
    random_seed: int


def _selected_rows(
    predictions: tuple[ForecastPredictionRow, ...],
    task: str,
    feature_set: str,
) -> tuple[ForecastPredictionRow, ...]:
    """タスクと特徴集合に対応する予測をfoldと日付の順に返す"""
    return tuple(
        sorted(
            (row for row in predictions if row.task == task and row.feature_set == feature_set),
            key=lambda row: (row.fold, row.delivery_date),
        )
    )


def compare_topology_losses(
    predictions: tuple[ForecastPredictionRow, ...],
    *,
    confidence_level: float,
    block_length_days: int,
    bootstrap_resamples: int,
    random_seed: int,
) -> tuple[TopologyLossComparison, ...]:
    """通常統計あり条件を対照としてPH追加後の損失差を日次blockで評価する"""
    reference_name = "base_plus_curve_statistics"
    candidate_name = "base_plus_curve_statistics_and_ph"
    results: list[TopologyLossComparison] = []
    for task, loss_name in (
        ("daily_max_regression", "absolute_error"),
        ("spike_classification", "brier_score"),
    ):
        reference = _selected_rows(predictions, task, reference_name)
        candidate = _selected_rows(predictions, task, candidate_name)
        reference_keys = tuple((row.fold, row.delivery_date, row.actual) for row in reference)
        candidate_keys = tuple((row.fold, row.delivery_date, row.actual) for row in candidate)
        if not reference or reference_keys != candidate_keys:
            raise ValueError("Topology loss comparison requires aligned paired predictions.")
        fold_ids = sorted({row.fold for row in reference})
        segment_lengths = tuple(sum(row.fold == fold for row in reference) for fold in fold_ids)
        reference_losses = np.asarray([row.loss for row in reference], dtype=np.float64)
        candidate_losses = np.asarray([row.loss for row in candidate], dtype=np.float64)
        interval = paired_moving_block_bootstrap(
            reference_losses,
            candidate_losses,
            confidence_level=confidence_level,
            block_length=block_length_days,
            resamples=bootstrap_resamples,
            random_seed=random_seed,
            segment_lengths=segment_lengths,
        )
        results.append(
            TopologyLossComparison(
                task=task,
                loss_name=loss_name,
                reference_feature_set=reference_name,
                candidate_feature_set=candidate_name,
                evaluation_days=len(reference),
                reference_mean_loss=float(np.mean(reference_losses)),
                candidate_mean_loss=float(np.mean(candidate_losses)),
                mean_candidate_minus_reference=interval.mean_difference,
                confidence_lower=interval.lower_bound,
                confidence_upper=interval.upper_bound,
                confidence_level=interval.confidence_level,
                block_length_days=interval.block_length,
                bootstrap_resamples=interval.resamples,
                random_seed=interval.random_seed,
            )
        )
    return tuple(results)
