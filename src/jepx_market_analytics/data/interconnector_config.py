"""OCCTO連系線潮流実績の月次固定版を定義する"""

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

InterconnectorCode = Annotated[str, Field(pattern=r"^(0[1-9]|1[0145])$")]


def month_keys(start: date, end: date) -> tuple[str, ...]:
    """両端を含む期間に現れる暦月を昇順で返す"""
    keys: list[str] = []
    current = start.replace(day=1)
    while current <= end:
        keys.append(current.strftime("%Y-%m"))
        current = (
            date(current.year + 1, 1, 1)
            if current.month == 12
            else date(current.year, current.month + 1, 1)
        )
    return tuple(keys)


class InterconnectorDataConfig(ConfigSection):
    """月単位で固定するOCCTO連系線潮流実績の取得条件を表す"""

    raw_dir: ConfigPath
    file_template: Literal["interconnector_flow_{year_month}.csv"]
    start_date: IsoDate
    end_date: IsoDate
    encoding: Literal["cp932"]
    interconnector_codes: list[InterconnectorCode] = Field(min_length=1, max_length=13)
    request_delay_seconds: Annotated[float, Field(ge=1.0, le=60.0)]
    expected_sha256: dict[str, Sha256]

    @model_validator(mode="after")
    def validate_snapshot(self) -> Self:
        """閉じた期間、重複しない連系線、月別ハッシュを要求する"""
        if self.start_date > self.end_date:
            raise ValueError("start_date must not follow end_date.")
        if len(set(self.interconnector_codes)) != len(self.interconnector_codes):
            raise ValueError("interconnector_codes must be unique.")
        expected_months = set(month_keys(self.start_date, self.end_date))
        if set(self.expected_sha256) != expected_months:
            raise ValueError("expected_sha256 must cover exactly the configured calendar months.")
        # 一括画面の15万件上限を月分割だけで超えない設定に固定する
        if 31 * 288 * len(self.interconnector_codes) > 150_000:
            raise ValueError("A monthly request can exceed the OCCTO 150000-row limit.")
        return self

    def filename(self, month: str) -> str:
        """設定した月に対応する端末非依存の保存名を返す"""
        return self.file_template.format(year_month=month.replace("-", ""))


class InterconnectorSourceConfig(ConfigSection):
    """識別子と月別CSVで固定したOCCTO入力版を表す"""

    source_id: str
    data: InterconnectorDataConfig


def load_interconnector_source_config(path: Path) -> InterconnectorSourceConfig:
    """OCCTO入力設定を厳密に読み、相対パスを設定位置から解決する"""
    config_path, config = load_toml_model(
        path, InterconnectorSourceConfig, label="interconnector source"
    )
    config.data.raw_dir = (config_path.parent / config.data.raw_dir).resolve()
    return config
