"""Compare fundamentals features across multiple origins with inner selection."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from jepx_market_analytics.forecasting.features import ForecastDataset
from jepx_market_analytics.forecasting.fundamental_contracts import (
    FundamentalOriginEvaluation,
)
from jepx_market_analytics.forecasting.fundamental_recipes import FundamentalFeatureRecipe
from jepx_market_analytics.forecasting.fundamental_selection import select_and_fit_model
from jepx_market_analytics.forecasting.fundamental_study_config import FundamentalStudyConfig
from jepx_market_analytics.forecasting.rolling_contracts import RollingOriginPlan
from jepx_market_analytics.forecasting.splits import (
    build_rolling_origin_splits,
    selected_dates,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FundamentalStudyResult:
    """Store feature recipes and forecasts for every outer origin."""

    recipes: tuple[FundamentalFeatureRecipe, ...]
    origins: tuple[FundamentalOriginEvaluation, ...]


def fit_fundamental_study(
    dataset: ForecastDataset,
    recipes: tuple[FundamentalFeatureRecipe, ...],
    config: FundamentalStudyConfig,
) -> FundamentalStudyResult:
    """Select features and model settings only on inner origins to protect outer evaluation."""
    plan = RollingOriginPlan(
        initial_training_days=config.window.initial_training_days,
        validation_days=config.window.validation_days,
        evaluation_days=config.window.evaluation_days,
        step_days=config.window.step_days,
        origin_count=config.window.origin_count,
        training_window=config.window.training_window,
    )
    splits = build_rolling_origin_splits(dataset, plan)
    origins: list[FundamentalOriginEvaluation] = []
    for split in splits:
        forecasts = []
        for recipe in recipes:
            for model_name in config.study.models:
                if model_name == "mlp" and recipe.name not in config.study.mlp_recipes:
                    continue
                logger.info(
                    "Training on fundamentals: origin=%s, recipe=%s, model=%s",
                    split.origin_index,
                    recipe.name,
                    model_name,
                )
                forecasts.append(
                    select_and_fit_model(
                        split,
                        recipe,
                        dataset.targets,
                        model_name,
                        config.selection,
                        config.models,
                    )
                )
        origins.append(
            FundamentalOriginEvaluation(
                split=split,
                evaluation_dates=selected_dates(dataset.dates, split.evaluation_mask),
                actual=dataset.targets[split.evaluation_mask],
                training_actual=dataset.targets[split.training_mask],
                forecasts=tuple(forecasts),
            )
        )
    return FundamentalStudyResult(recipes, tuple(origins))
