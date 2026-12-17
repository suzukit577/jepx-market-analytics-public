"""外部データの取得版を指定する設定を、分析処理から独立して読み込む"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    IsoDatetime,
    Sha256,
    load_toml_model,
)


class JepxDataConfig(ConfigSection):
    """年度別に固定したJEPXスポット市場CSVの読み込み条件を表す"""

    raw_dir: ConfigPath
    file_template: Literal["spot_summary_{fiscal_year}.csv"]
    fiscal_years: list[Annotated[int, Field(ge=2005, le=9998)]] = Field(min_length=1)
    encoding: Literal["cp932"]
    expected_sha256: dict[str, Sha256]
    source_end: IsoDate | None = None

    @model_validator(mode="after")
    def validate_years(self) -> Self:
        """連続する年度範囲、正しいハッシュ、明示した途中年度末を要求する"""
        if self.fiscal_years != list(range(self.fiscal_years[0], self.fiscal_years[-1] + 1)):
            raise ValueError("fiscal_years must be ordered, unique, and consecutive.")
        if set(self.expected_sha256) != {str(year) for year in self.fiscal_years}:
            raise ValueError("expected_sha256 must cover exactly the configured fiscal_years.")
        if self.source_end is not None and not (
            date(self.fiscal_years[-1], 4, 1)
            <= self.source_end
            <= date(self.fiscal_years[-1] + 1, 3, 31)
        ):
            raise ValueError("source_end must lie inside the last configured fiscal year.")
        return self


class JepxSourceConfig(ConfigSection):
    """識別子と年度別CSVで固定したJEPXデータの一版を表す"""

    source_id: str
    data: JepxDataConfig


class HjksSnapshotConfig(ConfigSection):
    """発電停止CSVの固定版と、実際に取得した時刻を表す"""

    raw_file: ConfigPath
    expected_sha256: Sha256
    downloaded_at: IsoDatetime

    @model_validator(mode="after")
    def validate_timestamp(self) -> Self:
        """取得時刻を一意に特定するため、UTCオフセットを要求する"""
        if self.downloaded_at.utcoffset() is None:
            raise ValueError("downloaded_at must include a UTC offset.")
        return self


class AreaEnergySourceConfig(ConfigSection):
    """利用権限を別途確認したエリア需給ZIPのローカル入力契約を表す"""

    source_id: str
    provider: str = Field(min_length=1)
    dataset: str = Field(min_length=1)
    area_id: Literal["tokyo"]
    year_month: Annotated[str, Field(pattern=r"^[0-9]{6}$")]
    raw_file: ConfigPath
    expected_sha256: Sha256
    encoding: Literal["cp932"]

    @model_validator(mode="after")
    def validate_period(self) -> Self:
        """URLを作る前に、実在する年月と対応するファイル名を要求する"""
        try:
            datetime.strptime(self.year_month, "%Y%m")
        except ValueError as exc:
            raise ValueError("year_month must be a valid YYYYMM value.") from exc
        expected_name = f"AREA_{self.year_month}.zip"
        if self.raw_file.name != expected_name:
            raise ValueError(f"raw_file must end with {expected_name}.")
        return self


def load_jepx_source_config(path: Path) -> JepxSourceConfig:
    """JEPXの入力設定を読み、設定ファイル基準で相対パスを解決する"""
    config_path, config = load_toml_model(
        path,
        JepxSourceConfig,
        label="JEPX source",
        select=lambda raw: {"source_id": raw.get("source_id"), "data": raw.get("data")},
    )
    # 元データの場所は、設定ファイルと一緒に移動しても意味が変わらないように解決する
    config.data.raw_dir = (config_path.parent / config.data.raw_dir).resolve()
    return config


def load_area_energy_source_config(path: Path) -> AreaEnergySourceConfig:
    """ローカル限定のエリア需給入力を厳密に読み、相対パスを解決する"""
    config_path, config = load_toml_model(path, AreaEnergySourceConfig, label="area-energy source")
    config.raw_file = (config_path.parent / config.raw_file).resolve()
    return config
