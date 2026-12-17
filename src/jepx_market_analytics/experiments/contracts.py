"""実験台帳の行粒度と、走査・比較で共有する不変条件を定義する"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


class RunStatus(StrEnum):
    """manifestと成果物の整合性から判定したrunの状態"""

    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    CORRUPT = "corrupt"


@dataclass(frozen=True)
class ExperimentRun:
    """台帳で1行となる分析またはwarehouse構築run"""

    run_id: str
    run_type: str
    relative_path: str
    status: RunStatus
    status_detail: str | None
    started_at: datetime | None
    completed_at: datetime | None
    duration_seconds: float | None
    input_database_fingerprint: str | None
    config_sha256: str | None
    source_digest: str | None
    git_commit: str | None
    git_dirty: bool | None
    random_seed: int | None
    period_start: date | None
    period_end: date | None
    manifest_sha256: str | None


@dataclass(frozen=True)
class ArtifactRecord:
    """runに属する1ファイルと、manifestが宣言した完全性情報"""

    run_id: str
    relative_path: str
    format_name: str
    size_bytes: int
    sha256: str | None
    declared_sha256: str | None
    hash_verified: bool | None


@dataclass(frozen=True)
class ParameterRecord:
    """設定または環境snapshotから得た1つの型付きパラメーター"""

    run_id: str
    source_artifact: str
    parameter_name: str
    value_type: str
    value_text: str | None
    value_number: float | None
    value_boolean: bool | None


@dataclass(frozen=True)
class MetricRecord:
    """summaryまたはmetrics CSVにある1つの有限な数値指標"""

    run_id: str
    source_artifact: str
    observation_index: int
    metric_name: str
    dimensions_json: str
    metric_value: float


@dataclass(frozen=True)
class IndexedRun:
    """1つのrunから読み取った、永続化前の正規化済みレコード群"""

    run: ExperimentRun
    artifacts: tuple[ArtifactRecord, ...]
    parameters: tuple[ParameterRecord, ...]
    metrics: tuple[MetricRecord, ...]


@dataclass(frozen=True)
class RegistryIndexSummary:
    """1回の台帳再構築で登録したrunと状態別件数"""

    runs: int
    artifacts: int
    parameters: int
    metrics: int
    complete_runs: int
    incomplete_runs: int
    corrupt_runs: int


@dataclass(frozen=True)
class MetricComparison:
    """同じ出所・次元・指標を持つ2つのrunの差"""

    left_run_id: str
    right_run_id: str
    source_artifact: str
    metric_name: str
    dimensions_json: str
    left_value: float
    right_value: float
    difference: float
    relative_difference: float | None
