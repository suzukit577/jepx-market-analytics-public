"""Verify information boundaries and comparisons for incremental fundamentals analysis."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np

from jepx_market_analytics.forecasting.features import ForecastDataset
from jepx_market_analytics.forecasting.fundamental_contracts import FundamentalDailyLoss
from jepx_market_analytics.forecasting.fundamental_diagnostics import (
    compare_feature_losses,
    distribution_shift_rows,
)
from jepx_market_analytics.forecasting.fundamental_optimization import optimize_candidates
from jepx_market_analytics.forecasting.fundamental_recipes import (
    FundamentalFeatureRecipe,
    build_fundamental_recipes,
)
from jepx_market_analytics.forecasting.fundamental_selection import (
    build_inner_splits,
    select_and_fit_model,
)
from jepx_market_analytics.forecasting.fundamental_study_config import (
    FeatureRecipeName,
    FundamentalStudySelection,
    LightgbmCandidate,
    load_fundamental_study_config,
)
from jepx_market_analytics.forecasting.fundamentals import DailyFundamentalsData
from jepx_market_analytics.forecasting.rolling_contracts import RollingOriginSplit


def _dates(day_count: int) -> tuple[date, ...]:
    """Return consecutive daily dates for synthetic samples."""
    return tuple(date(2024, 1, 1) + timedelta(days=index) for index in range(day_count))


def _dataset(day_count: int = 70) -> tuple[ForecastDataset, DailyFundamentalsData]:
    """Generate deterministic inputs for feature group and oracle boundary checks."""
    dates = _dates(day_count)
    day = np.arange(day_count, dtype=np.float64)[:, np.newaxis, np.newaxis]
    slot = np.arange(48, dtype=np.float64)[np.newaxis, :, np.newaxis]
    base = np.concatenate((day + slot / 48.0, np.broadcast_to(slot, (day_count, 48, 1))), axis=2)
    names = (
        "demand_mwh_per_hour_lag_2d",
        "demand_mwh_per_hour_lag_7d",
        "temperature_c_lag_2d",
        "temperature_c_lag_7d",
        "wind_generation_mwh_lag_3d",
        "wind_generation_mwh_lag_7d",
    )
    fundamentals = np.concatenate(
        [day * (index + 1.0) + slot / (index + 2.0) for index in range(len(names))],
        axis=2,
    )
    targets = 2.0 * base[:, :, 0] - 0.1 * base[:, :, 1]
    dataset = ForecastDataset(
        dates=dates,
        base_features=base,
        topology_features=np.empty((day_count, 0), dtype=np.float64),
        fundamental_features=fundamentals,
        targets=targets,
        base_feature_names=("market_level", "slot"),
        topology_feature_names=(),
        fundamental_feature_names=names,
    )
    oracle_values = np.concatenate(
        [day * (index + 1.0) + slot for index in range(12)],
        axis=2,
    )
    return dataset, DailyFundamentalsData(dates, oracle_values)


def test_feature_recipes_separate_availability_representation_and_oracle() -> None:
    """
    Distinguish prior-week proxies, group observations, derived features and nonoperational oracle
    inputs.
    """
    dataset, fundamentals = _dataset()
    names: list[FeatureRecipeName] = [
        "market",
        "weekly_proxy",
        "demand",
        "weather",
        "generation",
        "all_raw",
        "all_derived",
        "oracle_all",
    ]

    recipes = {
        recipe.name: recipe for recipe in build_fundamental_recipes(dataset, fundamentals, names)
    }

    assert recipes["weekly_proxy"].feature_names[-3:] == (
        "demand_mwh_per_hour_lag_7d",
        "temperature_c_lag_7d",
        "wind_generation_mwh_lag_7d",
    )
    assert len(recipes["all_derived"].feature_names) > len(recipes["all_raw"].feature_names)
    assert recipes["market"].deployable
    assert not recipes["oracle_all"].deployable
    assert all(
        name.endswith("_current_day_oracle") for name in recipes["oracle_all"].feature_names[2:]
    )
    np.testing.assert_allclose(recipes["oracle_all"].features[:, :, 2:], fundamentals.values)


def test_inner_splits_remain_inside_outer_training_period() -> None:
    """Keep candidate scoring dates outside outer validation and evaluation periods."""
    config = load_fundamental_study_config(
        Path("configs/forecast-fundamental-study-v1.toml"),
        verify_database=False,
    )
    outer_training = np.zeros(500, dtype=np.bool_)
    outer_training[:365] = True

    splits = build_inner_splits(outer_training, config.selection)

    assert config.study.mlp_recipes == config.study.recipes
    assert len(splits) == config.selection.inner_origin_count
    for split in splits:
        assert np.all(~split.evaluation_mask | outer_training)
        assert not np.any(split.training_mask & split.validation_mask)
        assert not np.any(split.training_mask & split.evaluation_mask)
        assert not np.any(split.validation_mask & split.evaluation_mask)


def test_ridge_selection_uses_inner_scores_before_outer_evaluation() -> None:
    """Select Ridge regularization over multiple inner origins and predict the outer period once."""
    dataset, fundamentals = _dataset()
    recipe = build_fundamental_recipes(dataset, fundamentals, ["market"])[0]
    config = load_fundamental_study_config(
        Path("configs/forecast-fundamental-study-v1.toml"),
        verify_database=False,
    )
    selection_raw = config.selection.model_dump(mode="python")
    selection_raw.update(
        inner_origin_count=2,
        inner_validation_days=5,
        inner_evaluation_days=5,
        inner_step_days=5,
        ridge_alphas=[0.1, 10.0],
    )
    selection = FundamentalStudySelection.model_validate(selection_raw)
    masks = [np.zeros(70, dtype=np.bool_) for _ in range(3)]
    masks[0][:50] = True
    masks[1][50:60] = True
    masks[2][60:] = True
    dates = dataset.dates
    origin = RollingOriginSplit(
        origin_index=0,
        training_window="expanding",
        training_start=dates[0],
        training_end=dates[49],
        validation_start=dates[50],
        validation_end=dates[59],
        evaluation_start=dates[60],
        evaluation_end=dates[-1],
        training_mask=masks[0],
        validation_mask=masks[1],
        evaluation_mask=masks[2],
    )

    tuned = select_and_fit_model(
        origin,
        recipe,
        dataset.targets,
        "ridge",
        selection,
        config.models,
    )

    assert tuned.forecast.point.shape == (10, 48)
    assert sum(trial.selected for trial in tuned.trials) == 1
    assert tuned.selected_candidate in {"alpha_0.1", "alpha_10"}


def test_optuna_search_is_seeded_and_includes_manual_candidates() -> None:
    """Reproduce serial Optuna trials and retain the manual candidate for comparison."""
    config = load_fundamental_study_config(
        Path("configs/forecast-fundamental-study-optuna-v1.toml"),
        verify_database=False,
    )
    selection_raw = config.selection.model_dump(mode="python")
    selection_raw["optuna"]["startup_trials"] = 1
    selection_raw["optuna"]["lightgbm_trials"] = 4
    selection_raw["optuna"]["mlp_trials"] = 4
    selection = FundamentalStudySelection.model_validate(selection_raw)

    def evaluate(candidate: object) -> tuple[float, ...]:
        """Return deterministic inner losses with a known optimum."""
        assert isinstance(candidate, LightgbmCandidate)
        score = abs(candidate.num_leaves - 31) + abs(candidate.reg_lambda - 1.0)
        return float(score), float(score + 0.1)

    first = optimize_candidates("lightgbm", selection, evaluate)
    second = optimize_candidates("lightgbm", selection, evaluate)

    assert len(first) == 4
    assert [score.parameters for score in first] == [score.parameters for score in second]
    assert {score.name for score in first[:3]} == {
        "compact_regularized",
        "balanced",
        "strong_regularization",
    }
    assert min(first, key=lambda score: np.mean(score.fold_scores)).name == "balanced"


def test_paired_loss_comparison_reports_direction_and_relative_change() -> None:
    """
    Check that same-day improvement signs agree across intervals, relative differences and decision
    labels.
    """
    config = load_fundamental_study_config(
        Path("configs/forecast-fundamental-study-v1.toml"),
        verify_database=False,
    )
    rows: list[FundamentalDailyLoss] = []
    for index, current_date in enumerate(_dates(30)):
        for recipe, loss in (("market", 2.0 + index / 100.0), ("demand", 1.0 + index / 100.0)):
            rows.append(
                FundamentalDailyLoss(
                    origin_index=0,
                    delivery_date=current_date,
                    model_name="ridge",
                    recipe_name=recipe,
                    deployable=True,
                    daily_mae_yen_per_kwh=loss,
                    daily_rmse_yen_per_kwh=loss,
                )
            )

    comparison = compare_feature_losses(tuple(rows), config.inference)[0]

    assert comparison.inference_result == "improvement_supported"
    assert comparison.mean_candidate_minus_reference == -1.0
    assert comparison.relative_mae_change_percent < 0.0


def test_distribution_shift_keeps_missing_feature_diagnostics() -> None:
    """Keep excluded columns in diagnostics and explain why they are unavailable."""
    features = np.arange(8 * 48 * 2, dtype=np.float64).reshape(8, 48, 2)
    features[0, 0, 1] = np.nan
    recipe = FundamentalFeatureRecipe(
        name="demand",
        features=features,
        feature_names=("complete", "missing"),
        groups=("market", "demand"),
        deployable=True,
    )
    training = np.asarray([True] * 4 + [False] * 4, dtype=np.bool_)
    evaluation = ~training

    rows = {
        row.feature_name: row for row in distribution_shift_rows(recipe, 0, training, evaluation)
    }

    assert rows["complete"].usable_for_model
    assert not rows["missing"].usable_for_model
    assert rows["missing"].training_missing_rate > 0.0
