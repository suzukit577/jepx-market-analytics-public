"""目的別公開データアーカイブの取得期間と保存先を検証する"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    PositiveFloat,
    load_toml_model,
)

EXPECTED_OCCTO_AREA_CODES = [f"{value:02d}" for value in range(1, 11)]
EXPECTED_OCCTO_INTERCONNECTOR_CODES = [
    "01",
    "02",
    "03",
    "04",
    "05",
    "06",
    "07",
    "08",
    "09",
    "10",
    "11",
    "14",
    "15",
]


class JepxArchiveConfig(ConfigSection):
    """JEPX年度系列と日別入札カーブの固定範囲を表す"""

    snapshot_date: IsoDate
    annual_end_fiscal_year: int = Field(ge=2021, le=9998)
    daily_start: IsoDate
    daily_end: IsoDate
    raw_dir: ConfigPath
    request_delay_seconds: PositiveFloat

    @model_validator(mode="after")
    def validate_window(self) -> Self:
        """入札カーブの公式公開開始日以降の閉区間だけを受理する"""
        if self.daily_start < date(2022, 6, 1):
            raise ValueError("JEPX bid curves are available from 2022-06-01.")
        if self.daily_start > self.daily_end:
            raise ValueError("JEPX daily archive dates must be ordered.")
        if self.daily_end > self.snapshot_date:
            raise ValueError("JEPX daily archive cannot extend beyond its snapshot date.")
        if self.request_delay_seconds < 1.0:
            raise ValueError("JEPX requests require at least one second delay.")
        return self


class OcctoArchiveConfig(ConfigSection):
    """OCCTO事前情報と系統制約の固定範囲を表す"""

    start_date: IsoDate
    end_date: IsoDate
    raw_dir: ConfigPath
    area_codes: list[str]
    interconnector_codes: list[str]

    @model_validator(mode="after")
    def validate_window(self) -> Self:
        """空でない選択と昇順の閉区間だけを受理する"""
        if self.start_date > self.end_date:
            raise ValueError("OCCTO archive dates must be ordered.")
        if self.area_codes != EXPECTED_OCCTO_AREA_CODES:
            raise ValueError("OCCTO archive must include all 10 sorted area codes.")
        if self.interconnector_codes != EXPECTED_OCCTO_INTERCONNECTOR_CODES:
            raise ValueError("OCCTO archive must include all 13 sorted interconnector codes.")
        return self


class JmaForecastArchiveConfig(ConfigSection):
    """気象庁の発表時刻付き予報スナップショット保存先を表す"""

    raw_dir: ConfigPath
    request_delay_seconds: PositiveFloat

    @model_validator(mode="after")
    def validate_delay(self) -> Self:
        """提供元へ連続要求を送らない取得間隔だけを受理する"""
        if self.request_delay_seconds < 1.0:
            raise ValueError("JMA forecast requests require at least one second delay.")
        return self


class JmaObservationArchiveConfig(ConfigSection):
    """10エリア代表地点の気象観測取得範囲と保存先を表す"""

    start_date: IsoDate
    end_date: IsoDate
    raw_dir: ConfigPath

    @model_validator(mode="after")
    def validate_window(self) -> Self:
        """昇順の閉区間だけを受理する"""
        if self.start_date > self.end_date:
            raise ValueError("JMA observation dates must be ordered.")
        return self


class PublicArchiveConfig(ConfigSection):
    """4つの分析目的に必要な公開データ取得条件をまとめる"""

    archive_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]+$")
    jepx: JepxArchiveConfig
    occto: OcctoArchiveConfig
    jma_observation: JmaObservationArchiveConfig
    jma_forecast: JmaForecastArchiveConfig


def load_public_archive_config(path: Path) -> PublicArchiveConfig:
    """TOMLを厳密に検査し、保存先を設定ファイル基準で解決する"""
    config_path, config = load_toml_model(path, PublicArchiveConfig, label="public archive")
    base = config_path.parent
    config.jepx.raw_dir = (base / config.jepx.raw_dir).resolve()
    config.occto.raw_dir = (base / config.occto.raw_dir).resolve()
    config.jma_observation.raw_dir = (base / config.jma_observation.raw_dir).resolve()
    config.jma_forecast.raw_dir = (base / config.jma_forecast.raw_dir).resolve()
    return config
