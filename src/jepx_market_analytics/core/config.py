"""Define shared conversions and validation rules for settings."""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError

from jepx_market_analytics.core.database_fingerprint import database_content_fingerprint


def _parse_date(value: object) -> object:
    """Parse the sole date string format allowed in settings."""
    if isinstance(value, str):
        return date.fromisoformat(value)
    return value


def _parse_datetime(value: object) -> object:
    """Parse an ISO timestamp preserving its explicit UTC offset."""
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value


def _parse_path(value: object) -> object:
    """Preserve Path arguments and convert nonempty configuration paths."""
    if isinstance(value, str):
        if not value.strip():
            raise ValueError("Path must not be empty.")
        return Path(value)
    return value


# Convert only TOML dates, times and paths explicitly. Strict validation rejects other coercions.
IsoDate = Annotated[date, BeforeValidator(_parse_date)]
IsoDatetime = Annotated[datetime, BeforeValidator(_parse_datetime)]
ConfigPath = Annotated[Path, BeforeValidator(_parse_path)]
PositiveInt = Annotated[int, Field(gt=0)]
PositiveFloat = Annotated[float, Field(gt=0)]
Probability = Annotated[float, Field(gt=0.0, lt=1.0)]
Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class ConfigError(ValueError):
    """Report unreadable settings or a configuration contract violation."""


class ConfigSection(BaseModel):
    """Reject unknown fields, implicit conversions and nonfinite numbers."""

    # Reject misspelled settings so a fallback cannot hide a typo.
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class OutputConfig(ConfigSection):
    """Identify local storage for reproducible run artifacts outside Git."""

    run_dir: ConfigPath


def load_toml_model[ConfigModel: ConfigSection](
    path: Path,
    model: type[ConfigModel],
    *,
    label: str,
    select: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> tuple[Path, ConfigModel]:
    """Share TOML loading and Pydantic error formatting across loaders."""
    try:
        config_path = path.resolve()
        with config_path.open("rb") as source:
            raw = tomllib.load(source)
        config = model.model_validate(select(raw) if select is not None else raw)
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(part) for part in error['loc']) or 'config'}: {error['msg']}"
            for error in exc.errors(include_url=False, include_input=False)
        )
        raise ConfigError(f"Invalid {label} configuration: {details}") from exc
    except (OSError, ValueError) as exc:
        raise ConfigError(f"Cannot read {label} configuration {path}: {exc}") from exc
    return config_path, config


def verify_database_fingerprint(path: Path, expected: str, *, label: str) -> None:
    """Check DuckDB existence and logical contents consistently."""
    if not path.is_file():
        raise ConfigError(f"{label} database does not exist: {path.name}.")
    # Compare logical contents to recognize equivalent rebuilds across environments regardless of
    # download time.
    if database_content_fingerprint(path) != expected:
        raise ConfigError(f"Content fingerprint mismatch for {label} database {path.name}.")
