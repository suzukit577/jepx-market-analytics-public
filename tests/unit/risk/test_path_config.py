"""価格曲線シナリオ比較設定の厳密な検証を確認する"""

from pathlib import Path

import pytest

from jepx_market_analytics.core.config import ConfigError
from jepx_market_analytics.risk.path_config import load_path_risk_config


def test_repository_path_risk_config_is_valid_without_database_read() -> None:
    """管理対象設定が5方式と妥当なシミュレーション条件を持つ"""
    config = load_path_risk_config(Path("configs/path-risk-v3.toml"), verify_database=False)
    assert set(config.methods.processes) == {
        "day_vector_bootstrap",
        "day_vector_bootstrap_additive",
        "filtered_day_vector_bootstrap",
        "factor_gaussian",
        "daily_ou",
    }
    assert config.methods.simulations == 100_000
    assert config.backtest.calibration_window_days == 365
    assert config.backtest.simulations == 2_000


def test_path_risk_config_rejects_missing_process(tmp_path: Path) -> None:
    """比較対象が欠けた設定を完全なモデル比較として受理しない"""
    source = Path("configs/path-risk-v3.toml").read_text()
    invalid = source.replace(', "daily_ou"', "")
    path = tmp_path / "invalid.toml"
    path.write_text(invalid)
    with pytest.raises(ConfigError, match="at least 5 items|five supported models"):
        load_path_risk_config(path, verify_database=False)
