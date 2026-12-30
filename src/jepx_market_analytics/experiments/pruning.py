"""Plan removal of old completed runs that public documents no longer reference."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PruneCandidate:
    """Represent a candidate run ID and disk usage."""

    run_id: str
    bytes: int


@dataclass(frozen=True)
class PrunePlan:
    """Classify runs as referenced, latest by type or eligible for deletion."""

    referenced: tuple[str, ...]
    latest: tuple[str, ...]
    candidates: tuple[PruneCandidate, ...]

    @property
    def reclaimable_bytes(self) -> int:
        """Return bytes recoverable by deleting all candidates."""
        return sum(candidate.bytes for candidate in self.candidates)


def _directory_bytes(path: Path) -> int:
    """Sum regular file sizes within a run without following symlinks."""
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def _analysis_id(run_id: str) -> str:
    """Strip the trailing UTC timestamp and eight-character ID to recover the run type."""
    parts = run_id.rsplit("-", maxsplit=2)
    if len(parts) != 3 or not parts[1].endswith("Z") or len(parts[2]) != 8:
        raise ValueError(f"Artifact directory does not follow the run ID contract: {run_id}.")
    return parts[0]


def referenced_run_ids(document_root: Path, run_ids: set[str]) -> set[str]:
    """Extract run IDs referenced by the README and pinned Markdown, JSON and CSV results."""
    roots = [document_root / "README.md", document_root / "docs"]
    referenced: set[str] = set()
    for root in roots:
        paths = [root] if root.is_file() else sorted(root.rglob("*"))
        for path in paths:
            if not path.is_file() or path.suffix not in {".md", ".json", ".csv"}:
                continue
            text = path.read_text(encoding="utf-8")
            referenced.update(run_id for run_id in run_ids if run_id in text)
    return referenced


def plan_prune_runs(artifact_root: Path, document_root: Path) -> PrunePlan:
    """Keep referenced runs and the latest run for each analysis in a conservative cleanup plan."""
    root = artifact_root.resolve()
    if not root.is_dir():
        raise ValueError("Artifact root must be an existing directory.")
    runs = tuple(
        path
        for path in sorted(root.iterdir())
        if path.is_dir() and not path.is_symlink() and (path / "run.json").is_file()
    )
    by_analysis: dict[str, list[Path]] = {}
    for run in runs:
        by_analysis.setdefault(_analysis_id(run.name), []).append(run)
    latest = {max(paths, key=lambda path: path.name).name for paths in by_analysis.values()}
    referenced = referenced_run_ids(document_root.resolve(), {run.name for run in runs})
    candidates = tuple(
        PruneCandidate(run.name, _directory_bytes(run))
        for run in runs
        if run.name not in referenced and run.name not in latest
    )
    return PrunePlan(tuple(sorted(referenced)), tuple(sorted(latest)), candidates)


def apply_prune_plan(artifact_root: Path, plan: PrunePlan) -> None:
    """
    Delete only revalidated, completed runs directly under the root and reject unexpected paths.
    """
    root = artifact_root.resolve()
    for candidate in plan.candidates:
        target = root / candidate.run_id
        if (
            target.parent != root
            or target.is_symlink()
            or not target.is_dir()
            or not (target / "run.json").is_file()
        ):
            raise ValueError(
                f"Prune target is not a direct completed artifact run: {candidate.run_id}."
            )
        shutil.rmtree(target)
