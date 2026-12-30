"""Verify cleanup plans protect referenced artifacts."""

from pathlib import Path

from jepx_market_analytics.experiments.pruning import apply_prune_plan, plan_prune_runs


def _run(root: Path, run_id: str, size: int = 4) -> None:
    """Create a minimal run with a completion manifest."""
    output = root / run_id
    output.mkdir(parents=True)
    (output / "run.json").write_text("{}\n", encoding="utf-8")
    (output / "result.bin").write_bytes(b"x" * size)


def test_plan_keeps_document_references_and_latest_run(tmp_path: Path) -> None:
    """Exclude referenced runs and the latest of each analysis type from cleanup."""
    artifacts = tmp_path / "artifacts"
    old = "analysis-v1-20260101T000000Z-00000001"
    referenced = "analysis-v1-20260102T000000Z-00000002"
    latest = "analysis-v1-20260103T000000Z-00000003"
    other_latest = "other-v1-20260101T000000Z-00000004"
    for run_id in (old, referenced, latest, other_latest):
        _run(artifacts, run_id)
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "result.md").write_text(f"run: `{referenced}`\n", encoding="utf-8")

    plan = plan_prune_runs(artifacts, tmp_path)

    assert plan.referenced == (referenced,)
    assert set(plan.latest) == {latest, other_latest}
    assert tuple(candidate.run_id for candidate in plan.candidates) == (old,)
    assert plan.reclaimable_bytes == 7


def test_apply_removes_only_planned_completed_run(tmp_path: Path) -> None:
    """Apply cleanup only to candidates and keep current and incomplete runs."""
    artifacts = tmp_path / "artifacts"
    old = "analysis-v1-20260101T000000Z-00000001"
    latest = "analysis-v1-20260102T000000Z-00000002"
    _run(artifacts, old)
    _run(artifacts, latest)
    incomplete = artifacts / "analysis-v1-20260103T000000Z-00000003"
    incomplete.mkdir()

    plan = plan_prune_runs(artifacts, tmp_path)
    apply_prune_plan(artifacts, plan)

    assert not (artifacts / old).exists()
    assert (artifacts / latest).is_dir()
    assert incomplete.is_dir()
