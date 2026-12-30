"""Verify pinned multi-origin settings and public market analysis boundaries."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from jepx_market_analytics.forecasting.rolling_config import (
    RollingForecastConfig,
    load_rolling_forecast_config,
)


def test_loads_pinned_rolling_forecast_study_without_local_database() -> None:
    """Check splits and inference settings without reading the untracked DuckDB."""
    config = load_rolling_forecast_config(
        Path("configs/forecast-rolling-v2.toml"),
        verify_database=False,
    )

    assert config.analysis_id == "price-forecast-rolling-v2"
    assert config.window.origin_count == 4
    assert config.window.evaluation_days == config.window.step_days == 90
    assert config.inference.reference_model == "naive_previous_day"
    assert not config.study.include_topology_variant
    assert not config.study.include_fundamental_variant


def test_rejects_overlapping_rolling_evaluation_periods() -> None:
    """Reject repeated use of the same observed date across origins."""
    config = load_rolling_forecast_config(
        Path("configs/forecast-rolling-v2.toml"),
        verify_database=False,
    )
    raw = config.model_dump(mode="python")
    raw["window"]["step_days"] = 30

    with pytest.raises(ValidationError, match="must not overlap"):
        RollingForecastConfig.model_validate(raw)


def test_rejects_bootstrap_block_longer_than_each_evaluation_fold() -> None:
    """Reject blocks longer than a fold before training starts."""
    config = load_rolling_forecast_config(
        Path("configs/forecast-rolling-v2.toml"),
        verify_database=False,
    )
    raw = config.model_dump(mode="python")
    raw["inference"]["block_length_days"] = config.window.evaluation_days + 1

    with pytest.raises(ValidationError, match="must not exceed evaluation_days"):
        RollingForecastConfig.model_validate(raw)
