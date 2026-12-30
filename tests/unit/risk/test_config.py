"""Verify risk settings pin inputs, factors, linear exposures and periods."""

from pathlib import Path

import pytest

from jepx_market_analytics.core.config import ConfigError
from jepx_market_analytics.risk.backtest_config import load_risk_backtest_config
from jepx_market_analytics.risk.config import load_risk_config, load_risk_source


def test_loads_risk_configuration(risk_config_path: Path) -> None:
    config = load_risk_config(risk_config_path)
    source = load_risk_source(config)
    assert config.analysis_id == "risk-baseline-v1"
    assert config.exposure.factor_ids == ["system_price", "tokyo_basis"]
    assert source.source_id == "jepx-test"


def test_rejects_zero_exposure(risk_config_path: Path) -> None:
    text = risk_config_path.read_text(encoding="utf-8")
    risk_config_path.write_text(
        text.replace("weights_mwh = [1.0, 1.0]", "weights_mwh = [0.0, 0.0]"),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="non-zero exposure"):
        load_risk_config(risk_config_path)


def test_rejects_unknown_factor(risk_config_path: Path) -> None:
    text = risk_config_path.read_text(encoding="utf-8")
    risk_config_path.write_text(text.replace('"tokyo_basis"', '"unknown_basis"'), encoding="utf-8")
    with pytest.raises(ConfigError, match="unsupported factors"):
        load_risk_config(risk_config_path)


def test_rejects_changed_source_configuration(risk_config_path: Path) -> None:
    source = risk_config_path.parent / "sources" / "jepx-test.toml"
    source.write_text(source.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="SHA-256 mismatch"):
        load_risk_source(load_risk_config(risk_config_path))


def test_rejects_backtest_time_blocks_other_than_six_hours(
    risk_backtest_config_path: Path,
) -> None:
    """Reject inconsistent time bands in forecast conditions and diagnostics."""
    text = risk_backtest_config_path.read_text(encoding="utf-8")
    risk_backtest_config_path.write_text(
        text.replace("time_block_hours = 6", "time_block_hours = 4"),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="conditional_historical.time_block_hours"):
        load_risk_backtest_config(risk_backtest_config_path)


def test_rejects_filtered_initialization_outside_estimation_window(
    risk_backtest_config_path: Path,
) -> None:
    """Reject EWMA initialization spanning the entire estimation window."""
    text = risk_backtest_config_path.read_text(encoding="utf-8")
    risk_backtest_config_path.write_text(
        text.replace("initialization_days = 30", "initialization_days = 364"),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="filtered_historical.initialization_days"):
        load_risk_backtest_config(risk_backtest_config_path)
