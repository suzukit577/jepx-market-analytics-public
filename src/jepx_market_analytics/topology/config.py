"""4つのTDA用途に共通する入力版、前処理、評価条件を検証する"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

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
from jepx_market_analytics.topology.daily_curve import NormalizationMode
from jepx_market_analytics.topology.market_structure import MarketPreprocessing


class TopologyWindow(ConfigSection):
    """TDAで使う公開市場データの期間と対象エリアを表す"""

    delivery_start: IsoDate
    delivery_end: IsoDate
    target_area: Literal[
        "system",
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

    @model_validator(mode="after")
    def validate_period(self) -> Self:
        """開始日が終了日より前にある分析期間だけを受け付ける"""
        if self.delivery_start >= self.delivery_end:
            raise ValueError("delivery_start must precede delivery_end.")
        return self


class DailyCurveConfig(ConfigSection):
    """日次曲線PHの前処理、類似度、固定照会日を表す"""

    normalization: NormalizationMode
    distance: Literal["bottleneck"]
    top_k: PositiveInt
    query_dates: list[IsoDate] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_queries(self) -> Self:
        """同じ照会日を重複計算しないよう、一意かつ昇順に固定する"""
        if self.query_dates != sorted(set(self.query_dates)):
            raise ValueError("query_dates must be unique and sorted.")
        return self


class TopologyForecastConfig(ConfigSection):
    """TDA特徴の追加効果比較に使うfold、スパイク、推論条件を表す"""

    cross_validation_splits: PositiveInt
    spike_quantile: Probability
    bootstrap_confidence_level: Probability
    bootstrap_block_length_days: PositiveInt
    bootstrap_resamples: PositiveInt
    bootstrap_random_seed: PositiveInt

    @model_validator(mode="after")
    def validate_evaluation(self) -> Self:
        """複数foldと上側分位点を使う比較に限定する"""
        if self.cross_validation_splits < 2:
            raise ValueError("cross_validation_splits must be at least 2.")
        if self.spike_quantile <= 0.5:
            raise ValueError("spike_quantile must exceed 0.5.")
        if self.bootstrap_confidence_level <= 0.5:
            raise ValueError("bootstrap_confidence_level must exceed 0.5.")
        if self.bootstrap_resamples < 1_000:
            raise ValueError("bootstrap_resamples must be at least 1000.")
        return self


class RegimeConfig(ConfigSection):
    """遅延埋め込みRips PHの履歴窓と点群サイズを表す"""

    window_days: PositiveInt
    embedding_dimension: PositiveInt
    delay_slots: PositiveInt
    subsample_stride: PositiveInt
    normalization: NormalizationMode
    event_dates: list[IsoDate]

    @model_validator(mode="after")
    def validate_embedding(self) -> Self:
        """輪を表せる次元と複数日の窓、および一意なイベント日を保証する"""
        if self.window_days < 2:
            raise ValueError("window_days must be at least 2.")
        # JEPXの日内2山形状は2次元で自己交差しやすいため、埋め込みは3次元以上に限定する
        if self.embedding_dimension < 3:
            raise ValueError("embedding_dimension must be at least 3.")
        if self.event_dates != sorted(set(self.event_dates)):
            raise ValueError("event_dates must be unique and sorted.")
        return self


class MarketStructureConfig(ConfigSection):
    """エリア相関距離を集計する期間単位を表す"""

    frequency: Literal["month"]
    preprocessing: MarketPreprocessing


class TopologyConfig(ConfigSection):
    """4用途を同じ固定DuckDBから再生成する全条件をまとめる"""

    analysis_id: Literal["market-topology-v1"]
    database: ConfigPath
    database_fingerprint: Sha256
    window: TopologyWindow
    daily_curve: DailyCurveConfig
    forecast: TopologyForecastConfig
    regime: RegimeConfig
    market_structure: MarketStructureConfig
    output: OutputConfig

    @model_validator(mode="after")
    def validate_selected_dates(self) -> Self:
        """照会日とイベント日を固定した分析期間の内側へ限定する"""
        selected = (*self.daily_curve.query_dates, *self.regime.event_dates)
        if any(
            current < self.window.delivery_start or current > self.window.delivery_end
            for current in selected
        ):
            raise ValueError("Selected topology dates must lie inside the analysis window.")
        return self


def load_topology_config(path: Path, *, verify_database: bool = True) -> TopologyConfig:
    """TOMLを厳密に読み、相対パスと必要ならDuckDBの版を検証する"""
    config_path, config = load_toml_model(path, TopologyConfig, label="topology")

    # 実行場所が変わっても同じ入力と出力を指すよう、設定ファイルをパスの基準にする
    base = config_path.parent
    config.database = (base / config.database).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if verify_database:
        verify_database_fingerprint(config.database, config.database_fingerprint, label="Topology")
    return config
