"""Define experiment record granularity and invariants for scanning and comparison."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


class RunStatus(StrEnum):
    """Classify a run by consistency between its manifest and artifacts."""

    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    CORRUPT = "corrupt"


@dataclass(frozen=True)
class ExperimentRun:
    """Represent one analysis or warehouse build in the index."""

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
    """Associate a run file with integrity information declared by its manifest."""

    run_id: str
    relative_path: str
    format_name: str
    size_bytes: int
    sha256: str | None
    declared_sha256: str | None
    hash_verified: bool | None


@dataclass(frozen=True)
class ParameterRecord:
    """Represent one typed parameter from a configuration or environment snapshot."""

    run_id: str
    source_artifact: str
    parameter_name: str
    value_type: str
    value_text: str | None
    value_number: float | None
    value_boolean: bool | None


@dataclass(frozen=True)
class MetricRecord:
    """Represent one finite metric from a summary or metrics CSV."""

    run_id: str
    source_artifact: str
    observation_index: int
    metric_name: str
    dimensions_json: str
    metric_value: float


@dataclass(frozen=True)
class IndexedRun:
    """Group normalized records from one run before storage."""

    run: ExperimentRun
    artifacts: tuple[ArtifactRecord, ...]
    parameters: tuple[ParameterRecord, ...]
    metrics: tuple[MetricRecord, ...]


@dataclass(frozen=True)
class RegistryIndexSummary:
    """Count indexed runs by status for one rebuild."""

    runs: int
    artifacts: int
    parameters: int
    metrics: int
    complete_runs: int
    incomplete_runs: int
    corrupt_runs: int


@dataclass(frozen=True)
class MetricComparison:
    """Compare two runs for one source, dimension set and metric."""

    left_run_id: str
    right_run_id: str
    source_artifact: str
    metric_name: str
    dimensions_json: str
    left_value: float
    right_value: float
    difference: float
    relative_difference: float | None
