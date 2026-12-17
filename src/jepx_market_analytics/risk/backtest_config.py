"""時間順のVaRバックテスト設定を読み込み、入力期間を検査する"""

from __future__ import annotations

import hashlib
from datetime import date, timedelta
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.config import (
    ConfigError,
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    PositiveFloat,
    PositiveInt,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)
from jepx_market_analytics.data.config import JepxSourceConfig, load_jepx_source_config
from jepx_market_analytics.risk.config import ExposureSettings, RiskMethods


class BacktestWindow(ConfigSection):
    """因子構築期間、固定長推定窓、評価期間を表す"""

    delivery_start: IsoDate
    delivery_end: IsoDate
    lag_intervals: PositiveInt
    estimation_window_days: PositiveInt
    evaluation_start: IsoDate
    evaluation_end: IsoDate

    @model_validator(mode="after")
    def validate_periods(self) -> Self:
        """未来情報を使わず完全な推定窓を確保できる期間だけを受け付ける"""
        if self.delivery_start >= self.delivery_end:
            raise ValueError("delivery_start must precede delivery_end.")
        if self.lag_intervals % 48:
            raise ValueError("lag_intervals must be a multiple of the 48 daily intervals.")
        if self.evaluation_start > self.evaluation_end:
            raise ValueError("evaluation_start must not follow evaluation_end.")
        # 差分で失われる先頭期間も考慮し、各評価日に完全な推定窓が残ることを確認する
        first_change = self.delivery_start + timedelta(days=self.lag_intervals // 48)
        first_training = self.evaluation_start - timedelta(days=self.estimation_window_days)
        if first_training < first_change or self.evaluation_end > self.delivery_end:
            raise ValueError("Evaluation period must have a complete prior estimation window.")
        return self


class ConditionalHistoricalSettings(ConfigSection):
    """季節・時間帯条件付きヒストリカル法の既知時点区分を表す"""

    time_block_hours: Literal[6]


class FilteredHistoricalSettings(ConfigSection):
    """EWMAフィルタード・ヒストリカル法の分散更新条件を表す"""

    half_life_days: PositiveFloat
    initialization_days: PositiveInt


class BacktestMarketStateInput(ConfigSection):
    """事後の市場状態診断に使う公開DuckDBを指定する"""

    database: ConfigPath
    database_fingerprint: Sha256
    interconnector_codes: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_codes(self) -> Self:
        """二桁コードを重複なく指定し、対象境界を暗黙に選ばない"""
        if len(set(self.interconnector_codes)) != len(self.interconnector_codes):
            raise ValueError("interconnector_codes must be unique.")
        if any(len(code) != 2 or not code.isdigit() for code in self.interconnector_codes):
            raise ValueError("interconnector_codes must contain two-digit codes.")
        return self


class RiskBacktestConfig(ConfigSection):
    """固定したJEPX入力とローリング検証条件をまとめる"""

    analysis_id: Literal["risk-backtest-v1"]
    jepx_source_config: ConfigPath
    source_config_sha256: Sha256
    basis_tolerance_yen_per_kwh: PositiveFloat
    window: BacktestWindow
    exposure: ExposureSettings
    methods: RiskMethods
    conditional_historical: ConditionalHistoricalSettings
    filtered_historical: FilteredHistoricalSettings
    output: OutputConfig
    market_state: BacktestMarketStateInput | None = None

    @model_validator(mode="after")
    def validate_filtered_historical(self) -> Self:
        """分散初期化期間を固定長推定窓の内側に収める"""
        if self.filtered_historical.initialization_days >= self.window.estimation_window_days:
            raise ValueError(
                "filtered_historical.initialization_days must be shorter "
                "than the estimation window."
            )
        return self


def load_risk_backtest_config(
    path: Path,
    *,
    verify_database: bool = True,
) -> RiskBacktestConfig:
    """TOMLを厳密に検査し、必要なら市場状態DBの版も照合する"""
    config_path, config = load_toml_model(path, RiskBacktestConfig, label="risk backtest")
    base = config_path.parent
    # 設定とDBを一緒に移動できるよう、すべての相対パスを設定位置から解決する
    config.jepx_source_config = (base / config.jepx_source_config).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if config.market_state is not None:
        config.market_state.database = (base / config.market_state.database).resolve()
        if verify_database:
            verify_database_fingerprint(
                config.market_state.database,
                config.market_state.database_fingerprint,
                label="Market-state",
            )
    return config


def load_risk_backtest_source(config: RiskBacktestConfig) -> JepxSourceConfig:
    """JEPX設定のハッシュとバックテストに必要な固定期間を確認する"""
    source_path = config.jepx_source_config
    if hashlib.sha256(source_path.read_bytes()).hexdigest() != config.source_config_sha256:
        raise ConfigError(f"SHA-256 mismatch for source config {source_path.name}.")
    source = load_jepx_source_config(source_path)
    if source.data.source_end is None:
        raise ConfigError("Risk backtest requires a finite JEPX source snapshot.")
    raw_start = date(source.data.fiscal_years[0], 4, 1)
    window = config.window
    if window.delivery_start < raw_start or window.delivery_end > source.data.source_end:
        raise ConfigError("Risk backtest window must lie inside the JEPX source snapshot.")
    return source
