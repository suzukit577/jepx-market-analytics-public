"""Save TDA results as a traceable run."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path

import numpy as np

from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    write_json,
    write_rows,
)
from jepx_market_analytics.core.calendar import calendar_provenance
from jepx_market_analytics.topology.config import TopologyConfig
from jepx_market_analytics.topology.daily_curve import DAILY_TOPOLOGY_FEATURE_NAMES
from jepx_market_analytics.topology.data import TopologyMarketData
from jepx_market_analytics.topology.distance import SimilarDay
from jepx_market_analytics.topology.forecast_evaluation import (
    ForecastCvRow,
    ForecastPredictionRow,
)
from jepx_market_analytics.topology.forecast_inference import TopologyLossComparison
from jepx_market_analytics.topology.market_structure import AreaMerge, MarketStructureSummary
from jepx_market_analytics.topology.regime import RegimeIndicator


@dataclass(frozen=True)
class DiagramPointRow:
    """Represent one point in a daily valley or peak diagram."""

    delivery_date: date
    structure: str
    point_rank: int
    birth: float
    death: float
    persistence: float


@dataclass(frozen=True)
class DailyCurveFeatureRow:
    """Store eight summary features from a day's valley and peak diagrams."""

    delivery_date: date
    normalization: str
    valley_count: float
    valley_total_persistence: float
    valley_max_persistence: float
    valley_persistence_entropy: float
    peak_count: float
    peak_total_persistence: float
    peak_max_persistence: float
    peak_persistence_entropy: float


@dataclass(frozen=True)
class DailyCurveStatisticRow:
    """Represent conventional shape and periodicity statistics of a normalized daily price curve."""

    delivery_date: date
    normalization: str
    value_range: float
    mean_absolute_ramp: float
    maximum_absolute_ramp: float
    ramp_reversal_rate: float
    lag_1_autocorrelation: float
    spectral_entropy: float
    first_harmonic_power_ratio: float
    second_harmonic_power_ratio: float


@dataclass(frozen=True)
class TopologyAnalysisResult:
    """Store tabular results for four TDA applications."""

    diagram_points: tuple[DiagramPointRow, ...]
    daily_curve_features: tuple[DailyCurveFeatureRow, ...]
    daily_curve_statistics: tuple[DailyCurveStatisticRow, ...]
    similar_days: tuple[SimilarDay, ...]
    forecast_rows: tuple[ForecastCvRow, ...]
    forecast_predictions: tuple[ForecastPredictionRow, ...]
    forecast_loss_comparisons: tuple[TopologyLossComparison, ...]
    regime_rows: tuple[RegimeIndicator, ...]
    market_structures: tuple[MarketStructureSummary, ...]
    area_merges: tuple[AreaMerge, ...]


def _mean_metric(
    rows: tuple[ForecastCvRow, ...],
    task: str,
    feature_set: str,
    metric: str,
) -> float | None:
    """Average available fold scores for the same task and features."""
    values = [
        getattr(row, metric)
        for row in rows
        if row.task == task and row.feature_set == feature_set and getattr(row, metric) is not None
    ]
    return float(np.mean(values)) if values else None


def _forecast_summary(rows: tuple[ForecastCvRow, ...]) -> dict[str, object]:
    """Summarize incremental regression and classification effects across folds."""
    result: dict[str, object] = {}
    for task, metrics in (
        ("daily_max_regression", ("mae_yen_per_kwh", "rmse_yen_per_kwh")),
        ("spike_classification", ("roc_auc", "average_precision", "brier_score")),
    ):
        result[task] = {
            feature_set: {
                metric: _mean_metric(rows, task, feature_set, metric) for metric in metrics
            }
            for feature_set in (
                "base",
                "base_plus_curve_statistics",
                "base_plus_daily_curve_ph",
                "base_plus_curve_statistics_and_ph",
            )
        }
    return result


def _regime_event_summary(
    rows: tuple[RegimeIndicator, ...],
    event_dates: list[date],
) -> list[dict[str, object]]:
    """Compare indicators on fixed event dates with averages over the preceding seven days."""
    by_date = {row.window_end: row for row in rows}
    positions = {row.window_end: index for index, row in enumerate(rows)}
    result: list[dict[str, object]] = []
    for event_date in event_dates:
        if event_date not in by_date:
            raise ValueError(f"Regime event date is not available: {event_date}.")
        position = positions[event_date]
        previous = rows[max(0, position - 7) : position]
        result.append(
            {
                "event_date": event_date,
                "h1_max_persistence": by_date[event_date].h1_max_persistence,
                "previous_7d_mean_h1_max_persistence": (
                    float(np.mean([row.h1_max_persistence for row in previous]))
                    if previous
                    else None
                ),
            }
        )
    return result


def write_topology_artifact(
    config_path: Path,
    config: TopologyConfig,
    market: TopologyMarketData,
    result: TopologyAnalysisResult,
    started_at: datetime,
) -> Path:
    """Save TDA tables, summaries and environment details in one completed run."""
    run = begin_artifact_run(
        config.output.run_dir,
        config.analysis_id,
        started_at=started_at,
    )
    output = run.output
    provenance = run.capture_provenance(config_path)
    write_rows(output / "daily_curve_diagrams.csv", result.diagram_points)
    write_rows(output / "daily_curve_features.csv", result.daily_curve_features)
    write_rows(output / "daily_curve_statistics.csv", result.daily_curve_statistics)
    write_rows(output / "similar_days.csv", result.similar_days)
    write_rows(output / "forecast_cv.csv", result.forecast_rows)
    write_rows(output / "forecast_predictions.csv", result.forecast_predictions)
    write_rows(output / "forecast_loss_comparisons.csv", result.forecast_loss_comparisons)
    write_rows(output / "regime_indicators.csv", result.regime_rows)
    write_rows(output / "market_structure.csv", result.market_structures)
    write_rows(output / "market_structure_merges.csv", result.area_merges)

    valid_structure = [row for row in result.market_structures if row.valid and row.complete_period]
    write_json(
        output / "topology_summary.json",
        {
            "analysis_id": config.analysis_id,
            "database_fingerprint": config.database_fingerprint,
            "target_area": config.window.target_area,
            "calendar": calendar_provenance(),
            "delivery_period": [market.dates[0], market.dates[-1]],
            "complete_day_count": len(market.dates),
            "skipped_dates": market.skipped_dates,
            "daily_curve": {
                "normalization": config.daily_curve.normalization,
                "distance": config.daily_curve.distance,
                "feature_names": DAILY_TOPOLOGY_FEATURE_NAMES,
                "query_count": len(config.daily_curve.query_dates),
            },
            "forecast_ablation": _forecast_summary(result.forecast_rows),
            "forecast_incremental_ph_test": [
                asdict(row) for row in result.forecast_loss_comparisons
            ],
            "regime": {
                "normalization": config.regime.normalization,
                "indicator_days": len(result.regime_rows),
                "event_diagnostics": _regime_event_summary(
                    result.regime_rows,
                    config.regime.event_dates,
                ),
                "largest_h1_dates": [
                    asdict(row)
                    for row in sorted(
                        result.regime_rows,
                        key=lambda row: row.h1_max_persistence,
                        reverse=True,
                    )[:5]
                ],
            },
            "market_structure": {
                "preprocessing": config.market_structure.preprocessing,
                "month_count": len(result.market_structures),
                "complete_valid_month_count": len(valid_structure),
                "maximum_last_merge": (
                    asdict(max(valid_structure, key=lambda row: row.last_merge_distance or 0.0))
                    if valid_structure
                    else None
                ),
            },
        },
    )
    run.complete({"analysis_id": config.analysis_id, **calendar_provenance(), **provenance})
    return output
