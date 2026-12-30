"""Register TDA validation and artifact generation commands."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.topology.config import load_topology_config
from jepx_market_analytics.topology.pipeline import run_topology_analysis

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """Register TDA configuration checks and commands for four applications."""
    validate = commands.add_parser(
        "validate-topology",
        help=(
            "Validate TDA settings for daily curves, predictive features, "
            "regimes and market structure"
        ),
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate)

    run = commands.add_parser(
        "run-topology",
        help="Generate four sets of TDA results from public DuckDB",
    )
    run.add_argument("config", type=Path)
    run.set_defaults(handler=_run)


def _validate(args: argparse.Namespace) -> int:
    """Validate settings and check the input version when DuckDB is present."""
    config = load_topology_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        # CI omits the database. Verify its hash when present locally.
        config = load_topology_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "Validated settings: analysis=%s, period=%s/%s, area=%s, database=%s",
        config.analysis_id,
        config.window.delivery_start,
        config.window.delivery_end,
        config.window.target_area,
        database_status,
    )
    return 0


def _run(args: argparse.Namespace) -> int:
    """Generate TDA outputs from the pinned public DuckDB."""
    run_topology_analysis(args.config)
    return 0
