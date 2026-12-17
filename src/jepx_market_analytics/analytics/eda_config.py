"""市場EDAの固定DuckDB、対象期間、対象エリアを検証する"""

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


class MarketEdaConfig(ConfigSection):
    """公開市場データに対する探索的分析の再現条件をまとめる"""

    analysis_id: Literal["market-eda-v1"]
    database: ConfigPath
    database_fingerprint: Sha256
    target_area: Literal["tokyo"]
    delivery_start: IsoDate
    delivery_end: IsoDate
    output: OutputConfig

    @model_validator(mode="after")
    def validate_period(self) -> Self:
        """分析開始日が終了日より前にある期間だけを受け付ける"""
        if self.delivery_start >= self.delivery_end:
            raise ValueError("delivery_start must precede delivery_end.")
        return self


def load_market_eda_config(path: Path, *, verify_database: bool = True) -> MarketEdaConfig:
    """TOMLを厳密に読み、相対パスとDuckDBの固定版を検証する"""
    config_path, config = load_toml_model(path, MarketEdaConfig, label="market EDA")

    base = config_path.parent
    config.database = (base / config.database).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if verify_database:
        verify_database_fingerprint(
            config.database, config.database_fingerprint, label="Market EDA"
        )
    return config
