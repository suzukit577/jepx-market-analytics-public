"""Define pinned monthly OCCTO interconnector flow snapshots."""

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
    """List calendar months in ascending order including both endpoints."""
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
    """Define how to retrieve and pin monthly OCCTO flows."""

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
        """Require a bounded period, unique interconnectors and monthly hashes."""
        if self.start_date > self.end_date:
            raise ValueError("start_date must not follow end_date.")
        if len(set(self.interconnector_codes)) != len(self.interconnector_codes):
            raise ValueError("interconnector_codes must be unique.")
        expected_months = set(month_keys(self.start_date, self.end_date))
        if set(self.expected_sha256) != expected_months:
            raise ValueError("expected_sha256 must cover exactly the configured calendar months.")
        # Limit the scope so monthly downloads fit the bulk export cap of 150,000 rows.
        if 31 * 288 * len(self.interconnector_codes) > 150_000:
            raise ValueError("A monthly request can exceed the OCCTO 150000-row limit.")
        return self

    def filename(self, month: str) -> str:
        """Return a portable filename for the configured month."""
        return self.file_template.format(year_month=month.replace("-", ""))


class InterconnectorSourceConfig(ConfigSection):
    """Identify an OCCTO snapshot by ID and monthly CSVs."""

    source_id: str
    data: InterconnectorDataConfig


def load_interconnector_source_config(path: Path) -> InterconnectorSourceConfig:
    """Validate OCCTO settings and resolve relative paths from the configuration file."""
    config_path, config = load_toml_model(
        path, InterconnectorSourceConfig, label="interconnector source"
    )
    config.data.raw_dir = (config_path.parent / config.data.raw_dir).resolve()
    return config
