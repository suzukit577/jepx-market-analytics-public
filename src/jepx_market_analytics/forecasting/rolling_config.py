"""複数起点の翌日価格予測に使う入力版、分割、推論条件を検証する"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    PositiveInt,
    Probability,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)
from jepx_market_analytics.forecasting.config import ForecastFeatures, ForecastModels
from jepx_market_analytics.forecasting.rolling_contracts import DailyLoss, TrainingWindowMode


class RollingForecastWindow(ConfigSection):
    """利用可能期間と各ローリング起点の日数を表す"""

    delivery_start: IsoDate
    delivery_end: IsoDate
    initial_training_days: PositiveInt
    validation_days: PositiveInt
    evaluation_days: PositiveInt
    step_days: PositiveInt
    origin_count: PositiveInt
    training_window: TrainingWindowMode

    @model_validator(mode="after")
    def validate_window(self) -> Self:
        """時間順と評価期間の非重複を設定読込時に保証する"""
        if self.delivery_start >= self.delivery_end:
            raise ValueError("delivery_start must precede delivery_end.")
        if self.step_days < self.evaluation_days:
            raise ValueError("Rolling evaluation periods must not overlap.")
        if self.origin_count < 2:
            raise ValueError("Rolling forecast requires at least two origins.")
        return self


class RollingForecastStudy(ConfigSection):
    """反復学習へ含める特徴条件を表す"""

    include_topology_variant: bool
    include_fundamental_variant: bool


class RollingForecastInference(ConfigSection):
    """基準モデルと日次損失差のblock bootstrap条件を表す"""

    reference_model: Literal["naive_previous_day"]
    loss_name: DailyLoss
    confidence_level: Probability
    block_length_days: PositiveInt
    bootstrap_resamples: PositiveInt
    random_seed: PositiveInt

    @model_validator(mode="after")
    def validate_inference(self) -> Self:
        """両側区間と十分な再標本化回数を保証する"""
        if self.confidence_level <= 0.5:
            raise ValueError("confidence_level must exceed 0.5.")
        if self.bootstrap_resamples < 1_000:
            raise ValueError("bootstrap_resamples must be at least 1000.")
        return self


class RollingForecastConfig(ConfigSection):
    """公開市場価格を使う複数起点予測検証の全実行条件をまとめる"""

    analysis_id: Literal["price-forecast-rolling-v1", "price-forecast-rolling-v2"]
    database: ConfigPath
    database_fingerprint: Sha256
    window: RollingForecastWindow
    features: ForecastFeatures
    models: ForecastModels
    study: RollingForecastStudy
    inference: RollingForecastInference
    output: OutputConfig

    @model_validator(mode="after")
    def validate_study_scope(self) -> Self:
        """公開市場価格だけの主比較へ未提供の外生特徴を混ぜない"""
        if self.features.include_fundamentals or self.study.include_fundamental_variant:
            raise ValueError("Rolling public-market study cannot require fundamentals.")
        if self.inference.block_length_days > self.window.evaluation_days:
            # 各fold内でブロックを作るため、長さ超過を重い反復学習の後まで持ち越さない
            raise ValueError("Bootstrap block length must not exceed evaluation_days.")
        return self


def load_rolling_forecast_config(
    path: Path,
    *,
    verify_database: bool = True,
) -> RollingForecastConfig:
    """TOMLを厳密に読み、相対パスと必要ならDuckDBの版を検証する"""
    config_path, config = load_toml_model(path, RollingForecastConfig, label="rolling-forecast")
    base = config_path.parent
    config.database = (base / config.database).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if verify_database:
        verify_database_fingerprint(
            config.database, config.database_fingerprint, label="Rolling-forecast"
        )
    return config
