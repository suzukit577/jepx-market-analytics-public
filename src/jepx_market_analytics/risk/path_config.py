"""翌日価格曲線シナリオの確率過程比較に用いる設定を検証する"""

from __future__ import annotations

from datetime import timedelta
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
from jepx_market_analytics.risk.path_processes import PATH_PROCESS_NAMES, ProcessName


class PathRiskWindow(ConfigSection):
    """校正へ使う閉区間と、シミュレーション対象日の直前日を表す"""

    delivery_start: IsoDate
    calibration_end: IsoDate

    @model_validator(mode="after")
    def validate_order(self) -> Self:
        """十分な履歴を取れるよう校正終了日を開始日より後に固定する"""
        if self.delivery_start >= self.calibration_end:
            raise ValueError("Path-risk dates must be strictly increasing.")
        return self


class PathExposure(ConfigSection):
    """公開市場価格だけで定義できる一様な購入量を表す"""

    name: Literal["next_day_flat_purchase"]
    mwh_per_interval: PositiveFloat


class PathBacktestWindow(ConfigSection):
    """曲線生成モデルを再校正する日数、評価期間、シミュレーション数を表す"""

    calibration_window_days: PositiveInt
    evaluation_start: IsoDate
    evaluation_end: IsoDate
    simulations: PositiveInt

    @model_validator(mode="after")
    def validate_evaluation(self) -> Self:
        """複数日の評価と裾推定に必要な最小標本数を保証する"""
        if self.evaluation_start >= self.evaluation_end:
            raise ValueError("Path backtest evaluation dates must be increasing.")
        if self.calibration_window_days < 30:
            raise ValueError("Path backtest calibration window must be at least 30 days.")
        if self.simulations < 1_000:
            raise ValueError("Path backtest requires at least 1000 paths per origin.")
        return self


class PathMethods(ConfigSection):
    """比較する過程、裾水準、価格境界、乱数条件を表す"""

    processes: list[ProcessName] = Field(min_length=5, max_length=5)
    confidence_levels: list[Probability] = Field(min_length=1)
    simulations: PositiveInt
    random_seed: PositiveInt
    ewma_half_life_days: PositiveFloat
    ewma_initialization_days: PositiveInt
    factor_count: PositiveInt
    price_floor_yen_per_kwh: PositiveFloat
    price_cap_yen_per_kwh: PositiveFloat

    @model_validator(mode="after")
    def validate_methods(self) -> Self:
        """同じ過程の重複と、解釈できない標本数・価格範囲を拒否する"""
        expected = set(PATH_PROCESS_NAMES)
        if set(self.processes) != expected:
            raise ValueError("Path-risk processes must contain the five supported models once.")
        if self.confidence_levels != sorted(set(self.confidence_levels)):
            raise ValueError("confidence_levels must be unique and sorted.")
        # 99%水準のVaR・ESでも裾を複数経路で評価できる最低限の標本数とする
        if self.simulations < 1_000:
            raise ValueError("Path-risk simulation requires at least 1000 paths.")
        if self.price_floor_yen_per_kwh >= self.price_cap_yen_per_kwh:
            raise ValueError("price floor must be below price cap.")
        return self


class PathRiskConfig(ConfigSection):
    """固定した公開DuckDBと価格曲線シナリオ比較の全実行条件をまとめる"""

    analysis_id: Literal["path-risk-v3"]
    database: ConfigPath
    database_fingerprint: Sha256
    target_area: Literal["tokyo"]
    window: PathRiskWindow
    backtest: PathBacktestWindow
    exposure: PathExposure
    methods: PathMethods
    output: OutputConfig

    @model_validator(mode="after")
    def validate_backtest_window(self) -> Self:
        """評価日より前の校正履歴が入力期間内に収まることを確認する"""
        first_calibration_date = self.backtest.evaluation_start - timedelta(
            days=self.backtest.calibration_window_days
        )
        if first_calibration_date < self.window.delivery_start:
            raise ValueError("Path backtest calibration history starts before delivery_start.")
        if self.backtest.evaluation_end > self.window.calibration_end:
            raise ValueError("Path backtest evaluation ends after the available price history.")
        if self.methods.ewma_initialization_days >= self.backtest.calibration_window_days - 1:
            raise ValueError("EWMA initialization must fit inside every calibration window.")
        if self.methods.factor_count > min(48, self.backtest.calibration_window_days - 2):
            raise ValueError("Factor count exceeds the rank of the shortest calibration window.")
        return self


def load_path_risk_config(path: Path, *, verify_database: bool = True) -> PathRiskConfig:
    """TOMLを厳密に検査し、相対パスと公開DuckDBの版を解決する"""
    config_path, config = load_toml_model(path, PathRiskConfig, label="path-risk")
    base = config_path.parent
    # 固定結果が別の同名DBを参照しないよう、パス解決後に内容ハッシュも照合する
    config.database = (base / config.database).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if verify_database:
        verify_database_fingerprint(config.database, config.database_fingerprint, label="Path-risk")
    return config
