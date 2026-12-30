"""Write run artifacts and record the execution environment without machine-specific details."""

from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import json
import platform
import shutil
import subprocess  # nosec B404
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, fields, is_dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, cast
from uuid import uuid4


def _json_default(value: object) -> str:
    """Convert dates and times to JSON-compatible strings."""
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(f"Unsupported JSON value: {type(value).__name__}")


def write_json(path: Path, value: object, *, compact: bool = False) -> None:
    """Write deterministic JSON and reject nonfinite numbers."""
    formatting = {"separators": (",", ":")} if compact else {"indent": 2}
    path.write_text(
        json.dumps(
            value,
            ensure_ascii=False,
            default=_json_default,
            allow_nan=False,
            **formatting,
        )
        + "\n",
        encoding="utf-8",
    )


def write_rows(path: Path, rows: Sequence[object]) -> None:
    """Write records of one dataclass type to CSV with ISO dates."""
    if not rows:
        raise ValueError("Artifact rows must not be empty.")
    row_type = type(rows[0])
    if isinstance(rows[0], type) or not is_dataclass(rows[0]):
        raise TypeError("Artifact rows must be dataclass instances.")
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=[field.name for field in fields(rows[0])])
        writer.writeheader()
        for row in rows:
            if type(row) is not row_type or isinstance(row, type) or not is_dataclass(row):
                raise TypeError("Artifact rows must share one dataclass type.")
            # Specify the type after checking because typeshed cannot express this is_dataclass
            # narrowing.
            record = asdict(cast(Any, row))
            writer.writerow(
                {
                    key: value.isoformat() if isinstance(value, date) else value
                    for key, value in record.items()
                }
            )


def sha256_tree(path: Path) -> str:
    """Derive a reproducible directory ID from relative filenames and bytes."""
    digest = hashlib.sha256()
    files = sorted(item for item in path.rglob("*") if item.is_file())
    if not files:
        raise ValueError(f"Cannot hash empty artifact directory {path.name}.")
    for item in files:
        # Hash filenames as well as contents to distinguish different directory layouts.
        digest.update(item.relative_to(path).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(item.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def sha256_file(path: Path) -> str:
    """Compute SHA-256 incrementally for large artifacts."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def artifact_hashes(output: Path) -> dict[str, str]:
    """Map immediate child artifacts except run.json to filenames and SHA-256 digests."""
    return {
        path.name: sha256_file(path)
        for path in sorted(output.iterdir())
        if path.is_file() and path.name != "run.json"
    }


@dataclass(frozen=True)
class ArtifactRun:
    """Represent an analysis or build run with a fixed start time and destination."""

    run_id: str
    output: Path
    started_at: datetime

    def capture_provenance(
        self,
        config_path: Path,
        extra_configs: Mapping[str, Path] | None = None,
    ) -> dict[str, str]:
        """
        Save the configuration, dependency lock and environment under consistent names and return
        SHA-256 digests.
        """
        resolved_config = config_path.resolve()
        if not resolved_config.is_file():
            raise ValueError(f"Run configuration does not exist: {config_path.name}.")
        repository = repository_root()
        lock = repository / "uv.lock"
        if not lock.is_file():
            # Import the shared configuration exception at runtime to avoid circular imports.
            from jepx_market_analytics.core.config import ConfigError

            raise ConfigError("Repository uv.lock is required for artifact provenance.")

        copied = {"config.toml": resolved_config, **dict(extra_configs or {})}
        hashes: dict[str, str] = {}
        for filename, source in copied.items():
            if Path(filename).name != filename or not filename.endswith(".toml"):
                raise ValueError("Provenance config names must be plain TOML filenames.")
            resolved_source = source.resolve()
            if not resolved_source.is_file():
                raise ValueError(f"Provenance configuration does not exist: {source.name}.")
            shutil.copyfile(resolved_source, self.output / filename)
            metadata_name = Path(filename).stem.replace("-", "_") + "_sha256"
            hashes[metadata_name] = sha256_file(resolved_source)

        shutil.copyfile(lock, self.output / "uv.lock")
        hashes["uv_lock_sha256"] = sha256_file(lock)
        write_json(self.output / "environment.json", environment_snapshot(repository))
        return hashes

    def complete(
        self,
        metadata: Mapping[str, object],
        *,
        completed_at: datetime | None = None,
    ) -> None:
        """Hash all artifacts before writing the completion manifest."""
        reserved = {
            "run_id",
            "started_at",
            "completed_at",
            "duration_seconds",
            "artifact_sha256",
        }
        overlap = reserved & set(metadata)
        if overlap:
            raise ValueError(f"Run metadata contains reserved fields: {sorted(overlap)}")
        finished = completed_at or datetime.now(UTC)
        if finished < self.started_at:
            raise ValueError("Artifact run cannot complete before it starts.")
        write_json(
            self.output / "run.json",
            {
                "run_id": self.run_id,
                **metadata,
                "started_at": self.started_at.isoformat(),
                "completed_at": finished.isoformat(),
                "duration_seconds": (finished - self.started_at).total_seconds(),
                "artifact_sha256": artifact_hashes(self.output),
            },
        )


def begin_artifact_run(
    run_dir: Path,
    identifier: str,
    *,
    started_at: datetime | None = None,
) -> ArtifactRun:
    """Allocate a unique run ID and create its artifact directory."""
    if not identifier.strip():
        raise ValueError("Artifact run identifier must not be empty.")
    started = started_at or datetime.now(UTC)
    run_id = f"{identifier}-{started:%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}"
    output = run_dir / run_id
    output.mkdir(parents=True, exist_ok=False)
    return ArtifactRun(run_id, output, started)


def repository_root(start: Path | None = None) -> Path:
    """
    Locate the Git working tree containing `pyproject.toml` without relying on machine-specific
    paths.
    """
    origin = (start or Path(__file__)).resolve()
    directory = origin if origin.is_dir() else origin.parent
    for candidate in (directory, *directory.parents):
        if (candidate / "pyproject.toml").is_file() and (candidate / ".git").exists():
            return candidate
    raise ValueError("Cannot locate the repository root for artifact provenance.")


def code_reference(repository: Path | None = None) -> dict[str, str | bool | None]:
    """Return the current Git commit and the working tree's modification status."""
    try:
        root = (repository or repository_root()).resolve()
        commit = subprocess.run(  # nosec B603 # Only fixed Git arguments are executed.
            ("git", "-C", str(root), "rev-parse", "HEAD"),
            check=False,
            capture_output=True,
            text=True,
        )
        status = subprocess.run(  # nosec B603 # Only fixed Git arguments are executed.
            ("git", "-C", str(root), "status", "--porcelain", "--untracked-files=normal"),
            check=False,
            capture_output=True,
            text=True,
        )
    except (OSError, ValueError):
        return {"git_commit": None, "git_dirty": None}
    if commit.returncode != 0 or status.returncode != 0:
        return {"git_commit": None, "git_dirty": None}
    revision = commit.stdout.strip()
    if len(revision) != 40 or any(character not in "0123456789abcdef" for character in revision):
        return {"git_commit": None, "git_dirty": None}
    return {"git_commit": revision, "git_dirty": bool(status.stdout.strip())}


def environment_snapshot(repository: Path | None = None) -> dict[str, object]:
    """Record required packages and input hashes without personal paths."""
    distributions = (
        "jepx-market-analytics",
        "duckdb",
        "gudhi",
        "lightgbm",
        "numpy",
        "pydantic",
        "ripser",
        "scikit-learn",
        "torch",
    )
    package_root = Path(__file__).parents[1]
    sources = {
        f"jepx_market_analytics/{path.relative_to(package_root).as_posix()}": hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for path in sorted(package_root.rglob("*.py"))
        if "__pycache__" not in path.parts
    }
    return {
        "python": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
        "packages": {name: importlib.metadata.version(name) for name in distributions},
        "package_source_sha256": sources,
        **code_reference(repository),
    }
