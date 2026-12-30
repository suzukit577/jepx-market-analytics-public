"""Validate local runs and normalize their records for indexing."""

from __future__ import annotations

from pathlib import Path

from jepx_market_analytics.core.artifacts import sha256_file
from jepx_market_analytics.experiments.contracts import ExperimentRun, IndexedRun, RunStatus
from jepx_market_analytics.experiments.documents import (
    Document,
    is_absolute_local_path,
    load_json_document,
)
from jepx_market_analytics.experiments.integrity import (
    artifact_records,
    declared_hashes,
    duration_seconds,
    parse_timestamp,
)
from jepx_market_analytics.experiments.metadata import (
    metadata_boolean,
    metadata_date,
    metadata_integer,
    metadata_sha256,
    metadata_text,
    run_type,
    source_digest,
    status_detail,
    valid_git_commit,
)
from jepx_market_analytics.experiments.run_documents import load_search_documents


def _load_manifest(
    path: Path,
    defects: list[str],
) -> tuple[Document | None, str | None, bool]:
    """Read the manifest and hash without following symlinks and report failures."""
    if path.is_symlink():
        defects.append("run.json is a symbolic link")
        return None, None, True
    if not path.is_file():
        return None, None, False
    manifest_sha256 = sha256_file(path)
    try:
        return load_json_document(path), manifest_sha256, False
    except (OSError, UnicodeError, ValueError) as exc:
        defects.append(f"run.json could not be parsed: {type(exc).__name__}")
        return None, manifest_sha256, True


def _run_status(
    manifest: Document | None,
    completed_at_present: bool,
    manifest_failed: bool,
    hashes_verified: bool,
    defects: list[str],
) -> tuple[RunStatus, str | None]:
    """Prioritize corruption over incompleteness when assigning a recovery status."""
    if manifest_failed or defects:
        return RunStatus.CORRUPT, status_detail(defects)
    if manifest is None:
        return RunStatus.INCOMPLETE, "run.json is missing"
    if not completed_at_present:
        return RunStatus.INCOMPLETE, "run.json has no completed_at"
    if not hashes_verified:
        return RunStatus.INCOMPLETE, "artifact hashes were not verified"
    return RunStatus.COMPLETE, None


def _scan_run(run_directory: Path, *, verify_hashes: bool) -> IndexedRun:
    """Inspect one run and return searchable information even if incomplete."""
    run_id = run_directory.name
    defects: list[str] = []
    manifest, manifest_sha256, manifest_failed = _load_manifest(
        run_directory / "run.json",
        defects,
    )
    expected_hashes = declared_hashes(manifest, defects) if manifest is not None else {}
    if manifest is not None and manifest.get("run_id") != run_id:
        defects.append("run.json run_id does not match its directory")
    artifacts = artifact_records(
        run_id,
        run_directory,
        expected_hashes,
        manifest_exists=manifest is not None,
        verify_hashes=verify_hashes,
        defects=defects,
    )
    configs, summaries, environment, parameters, metrics = load_search_documents(
        run_id,
        run_directory,
        artifacts,
        defects,
    )

    manifest_documents: tuple[Document, ...] = (manifest,) if manifest is not None else ()
    environment_documents: tuple[Document, ...] = (environment,) if environment is not None else ()
    documents = manifest_documents + configs + summaries + environment_documents
    started_at = (
        parse_timestamp(manifest.get("started_at"), "started_at", defects)
        if manifest is not None
        else None
    )
    completed_at = (
        parse_timestamp(manifest.get("completed_at"), "completed_at", defects)
        if manifest is not None
        else None
    )
    if started_at is not None and completed_at is not None and completed_at < started_at:
        defects.append("run.json completes before it starts")
    run_duration_seconds = duration_seconds(manifest, defects) if manifest is not None else None
    config_sha256 = metadata_sha256(manifest_documents, ("config_sha256",))
    status, detail = _run_status(
        manifest,
        completed_at is not None,
        manifest_failed,
        verify_hashes,
        defects,
    )
    explicit_source_digest = metadata_sha256(documents, ("source_digest", "code_digest"))

    run = ExperimentRun(
        run_id=run_id,
        run_type=run_type(run_id, manifest),
        relative_path=run_id,
        status=status,
        status_detail=detail,
        started_at=started_at,
        completed_at=completed_at,
        duration_seconds=run_duration_seconds,
        input_database_fingerprint=metadata_sha256(
            documents,
            (
                "input_database_fingerprint",
                "base_database_fingerprint",
                "database_fingerprint",
                # Recognize prepublication names when reading older runs into the local index.
                "input_database_sha256",
                "base_database_sha256",
                "database_sha256",
            ),
        ),
        config_sha256=config_sha256 or expected_hashes.get("config.toml"),
        source_digest=explicit_source_digest or source_digest(environment),
        git_commit=valid_git_commit(
            metadata_text(
                documents,
                ("git_commit", "git_commit_sha", "commit_sha", "git_sha"),
            )
        ),
        git_dirty=metadata_boolean(documents, ("git_dirty", "dirty")),
        random_seed=metadata_integer(configs, ("random_seed", "seed")),
        period_start=metadata_date(
            configs + summaries,
            ("evaluation_start", "delivery_start", "delivery_start_date", "source_start"),
        ),
        period_end=metadata_date(
            configs + summaries,
            ("evaluation_end", "delivery_end", "delivery_end_date", "source_end"),
        ),
        manifest_sha256=manifest_sha256,
    )
    return IndexedRun(run, artifacts, parameters, metrics)


def scan_artifact_runs(
    artifact_root: Path,
    *,
    verify_hashes: bool = True,
) -> tuple[IndexedRun, ...]:
    """Scan immediate children of the artifact root in fixed order without following symlinks."""
    if not artifact_root.exists():
        return ()
    if not artifact_root.is_dir():
        raise ValueError("Artifact root must be a directory")
    return tuple(
        _scan_run(entry, verify_hashes=verify_hashes)
        for entry in sorted(artifact_root.iterdir(), key=lambda path: path.name)
        if not entry.name.startswith(".")
        and not is_absolute_local_path(entry.name)
        and not entry.is_symlink()
        and entry.is_dir()
    )
