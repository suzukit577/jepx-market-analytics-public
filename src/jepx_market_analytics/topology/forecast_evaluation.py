"""日次曲線PHと通常統計量の予測寄与を同じ時間順foldで評価する"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
from numpy.typing import NDArray
from sklearn.linear_model import LogisticRegression, Ridge  # type: ignore[import-untyped]
from sklearn.metrics import (  # type: ignore[import-untyped]
    average_precision_score,
    brier_score_loss,
    mean_absolute_error,
    mean_squared_error,
    roc_auc_score,
)
from sklearn.model_selection import TimeSeriesSplit  # type: ignore[import-untyped]
from sklearn.pipeline import make_pipeline  # type: ignore[import-untyped]
from sklearn.preprocessing import StandardScaler  # type: ignore[import-untyped]

from jepx_market_analytics.topology.forecast import DailyForecastDataset


@dataclass(frozen=True)
class ForecastCvRow:
    """1つの時間順fold、タスク、特徴集合に対する評価指標を表す"""

    fold: int
    task: str
    model_name: str
    feature_set: str
    training_start: date
    training_end: date
    evaluation_start: date
    evaluation_end: date
    training_observations: int
    evaluation_observations: int
    spike_threshold_yen_per_kwh: float | None
    mae_yen_per_kwh: float | None
    rmse_yen_per_kwh: float | None
    roc_auc: float | None
    average_precision: float | None
    brier_score: float | None


@dataclass(frozen=True)
class ForecastPredictionRow:
    """対標本比較に使う1つの予測日、タスク、特徴集合の予測を表す"""

    fold: int
    delivery_date: date
    task: str
    feature_set: str
    actual: float
    prediction: float
    loss: float


@dataclass(frozen=True)
class TopologyForecastEvaluation:
    """fold別指標と日別予測を同じ評価から得た結果として保持する"""

    metrics: tuple[ForecastCvRow, ...]
    predictions: tuple[ForecastPredictionRow, ...]


def _feature_sets(dataset: DailyForecastDataset) -> tuple[tuple[str, NDArray[np.float64]], ...]:
    """基本、通常統計、PH、および両者を加えた4条件を同じ標本で返す"""
    base_with_statistics = np.column_stack(
        (dataset.base_features, dataset.curve_statistic_features)
    )
    return (
        ("base", dataset.base_features),
        ("base_plus_curve_statistics", base_with_statistics),
        (
            "base_plus_daily_curve_ph",
            np.column_stack((dataset.base_features, dataset.topology_features)),
        ),
        (
            "base_plus_curve_statistics_and_ph",
            np.column_stack((base_with_statistics, dataset.topology_features)),
        ),
    )


def _classification_metrics(
    labels: NDArray[np.bool_],
    probability: NDArray[np.float64],
) -> tuple[float | None, float | None, float]:
    """片方のclassしかないfoldを明示しつつ確率分類の指標を返す"""
    roc_auc = float(roc_auc_score(labels, probability)) if len(np.unique(labels)) == 2 else None
    average_precision = (
        float(average_precision_score(labels, probability)) if np.any(labels) else None
    )
    return roc_auc, average_precision, float(brier_score_loss(labels, probability))


def _prediction_rows(
    fold: int,
    dates: tuple[date, ...],
    task: str,
    feature_set: str,
    actual: NDArray[np.float64] | NDArray[np.bool_],
    prediction: NDArray[np.float64],
) -> list[ForecastPredictionRow]:
    """同じ日付の実績と予測を対標本のlong形式へ変換する"""
    return [
        ForecastPredictionRow(
            fold=fold,
            delivery_date=current_date,
            task=task,
            feature_set=feature_set,
            actual=float(observed),
            prediction=float(estimated),
            loss=float(
                abs(observed - estimated)
                if task == "daily_max_regression"
                else (observed - estimated) ** 2
            ),
        )
        for current_date, observed, estimated in zip(dates, actual, prediction, strict=True)
    ]


def evaluate_topology_ablation(
    dataset: DailyForecastDataset,
    *,
    split_count: int,
    spike_quantile: float,
) -> TopologyForecastEvaluation:
    """expanding-window CVで通常統計に対するPHの増分価値まで比較する"""
    if split_count < 2 or split_count >= len(dataset.dates):
        raise ValueError("Time-series split count is outside the available observations.")
    if not 0.5 < spike_quantile < 1.0:
        raise ValueError("Spike quantile must lie between 0.5 and 1.0.")
    metrics: list[ForecastCvRow] = []
    predictions: list[ForecastPredictionRow] = []
    splitter = TimeSeriesSplit(n_splits=split_count)
    for fold, (training, evaluation) in enumerate(splitter.split(dataset.base_features), start=1):
        if int(np.max(training)) >= int(np.min(evaluation)):
            raise AssertionError("Time-series cross-validation leaked future observations.")
        training_target = dataset.target_daily_max[training]
        evaluation_target = dataset.target_daily_max[evaluation]
        evaluation_dates = tuple(dataset.dates[int(index)] for index in evaluation)
        # 閾値もfold内の学習期間だけで推定し、評価期間の価格分布を参照しない
        threshold = float(np.quantile(training_target, spike_quantile))
        training_labels = training_target >= threshold
        evaluation_labels = evaluation_target >= threshold
        for feature_set, features in _feature_sets(dataset):
            regression = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
            regression.fit(features[training], training_target)
            point = np.asarray(regression.predict(features[evaluation]), dtype=np.float64)
            metrics.append(
                ForecastCvRow(
                    fold,
                    "daily_max_regression",
                    "ridge",
                    feature_set,
                    dataset.dates[int(training[0])],
                    dataset.dates[int(training[-1])],
                    evaluation_dates[0],
                    evaluation_dates[-1],
                    len(training),
                    len(evaluation),
                    None,
                    float(mean_absolute_error(evaluation_target, point)),
                    float(np.sqrt(mean_squared_error(evaluation_target, point))),
                    None,
                    None,
                    None,
                )
            )
            predictions.extend(
                _prediction_rows(
                    fold,
                    evaluation_dates,
                    "daily_max_regression",
                    feature_set,
                    evaluation_target,
                    point,
                )
            )
            classifier = make_pipeline(
                StandardScaler(), LogisticRegression(max_iter=2_000, random_state=577)
            )
            classifier.fit(features[training], training_labels)
            probability = np.asarray(
                classifier.predict_proba(features[evaluation])[:, 1], dtype=np.float64
            )
            roc_auc, average_precision, brier = _classification_metrics(
                evaluation_labels, probability
            )
            metrics.append(
                ForecastCvRow(
                    fold,
                    "spike_classification",
                    "logistic_regression",
                    feature_set,
                    dataset.dates[int(training[0])],
                    dataset.dates[int(training[-1])],
                    evaluation_dates[0],
                    evaluation_dates[-1],
                    len(training),
                    len(evaluation),
                    threshold,
                    None,
                    None,
                    roc_auc,
                    average_precision,
                    brier,
                )
            )
            predictions.extend(
                _prediction_rows(
                    fold,
                    evaluation_dates,
                    "spike_classification",
                    feature_set,
                    evaluation_labels,
                    probability,
                )
            )
    return TopologyForecastEvaluation(tuple(metrics), tuple(predictions))
