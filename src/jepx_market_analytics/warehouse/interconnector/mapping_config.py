"""Validate and load mappings between interconnector codes and JEPX areas."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.core.config import ConfigSection, load_toml_model

_EXPECTED_CODES = {f"{code:02d}" for code in range(1, 12)} | {"14", "15"}


class InterconnectorBoundary(ConfigSection):
    """Represent both sides of the forward direction for an interconnector or fence."""

    code: str
    label: str
    kind: Literal["interconnector", "fence"]
    forward_source_areas: tuple[str, ...]
    forward_sink_areas: tuple[str, ...]

    @model_validator(mode="before")
    @classmethod
    def normalize_area_lists(cls, data: object) -> object:
        """Normalize TOML arrays to strictly typed tuples."""
        if isinstance(data, dict):
            normalized = dict(data)
            for key in ("forward_source_areas", "forward_sink_areas"):
                if isinstance(normalized.get(key), list):
                    normalized[key] = tuple(normalized[key])
            return normalized
        return data

    @model_validator(mode="after")
    def validate_areas(self) -> Self:
        """Reject unknown or duplicate areas and areas on both sides."""
        source = set(self.forward_source_areas)
        sink = set(self.forward_sink_areas)
        # Require two nonempty disjoint sides for an unambiguous forward sign.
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
    """Define directions for all interconnectors and fences in scope."""

    schema_version: Literal[1]
    boundaries: tuple[InterconnectorBoundary, ...]

    @model_validator(mode="before")
    @classmethod
    def normalize_boundaries(cls, data: object) -> object:
        """Normalize TOML table arrays to strictly typed tuples."""
        if isinstance(data, dict) and isinstance(data.get("boundaries"), list):
            normalized = dict(data)
            normalized["boundaries"] = tuple(normalized["boundaries"])
            return normalized
        return data

    @model_validator(mode="after")
    def validate_codes(self) -> Self:
        """Require all 13 public codes without duplicates."""
        codes = [boundary.code for boundary in self.boundaries]
        if len(codes) != len(set(codes)):
            raise ValueError("Boundary codes must be unique.")
        # Require every public boundary in the configuration to avoid silently dropping unknown
        # codes.
        if set(codes) != _EXPECTED_CODES:
            raise ValueError("Boundary mapping must contain the supported 13 codes.")
        return self


def load_interconnector_mapping_config(path: Path) -> InterconnectorMappingConfig:
    """Strictly validate and return TOML direction definitions."""
    return load_toml_model(path, InterconnectorMappingConfig, label="interconnector mapping")[1]
