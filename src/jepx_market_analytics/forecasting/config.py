"""翌日価格予測の入力期間、特徴量、モデル条件を検証する"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    PositiveFloat,
    PositiveInt,
    Probability,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)


class ForecastWindow(ConfigSection):
    """特徴量の開始日と、学習・検証・評価の時間境界を表す"""

    delivery_start: IsoDate
    training_end: IsoDate
    validation_end: IsoDate
    evaluation_end: IsoDate

    @model_validator(mode="after")
    def validate_order(self) -> Self:
        """未来側の期間が過去側へ混ざらないよう、4つの日付を昇順に固定する"""
        if not (
            self.delivery_start < self.training_end < self.validation_end < self.evaluation_end
        ):
            raise ValueError("Forecast window dates must be strictly increasing.")
        return self


class ForecastFeatures(ConfigSection):
    """翌日予測時点で利用する遅行特徴と位相特徴の履歴長を表す"""

    target_area: Literal[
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
    lag_days: list[PositiveInt] = Field(min_length=1)
    rolling_window_days: list[PositiveInt] = Field(min_length=1)
    topology_lookback_days: PositiveInt
    include_fundamentals: bool = False
    demand_weather_lag_days: list[PositiveInt] = Field(default_factory=lambda: [2, 7, 14])
    generation_lag_days: list[PositiveInt] = Field(default_factory=lambda: [3, 7, 14])

    @model_validator(mode="after")
    def validate_windows(self) -> Self:
        """基準モデルに必要な前日・前週ラグと、一意な履歴長を保証する"""
        if self.lag_days != sorted(set(self.lag_days)):
            raise ValueError("lag_days must be unique and sorted.")
        if self.rolling_window_days != sorted(set(self.rolling_window_days)):
            raise ValueError("rolling_window_days must be unique and sorted.")
        if 1 not in self.lag_days or 7 not in self.lag_days:
            raise ValueError("lag_days must contain 1 and 7 for the naive baselines.")
        if self.topology_lookback_days < 7:
            raise ValueError("topology_lookback_days must be at least 7.")
        if self.demand_weather_lag_days != sorted(set(self.demand_weather_lag_days)):
            raise ValueError("demand_weather_lag_days must be unique and sorted.")
        if self.generation_lag_days != sorted(set(self.generation_lag_days)):
            raise ValueError("generation_lag_days must be unique and sorted.")
        if self.include_fundamentals:
            # 翌日予測時点で取得できない当日実績を特徴へ混ぜないよう、公表遅延の下限を固定する
            if min(self.demand_weather_lag_days) < 2 or min(self.generation_lag_days) < 3:
                raise ValueError("Fundamentals lags violate the day-ahead information boundary.")
        return self


class ForecastModels(ConfigSection):
    """木モデルとニューラルモデルを同じ条件で比較する計算設定を表す"""

    random_seed: PositiveInt
    random_seeds: list[PositiveInt] = Field(min_length=3)
    tree_iterations: PositiveInt
    neural_epochs: PositiveInt
    early_stopping_patience: PositiveInt
    batch_size: PositiveInt
    learning_rate: PositiveFloat
    hidden_size: PositiveInt
    quantiles: list[Probability] = Field(min_length=3, max_length=3)
    refit_on_validation: bool

    @model_validator(mode="after")
    def validate_quantiles(self) -> Self:
        """分位点を昇順かつ中央値を中央に置く3水準へ固定する"""
        if self.random_seeds != sorted(set(self.random_seeds)):
            raise ValueError("random_seeds must be unique and sorted.")
        if self.quantiles != sorted(set(self.quantiles)):
            raise ValueError("quantiles must be unique and sorted.")
        if self.quantiles[1] != 0.5:
            raise ValueError("quantiles must place the median 0.5 in the center.")
        return self


class ForecastConfig(ConfigSection):
    """固定した公開DuckDBと翌日価格予測の全実行条件をまとめる"""

    analysis_id: Literal[
        "price-forecast-v1",
        "price-forecast-v2",
        "price-forecast-fundamentals-v1",
        "price-forecast-fundamentals-v2",
        "price-forecast-forward-v1",
    ]
    database: ConfigPath
    database_fingerprint: Sha256
    window: ForecastWindow
    features: ForecastFeatures
    models: ForecastModels
    output: OutputConfig


def load_forecast_config(path: Path, *, verify_database: bool = True) -> ForecastConfig:
    """TOMLを厳密に検査し、必要なら公開DuckDBの版も照合する"""
    config_path, config = load_toml_model(path, ForecastConfig, label="forecast")

    base = config_path.parent
    # 実行ディレクトリではなく設定ファイルを基準にし、同じ設定を別環境へ移しても意味を保つ
    config.database = (base / config.database).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if verify_database:
        verify_database_fingerprint(config.database, config.database_fingerprint, label="Forecast")
    return config
