"""各設定で共通して使う値の変換と検証規則を定義する"""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError

from jepx_market_analytics.core.database_fingerprint import database_content_fingerprint


def _parse_date(value: object) -> object:
    """設定上許可する唯一の日付文字列表現を解析する"""
    if isinstance(value, str):
        return date.fromisoformat(value)
    return value


def _parse_datetime(value: object) -> object:
    """明示されたUTCオフセットを保ったままISO形式の時刻を解析する"""
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value


def _parse_path(value: object) -> object:
    """プログラムから渡されたPathを保ち、空でない設定パスを変換する"""
    if isinstance(value, str):
        if not value.strip():
            raise ValueError("Path must not be empty.")
        return Path(value)
    return value


# TOMLの日付、時刻、パスだけを明示的に変換し、他の暗黙変換は厳密検証で拒否する
IsoDate = Annotated[date, BeforeValidator(_parse_date)]
IsoDatetime = Annotated[datetime, BeforeValidator(_parse_datetime)]
ConfigPath = Annotated[Path, BeforeValidator(_parse_path)]
PositiveInt = Annotated[int, Field(gt=0)]
PositiveFloat = Annotated[float, Field(gt=0)]
Probability = Annotated[float, Field(gt=0.0, lt=1.0)]
Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class ConfigError(ValueError):
    """設定を読めない、または対応する契約に違反していることを表す"""


class ConfigSection(BaseModel):
    """未知の項目、暗黙の型変換、非有限数を拒否する"""

    # タイプミスを別の既定値として受理すると設定ミスを隠すため、必ず検証エラーにする
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class OutputConfig(ConfigSection):
    """Git管理外で再生成可能な実行成果物のローカル保存先を表す"""

    run_dir: ConfigPath


def load_toml_model[ConfigModel: ConfigSection](
    path: Path,
    model: type[ConfigModel],
    *,
    label: str,
    select: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> tuple[Path, ConfigModel]:
    """TOML読込とPydanticエラー整形を全設定ローダーで共有する"""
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
    """DuckDBの存在と論理内容を同じ規則で検証する"""
    if not path.is_file():
        raise ConfigError(f"{label} database does not exist: {path.name}.")
    # ファイルの取得時刻ではなく論理内容を比べ、別環境での再構築も同じ版として扱う
    if database_content_fingerprint(path) != expected:
        raise ConfigError(f"Content fingerprint mismatch for {label} database {path.name}.")
