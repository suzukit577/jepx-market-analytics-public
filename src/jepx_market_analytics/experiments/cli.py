"""Register commands to index, search and compare experiments."""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict
from pathlib import Path

from jepx_market_analytics.experiments.contracts import RunStatus
from jepx_market_analytics.experiments.pruning import apply_prune_plan, plan_prune_runs
from jepx_market_analytics.experiments.registry import (
    compare_registered_runs,
    index_artifact_runs,
    list_registered_runs,
)

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """Register index rebuild, search, comparison and artifact cleanup commands."""
    index = commands.add_parser(
        "index-experiments",
        help="Check runs and rebuild the DuckDB search index",
    )
    index.add_argument("artifact_root", type=Path)
    index.add_argument("database", type=Path)
    index.set_defaults(handler=_index)

    listing = commands.add_parser(
        "list-experiments",
        help="Filter indexed runs by status or type",
    )
    listing.add_argument("database", type=Path)
    listing.add_argument("--status", choices=tuple(status.value for status in RunStatus))
    listing.add_argument("--run-type")
    listing.set_defaults(handler=_list)

    compare = commands.add_parser(
        "compare-experiments",
        help="Compare metrics with matching definitions across two runs",
    )
    compare.add_argument("database", type=Path)
    compare.add_argument("left_run_id")
    compare.add_argument("right_run_id")
    compare.set_defaults(handler=_compare)

    prune = commands.add_parser(
        "prune-runs",
        help="List older completed runs without public references, keeping the latest of each type",
    )
    prune.add_argument("artifact_root", type=Path, nargs="?", default=Path("artifacts"))
    prune.add_argument("--document-root", type=Path, default=Path("."))
    prune.add_argument(
        "--apply",
        action="store_true",
        help="Delete the candidates listed by the dry run",
    )
    prune.set_defaults(handler=_prune)


def _print_json(value: object) -> None:
    """Serialize dates and enums as strings for JSON output in terminals and pipes."""
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str, allow_nan=False))


def _index(args: argparse.Namespace) -> int:
    """Check hashes for every run and replace the index in one transaction."""
    summary = index_artifact_runs(args.artifact_root, args.database)
    _print_json(asdict(summary))
    logger.info("Updated experiment index: runs=%s, metrics=%s", summary.runs, summary.metrics)
    return 0


def _list(args: argparse.Namespace) -> int:
    """List matching runs by completion time, newest first."""
    status = RunStatus(args.status) if args.status is not None else None
    runs = list_registered_runs(args.database, status=status, run_type=args.run_type)
    _print_json([asdict(run) for run in runs])
    return 0


def _compare(args: argparse.Namespace) -> int:
    """Report differences for matching metric sources, names and dimensions."""
    comparisons = compare_registered_runs(
        args.database,
        args.left_run_id,
        args.right_run_id,
    )
    _print_json([asdict(comparison) for comparison in comparisons])
    return 0


def _prune(args: argparse.Namespace) -> int:
    """Preview deletion candidates by default. Apply the same plan only on explicit request."""
    plan = plan_prune_runs(args.artifact_root, args.document_root)
    _print_json(
        {
            "mode": "apply" if args.apply else "dry-run",
            "referenced": plan.referenced,
            "latest": plan.latest,
            "candidates": [asdict(candidate) for candidate in plan.candidates],
            "reclaimable_bytes": plan.reclaimable_bytes,
        }
    )
    if args.apply:
        apply_prune_plan(args.artifact_root, plan)
        logger.info("Deleted old completed runs: runs=%s", len(plan.candidates))
    return 0
