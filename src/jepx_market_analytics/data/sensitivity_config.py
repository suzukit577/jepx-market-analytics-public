"""JEPX価格感応度の年度CSVを固定する設定を定義する"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    Sha256,
    load_toml_model,
)


class PriceSensitivityDataConfig(ConfigSection):
    """年度別に固定した価格感応度CSVの読み込み条件を表す"""

    raw_dir: ConfigPath
    file_template: Literal["virtualprice_{fiscal_year}.csv"]
    fiscal_years: list[Annotated[int, Field(ge=2021, le=9998)]] = Field(min_length=1)
    encoding: Literal["cp932"]
    expected_sha256: dict[str, Sha256]
    source_end: IsoDate | None = None

    @model_validator(mode="after")
    def validate_years(self) -> Self:
        """連続年度、年度別ハッシュ、最終年度内の締切日を要求する"""
        expected_years = list(range(self.fiscal_years[0], self.fiscal_years[-1] + 1))
        if self.fiscal_years != expected_years:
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


class PriceSensitivitySourceConfig(ConfigSection):
    """識別子と年度別CSVで固定した価格感応度データの一版を表す"""

    source_id: str
    data: PriceSensitivityDataConfig


def load_price_sensitivity_source_config(path: Path) -> PriceSensitivitySourceConfig:
    """価格感応度設定を厳密に読み、相対パスを設定位置から解決する"""
    config_path, config = load_toml_model(
        path,
        PriceSensitivitySourceConfig,
        label="price-sensitivity source",
        select=lambda raw: {"source_id": raw.get("source_id"), "data": raw.get("data")},
    )
    config.data.raw_dir = (config_path.parent / config.data.raw_dir).resolve()
    return config
