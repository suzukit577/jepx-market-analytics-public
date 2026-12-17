"""公開ファンダメンタルズの取得期間、対象、保存先を検証する"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    PositiveFloat,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)


class FundamentalsWindow(ConfigSection):
    """公開データを取得して市場価格へ結合する閉区間を表す"""

    delivery_start: IsoDate
    delivery_end: IsoDate

    @model_validator(mode="after")
    def validate_order(self) -> Self:
        """開始日より後の終了日だけを受理する"""
        if self.delivery_start >= self.delivery_end:
            raise ValueError("Fundamentals dates must be strictly increasing.")
        return self


class DemandSource(ConfigSection):
    """OCCTO時間需要の対象エリアとRaw保存先を表す"""

    area_codes: list[Literal["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]]
    raw_dir: ConfigPath


class GenerationSource(ConfigSection):
    """OCCTOユニット発電実績の対象エリア、燃種、Raw保存先を表す"""

    area_codes: list[Literal["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]]
    fuel_codes: list[Literal["01", "02", "03", "04", "05", "06", "07", "08", "09"]]
    raw_dir: ConfigPath
    request_delay_seconds: PositiveFloat


class WeatherSource(ConfigSection):
    """JMA観測地点とRaw保存先を表す"""

    station_id: Literal["s47662"]
    area_id: Literal["tokyo"]
    raw_dir: ConfigPath


class FuelImportSource(ConfigSection):
    """財務省概況品別輸入表の対象年とRaw保存先を表す"""

    years: list[int]
    raw_dir: ConfigPath

    @model_validator(mode="after")
    def validate_years(self) -> Self:
        """重複のない昇順年だけを受理する"""
        if self.years != sorted(set(self.years)) or not self.years:
            raise ValueError("Fuel import years must be nonempty, unique, and sorted.")
        return self


class FundamentalsOutput(OutputConfig):
    """版管理runと日常参照用の拡張DuckDBの保存先を表す"""

    warehouse_dir: ConfigPath


class FundamentalsConfig(ConfigSection):
    """公開市場DBへ4つのファンダメンタルズを加える実行条件をまとめる"""

    analysis_id: Literal["market-fundamentals-v1"]
    base_database: ConfigPath
    base_database_fingerprint: Sha256
    window: FundamentalsWindow
    demand: DemandSource
    generation: GenerationSource
    weather: WeatherSource
    fuel_import: FuelImportSource
    output: FundamentalsOutput


def load_fundamentals_config(path: Path, *, verify_database: bool = True) -> FundamentalsConfig:
    """TOMLを厳密に検査し、すべての相対パスを設定位置から解決する"""
    config_path, config = load_toml_model(path, FundamentalsConfig, label="fundamentals")
    # Raw、基準DB、成果物の全パスで同じ基準を使い、実行場所による入力差をなくす
    base = config_path.parent
    for field in ("base_database",):
        setattr(config, field, (base / getattr(config, field)).resolve())
    for source_config in (config.demand, config.generation, config.weather, config.fuel_import):
        source_config.raw_dir = (base / source_config.raw_dir).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    config.output.warehouse_dir = (base / config.output.warehouse_dir).resolve()
    if verify_database:
        verify_database_fingerprint(
            config.base_database,
            config.base_database_fingerprint,
            label="Base market",
        )
    return config
