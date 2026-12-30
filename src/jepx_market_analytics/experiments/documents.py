"""Read configuration and environment snapshots as typed parameters."""

from __future__ import annotations

import json
import math
import re
import tomllib
from collections.abc import Mapping, Sequence
from datetime import date, datetime, time
from pathlib import Path
from typing import cast

from jepx_market_analytics.experiments.contracts import ParameterRecord

type Document = Mapping[str, object]
MAX_STRUCTURED_ARTIFACT_BYTES = 16 * 1024 * 1024
WINDOWS_ABSOLUTE_PATH = re.compile(r"^[A-Za-z]:[\\/]")
SENSITIVE_PARAMETER_NAME = re.compile(
    r"(?:^|[._-])"
    r"(?:password|passwd|secret|token|api[_-]?(?:key|token)|access[_-]?(?:key|token)|"
    r"client[_-]?secret|private[_-]?key|credential|authorization)"
    r"(?:$|[._-])",
    re.IGNORECASE,
)


def _reject_nonstandard_json_constant(value: str) -> None:
    """Reject NaN and infinity to avoid incomparable DuckDB values."""
    raise ValueError(f"Non-standard JSON constant is not supported: {value}")


def read_bounded_text(path: Path) -> str:
    """Bound reads of structured artifacts and avoid unpacking unknown large files."""
    if path.stat().st_size > MAX_STRUCTURED_ARTIFACT_BYTES:
        raise ValueError(f"Structured artifact exceeds {MAX_STRUCTURED_ARTIFACT_BYTES} bytes")
    return path.read_text(encoding="utf-8")


def load_json_document(path: Path) -> Document:
    """Read a JSON object with finite numbers only."""
    value = json.loads(
        read_bounded_text(path),
        parse_constant=_reject_nonstandard_json_constant,
    )
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise ValueError("JSON artifact must contain an object")
    return cast(dict[str, object], value)


def load_toml_document(path: Path) -> Document:
    """Read a configuration artifact as a TOML object."""
    return cast(dict[str, object], tomllib.loads(read_bounded_text(path)))


def is_absolute_local_path(value: str) -> bool:
    """Recognize machine-specific POSIX, Windows and home-relative paths."""
    return (
        Path(value).is_absolute()
        or WINDOWS_ABSOLUTE_PATH.match(value) is not None
        or value.startswith(("~/", "~\\", "file://"))
    )


def is_sensitive_parameter_name(value: str) -> bool:
    """Identify credential field names to avoid copying values into the search database."""
    return SENSITIVE_PARAMETER_NAME.search(value) is not None


def _contains_absolute_local_path(value: object) -> bool:
    """Inspect nested arrays and objects for paths that serialization might obscure."""
    if isinstance(value, str):
        return is_absolute_local_path(value)
    if isinstance(value, Mapping):
        return any(_contains_absolute_local_path(item) for item in value.values())
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return any(_contains_absolute_local_path(item) for item in value)
    return False


def flatten_document(document: Document, prefix: str = "") -> dict[str, object]:
    """Flatten nested objects into meaningful dotted names."""
    flattened: dict[str, object] = {}
    for key, value in sorted(document.items()):
        name = f"{prefix}.{key}" if prefix else key
        if isinstance(value, Mapping):
            flattened.update(flatten_document(cast(Mapping[str, object], value), name))
        else:
            flattened[name] = value
    return flattened


def _json_compatible(value: object) -> object:
    """Serialize TOML dates deterministically as JSON."""
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(key): _json_compatible(item) for key, item in sorted(value.items())}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [_json_compatible(item) for item in value]
    return value


def _parameter_value(value: object) -> tuple[str, str | None, float | None, bool | None]:
    """Distribute values among columns that preserve their types."""
    if isinstance(value, bool):
        return "boolean", None, None, value
    if isinstance(value, int):
        return "integer", None, float(value), None
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Parameter numbers must be finite")
        return "float", None, value, None
    if isinstance(value, (date, datetime, time)):
        return type(value).__name__, value.isoformat(), None, None
    if isinstance(value, str):
        return "string", value, None, None
    if value is None:
        return "null", None, None, None
    encoded = json.dumps(
        _json_compatible(value),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return "json", encoded, None, None


def parameter_records(
    run_id: str,
    source_artifact: str,
    document: Document,
) -> tuple[ParameterRecord, ...]:
    """Convert configuration or environment objects into typed rows excluding absolute paths."""
    records: list[ParameterRecord] = []
    for name, value in flatten_document(document).items():
        if is_sensitive_parameter_name(name) or _contains_absolute_local_path(value):
            continue
        value_type, value_text, value_number, value_boolean = _parameter_value(value)
        records.append(
            ParameterRecord(
                run_id,
                source_artifact,
                name,
                value_type,
                value_text,
                value_number,
                value_boolean,
            )
        )
    return tuple(records)
