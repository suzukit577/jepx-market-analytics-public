"""実行成果物を書き出し、端末固有の情報を除いて実行環境を記録する"""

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
    """日付や時刻をJSONへ保存できる文字列に変換する"""
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(f"Unsupported JSON value: {type(value).__name__}")


def write_json(path: Path, value: object, *, compact: bool = False) -> None:
    """非有限数を拒否し、決定論的なJSONを書き出す"""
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
    """同じ型のデータクラスを、ISO日付を使ったCSVとして書き出す"""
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
            # typeshedはis_dataclassによる型の絞り込みを表現できないため、検査後に型を指定する
            record = asdict(cast(Any, row))
            writer.writerow(
                {
                    key: value.isoformat() if isinstance(value, date) else value
                    for key, value in record.items()
                }
            )


def sha256_tree(path: Path) -> str:
    """相対ファイル名とバイト列から、再現可能なディレクトリ識別子を作る"""
    digest = hashlib.sha256()
    files = sorted(item for item in path.rglob("*") if item.is_file())
    if not files:
        raise ValueError(f"Cannot hash empty artifact directory {path.name}.")
    for item in files:
        # ファイル名もハッシュへ含め、内容が同じでも配置が異なる場合の衝突を防ぐ
        digest.update(item.relative_to(path).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(item.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def sha256_file(path: Path) -> str:
    """大きな成果物もメモリーへ全て載せず、SHA-256を計算する"""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def artifact_hashes(output: Path) -> dict[str, str]:
    """run.jsonを除く直下の成果物を、ファイル名とSHA-256へ対応付ける"""
    return {
        path.name: sha256_file(path)
        for path in sorted(output.iterdir())
        if path.is_file() and path.name != "run.json"
    }


@dataclass(frozen=True)
class ArtifactRun:
    """開始時刻と保存先を固定した、1回の分析または構築runを表す"""

    run_id: str
    output: Path
    started_at: datetime

    def capture_provenance(
        self,
        config_path: Path,
        extra_configs: Mapping[str, Path] | None = None,
    ) -> dict[str, str]:
        """設定、依存lock、実行環境を同じ命名規則で保存しSHA-256を返す"""
        resolved_config = config_path.resolve()
        if not resolved_config.is_file():
            raise ValueError(f"Run configuration does not exist: {config_path.name}.")
        repository = repository_root()
        lock = repository / "uv.lock"
        if not lock.is_file():
            # 循環importを避け、実行時だけ共通の設定例外を参照する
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
        """全成果物をハッシュ化し、最後に完了manifestを書き出す"""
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
    """衝突しないrun IDを発行し、新規成果物ディレクトリを作る"""
    if not identifier.strip():
        raise ValueError("Artifact run identifier must not be empty.")
    started = started_at or datetime.now(UTC)
    run_id = f"{identifier}-{started:%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}"
    output = run_dir / run_id
    output.mkdir(parents=True, exist_ok=False)
    return ArtifactRun(run_id, output, started)


def repository_root(start: Path | None = None) -> Path:
    """`pyproject.toml`を持つGit作業ツリーのrootを端末パスへ依存せず探す"""
    origin = (start or Path(__file__)).resolve()
    directory = origin if origin.is_dir() else origin.parent
    for candidate in (directory, *directory.parents):
        if (candidate / "pyproject.toml").is_file() and (candidate / ".git").exists():
            return candidate
    raise ValueError("Cannot locate the repository root for artifact provenance.")


def code_reference(repository: Path | None = None) -> dict[str, str | bool | None]:
    """現在のGit commitと追跡対象を含む作業ツリーの変更有無を返す"""
    try:
        root = (repository or repository_root()).resolve()
        commit = subprocess.run(  # nosec B603 # 固定したgit引数だけを実行する
            ("git", "-C", str(root), "rev-parse", "HEAD"),
            check=False,
            capture_output=True,
            text=True,
        )
        status = subprocess.run(  # nosec B603 # 固定したgit引数だけを実行する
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
    """個人のパスを除き、実行に必要なパッケージと入力ハッシュを記録する"""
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
