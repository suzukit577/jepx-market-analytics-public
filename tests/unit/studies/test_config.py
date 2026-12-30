"""Verify the scope and reference settings of the nine-area comparison."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.studies.config import (
    AreaComparisonConfig,
    load_area_comparison_config,
)

ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / "configs" / "area-comparison-v2.toml"


def test_area_comparison_config_pins_nine_areas_and_references() -> None:
    """Check that tracked settings pin nine areas with shared candidates and reference settings."""
    config = load_area_comparison_config(CONFIG)

    assert tuple(config.areas) == AREA_IDS
    assert config.forecast_config.name == "forecast-v2.toml"
    assert config.risk_backtest_config.name == "risk-backtest.toml"


def test_area_comparison_rejects_missing_area() -> None:
    """Reject a partial area selection for a national comparison."""
    config = load_area_comparison_config(CONFIG)
    values = config.model_dump(mode="python")
    values["areas"] = values["areas"][:-1]

    with pytest.raises(ValidationError, match="at least 9"):
        AreaComparisonConfig.model_validate(values)


def test_area_comparison_rejects_retired_area_scope() -> None:
    """Reject legacy representative areas that break the shared candidate set."""
    values = {
        "analysis_id": "area-comparison-v1",
        "forecast_config": Path("forecast.toml"),
        "forecast_config_sha256": "0" * 64,
        "risk_backtest_config": Path("risk-backtest.toml"),
        "risk_backtest_config_sha256": "1" * 64,
        "areas": list(AREA_IDS),
        "full_model_areas": ["tokyo"],
        "output": {"run_dir": Path("artifacts")},
    }

    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        AreaComparisonConfig.model_validate(values)
