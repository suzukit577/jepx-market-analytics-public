"""Run four TDA analyses from the pinned public DuckDB."""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.topology.artifacts import (
    DailyCurveFeatureRow,
    DailyCurveStatisticRow,
    DiagramPointRow,
    TopologyAnalysisResult,
    write_topology_artifact,
)
from jepx_market_analytics.topology.config import load_topology_config
from jepx_market_analytics.topology.curve_statistics import summarize_curve_statistics
from jepx_market_analytics.topology.daily_curve import (
    DailyCurveTopology,
    daily_curve_topology,
    summarize_daily_curve,
)
from jepx_market_analytics.topology.data import load_topology_market_data
from jepx_market_analytics.topology.distance import SimilarDay, find_similar_days
from jepx_market_analytics.topology.forecast import build_daily_forecast_dataset
from jepx_market_analytics.topology.forecast_evaluation import evaluate_topology_ablation
from jepx_market_analytics.topology.forecast_inference import compare_topology_losses
from jepx_market_analytics.topology.market_structure import monthly_market_structures
from jepx_market_analytics.topology.regime import rolling_regime_indicators

logger = logging.getLogger(__name__)


def _build_daily_curves(
    dates: tuple[date, ...],
    prices: np.ndarray,
    normalization: str,
) -> tuple[
    dict[date, DailyCurveTopology],
    np.ndarray,
    np.ndarray,
    list[DiagramPointRow],
    list[DailyCurveFeatureRow],
    list[DailyCurveStatisticRow],
]:
    """Compute daily PH diagrams and predictive summaries together for all dates."""
    diagrams: dict[date, DailyCurveTopology] = {}
    curve_statistics: list[np.ndarray] = []
    summaries: list[np.ndarray] = []
    point_rows: list[DiagramPointRow] = []
    feature_rows: list[DailyCurveFeatureRow] = []
    statistic_rows: list[DailyCurveStatisticRow] = []
    for current_date, curve in zip(dates, prices, strict=True):
        topology = daily_curve_topology(curve, normalization)  # type: ignore[arg-type]
        diagrams[current_date] = topology
        statistics = summarize_curve_statistics(topology.normalized_curve)
        curve_statistics.append(statistics)
        statistic_rows.append(
            DailyCurveStatisticRow(
                current_date,
                normalization,
                *map(float, statistics),
            )
        )
        summary = summarize_daily_curve(topology)
        summaries.append(summary)
        feature_rows.append(DailyCurveFeatureRow(current_date, normalization, *map(float, summary)))
        for structure, diagram in (
            ("valley", topology.valley_diagram),
            ("peak", topology.peak_diagram),
        ):
            lifetimes = diagram[:, 1] - diagram[:, 0]
            ranked = sorted(
                zip(diagram, lifetimes, strict=True),
                key=lambda item: (-float(item[1]), float(item[0][0])),
            )
            for rank, (point, persistence) in enumerate(ranked, start=1):
                point_rows.append(
                    DiagramPointRow(
                        current_date,
                        structure,
                        rank,
                        float(point[0]),
                        float(point[1]),
                        float(persistence),
                    )
                )
    return (
        diagrams,
        np.stack(curve_statistics),
        np.stack(summaries),
        point_rows,
        feature_rows,
        statistic_rows,
    )


def run_topology_analysis(config_path: Path) -> Path:
    """
    Compute applications one through four separately and save them with the same input version.
    """
    started_at = datetime.now(UTC)
    config = load_topology_config(config_path)
    market = load_topology_market_data(
        config.database,
        config.window.delivery_start,
        config.window.delivery_end,
    )
    target_prices = market.prices_for(config.window.target_area)
    (
        diagrams,
        curve_statistics,
        summaries,
        diagram_rows,
        feature_rows,
        statistic_rows,
    ) = _build_daily_curves(market.dates, target_prices, config.daily_curve.normalization)
    similar_rows: list[SimilarDay] = []
    for query_date in config.daily_curve.query_dates:
        similar_rows.extend(find_similar_days(query_date, diagrams, config.daily_curve.top_k))

    forecast_dataset = build_daily_forecast_dataset(
        market.dates,
        target_prices,
        curve_statistics,
        summaries,
    )
    forecast_evaluation = evaluate_topology_ablation(
        forecast_dataset,
        split_count=config.forecast.cross_validation_splits,
        spike_quantile=config.forecast.spike_quantile,
    )
    loss_comparisons = compare_topology_losses(
        forecast_evaluation.predictions,
        confidence_level=config.forecast.bootstrap_confidence_level,
        block_length_days=config.forecast.bootstrap_block_length_days,
        bootstrap_resamples=config.forecast.bootstrap_resamples,
        random_seed=config.forecast.bootstrap_random_seed,
    )
    regime_rows = rolling_regime_indicators(
        market.dates,
        target_prices,
        window_days=config.regime.window_days,
        dimension=config.regime.embedding_dimension,
        delay_slots=config.regime.delay_slots,
        subsample_stride=config.regime.subsample_stride,
        normalization=config.regime.normalization,
    )
    structure_rows, merge_rows = monthly_market_structures(
        market.dates,
        market.area_prices,
        AREA_IDS,
        config.market_structure.preprocessing,
    )
    result = TopologyAnalysisResult(
        diagram_points=tuple(diagram_rows),
        daily_curve_features=tuple(feature_rows),
        daily_curve_statistics=tuple(statistic_rows),
        similar_days=tuple(similar_rows),
        forecast_rows=forecast_evaluation.metrics,
        forecast_predictions=forecast_evaluation.predictions,
        forecast_loss_comparisons=loss_comparisons,
        regime_rows=tuple(regime_rows),
        market_structures=tuple(structure_rows),
        area_merges=tuple(merge_rows),
    )
    output = write_topology_artifact(config_path, config, market, result, started_at)
    logger.info("Saved TDA results: path=%s", output)
    return output
