"""Register market EDA configuration checks and commands."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.analytics.eda import run_market_eda
from jepx_market_analytics.analytics.eda_config import load_market_eda_config
from jepx_market_analytics.analytics.fundamentals_eda import run_fundamentals_eda
from jepx_market_analytics.analytics.fundamentals_eda_config import (
    load_fundamentals_eda_config,
)

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """Register commands to validate EDA inputs and generate artifacts."""
    validate = commands.add_parser(
        "validate-eda",
        help="Validate market EDA input version, period and area",
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate)

    run = commands.add_parser(
        "run-eda",
        help="Summarize market price distributions, seasonality and dependence from public DuckDB",
    )
    run.add_argument("config", type=Path)
    run.set_defaults(handler=_run)

    validate_fundamentals = commands.add_parser(
        "validate-fundamentals-eda",
        help="Validate fundamentals EDA input version and period",
    )
    validate_fundamentals.add_argument("config", type=Path)
    validate_fundamentals.set_defaults(handler=_validate_fundamentals)

    run_fundamentals = commands.add_parser(
        "run-fundamentals-eda",
        help="Summarize how demand, weather, generation and fuels relate to prices",
    )
    run_fundamentals.add_argument("config", type=Path)
    run_fundamentals.set_defaults(handler=_run_fundamentals)


def _validate(args: argparse.Namespace) -> int:
    """Check the EDA configuration and the input version when DuckDB is available."""
    config = load_market_eda_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        # CI lacks the untracked DuckDB file. Check its version wherever it is available.
        config = load_market_eda_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "Validated settings: analysis=%s, period=%s/%s, area=%s, database=%s",
        config.analysis_id,
        config.delivery_start,
        config.delivery_end,
        config.target_area,
        database_status,
    )
    return 0


def _run(args: argparse.Namespace) -> int:
    """Generate market EDA artifacts from the pinned public DuckDB snapshot."""
    run_market_eda(args.config)
    return 0


def _validate_fundamentals(args: argparse.Namespace) -> int:
    """Validate fundamentals EDA settings and the DuckDB version when available."""
    config = load_fundamentals_eda_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        config = load_fundamentals_eda_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "Validated settings: analysis=%s, period=%s/%s, database=%s",
        config.analysis_id,
        config.delivery_start,
        config.delivery_end,
        database_status,
    )
    return 0


def _run_fundamentals(args: argparse.Namespace) -> int:
    """Run fundamentals EDA on the pinned extended DuckDB snapshot."""
    run_fundamentals_eda(args.config)
    return 0
