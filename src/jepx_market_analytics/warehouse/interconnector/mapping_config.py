"""連系線コードとJEPXエリアの対応を検査して読み込む"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.core.config import ConfigSection, load_toml_model

_EXPECTED_CODES = {f"{code:02d}" for code in range(1, 12)} | {"14", "15"}


class InterconnectorBoundary(ConfigSection):
    """1つの連系線またはフェンスについて順方向の両側を表す"""

    code: str
    label: str
    kind: Literal["interconnector", "fence"]
    forward_source_areas: tuple[str, ...]
    forward_sink_areas: tuple[str, ...]

    @model_validator(mode="before")
    @classmethod
    def normalize_area_lists(cls, data: object) -> object:
        """TOML配列を厳密なタプル型へ正規化する"""
        if isinstance(data, dict):
            normalized = dict(data)
            for key in ("forward_source_areas", "forward_sink_areas"):
                if isinstance(normalized.get(key), list):
                    normalized[key] = tuple(normalized[key])
            return normalized
        return data

    @model_validator(mode="after")
    def validate_areas(self) -> Self:
        """未知・重複・両側にまたがるエリアを拒否する"""
        source = set(self.forward_source_areas)
        sink = set(self.forward_sink_areas)
        # 順方向の符号を一意にするには、境界の両側が空でなく互いに素である必要がある
        if not source or not sink:
            raise ValueError("Both sides of a boundary must contain an area.")
        if len(source) != len(self.forward_source_areas) or len(sink) != len(
            self.forward_sink_areas
        ):
            raise ValueError("Areas must be unique within each boundary side.")
        if source & sink:
            raise ValueError("Boundary sides must be disjoint.")
        if not source | sink <= set(AREA_IDS):
            raise ValueError("Boundary contains an unknown JEPX area.")
        return self


class InterconnectorMappingConfig(ConfigSection):
    """分析対象とする全連系線・フェンスの方向定義を表す"""

    schema_version: Literal[1]
    boundaries: tuple[InterconnectorBoundary, ...]

    @model_validator(mode="before")
    @classmethod
    def normalize_boundaries(cls, data: object) -> object:
        """TOMLのテーブル配列を厳密なタプル型へ正規化する"""
        if isinstance(data, dict) and isinstance(data.get("boundaries"), list):
            normalized = dict(data)
            normalized["boundaries"] = tuple(normalized["boundaries"])
            return normalized
        return data

    @model_validator(mode="after")
    def validate_codes(self) -> Self:
        """公開データに現れる13コードを重複なく要求する"""
        codes = [boundary.code for boundary in self.boundaries]
        if len(codes) != len(set(codes)):
            raise ValueError("Boundary codes must be unique.")
        # 未定義コードを後段で捨てず、公開データの対象境界を設定で完全に列挙させる
        if set(codes) != _EXPECTED_CODES:
            raise ValueError("Boundary mapping must contain the supported 13 codes.")
        return self


def load_interconnector_mapping_config(path: Path) -> InterconnectorMappingConfig:
    """TOMLの方向定義を厳密に検査して返す"""
    return load_toml_model(path, InterconnectorMappingConfig, label="interconnector mapping")[1]
