"""市場ファンダメンタルズEDAの固定DuckDBと対象期間を検証する"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)


class FundamentalsEdaConfig(ConfigSection):
    """公開データだけで市場要因を記述するEDA条件をまとめる"""

    analysis_id: Literal["fundamentals-eda-v1"]
    database: ConfigPath
    database_fingerprint: Sha256
    target_area: Literal["tokyo"]
    delivery_start: IsoDate
    delivery_end: IsoDate
    output: OutputConfig

    @model_validator(mode="after")
    def validate_period(self) -> Self:
        """日次集計を比較できる正の長さの期間だけを受け付ける"""
        if self.delivery_start >= self.delivery_end:
            raise ValueError("delivery_start must precede delivery_end.")
        return self


def load_fundamentals_eda_config(
    path: Path, *, verify_database: bool = True
) -> FundamentalsEdaConfig:
    """TOMLを厳密に読み、相対パスとDuckDBの固定版を検証する"""
    config_path, config = load_toml_model(path, FundamentalsEdaConfig, label="fundamentals EDA")

    base = config_path.parent
    config.database = (base / config.database).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if verify_database:
        verify_database_fingerprint(
            config.database, config.database_fingerprint, label="Fundamentals"
        )
    return config
