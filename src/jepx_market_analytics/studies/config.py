"""9エリア比較が参照する予測・リスク設定と対象エリアを検証する"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.core.config import (
    ConfigError,
    ConfigPath,
    ConfigSection,
    OutputConfig,
    Sha256,
    load_toml_model,
)
from jepx_market_analytics.forecasting.config import ForecastConfig, load_forecast_config
from jepx_market_analytics.risk.backtest_config import (
    RiskBacktestConfig,
    load_risk_backtest_config,
    load_risk_backtest_source,
)

AreaId = Literal[
    "hokkaido",
    "tohoku",
    "tokyo",
    "chubu",
    "hokuriku",
    "kansai",
    "chugoku",
    "shikoku",
    "kyushu",
]


class AreaComparisonConfig(ConfigSection):
    """全国比較の参照設定と対象9エリアをまとめる"""

    analysis_id: Literal["area-comparison-v1", "area-comparison-v2"]
    forecast_config: ConfigPath
    forecast_config_sha256: Sha256
    risk_backtest_config: ConfigPath
    risk_backtest_config_sha256: Sha256
    areas: list[AreaId] = Field(min_length=9, max_length=9)
    output: OutputConfig

    @model_validator(mode="after")
    def validate_areas(self) -> Self:
        """全国9エリアの欠落と順序の入れ替わりを拒否する"""
        # エリア順を固定し、表・図・成果物間で列の意味が入れ替わらないようにする
        if tuple(self.areas) != AREA_IDS:
            raise ValueError("areas must contain all JEPX areas in canonical order.")
        return self


def _verify_reference(path: Path, expected_sha256: str) -> None:
    """参照設定の内容が比較実行後に入れ替わることを防ぐ"""
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected_sha256:
        raise ConfigError(f"SHA-256 mismatch for referenced config {path.name}.")


def load_area_comparison_config(path: Path) -> AreaComparisonConfig:
    """TOMLを厳密に読み、参照設定と出力先を設定ファイル基準で解決する"""
    config_path, config = load_toml_model(path, AreaComparisonConfig, label="area comparison")

    # 参照設定を設定ファイル基準で解決し、起動ディレクトリによる取り違えを防ぐ
    base = config_path.parent
    config.forecast_config = (base / config.forecast_config).resolve()
    config.risk_backtest_config = (base / config.risk_backtest_config).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    _verify_reference(config.forecast_config, config.forecast_config_sha256)
    _verify_reference(config.risk_backtest_config, config.risk_backtest_config_sha256)
    return config


def load_area_comparison_inputs(
    config: AreaComparisonConfig,
    *,
    verify_database: bool,
) -> tuple[ForecastConfig, RiskBacktestConfig]:
    """参照する予測・リスク設定を読み、情報集合と入力版を検証する"""
    forecast = load_forecast_config(config.forecast_config, verify_database=verify_database)
    risk = load_risk_backtest_config(
        config.risk_backtest_config,
        verify_database=verify_database,
    )
    load_risk_backtest_source(risk)
    # 全エリアで揃わない入力を混ぜず、市場価格だけの共通条件で地域差を比較する
    if forecast.features.include_fundamentals:
        raise ConfigError("Area comparison requires the market-only forecast configuration.")
    return forecast, risk
