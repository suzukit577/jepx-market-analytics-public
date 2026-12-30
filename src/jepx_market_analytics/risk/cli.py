"""Define market risk measurement and chronological backtest commands."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.risk.backtest_config import (
    load_risk_backtest_config,
    load_risk_backtest_source,
)
from jepx_market_analytics.risk.backtest_pipeline import run_risk_backtest
from jepx_market_analytics.risk.config import load_risk_config, load_risk_source
from jepx_market_analytics.risk.path_config import load_path_risk_config
from jepx_market_analytics.risk.path_pipeline import run_path_risk
from jepx_market_analytics.risk.pipeline import run_risk_analysis

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """Register risk measurement and backtest subcommands."""
    validate = commands.add_parser(
        "validate-risk", help="Validate risk settings and input specifications"
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate)

    run = commands.add_parser(
        "run-risk", help="Calculate VaR and expected shortfall with three methods"
    )
    run.add_argument("config", type=Path)
    run.set_defaults(handler=_run)

    validate_backtest = commands.add_parser(
        "validate-risk-backtest", help="Validate chronological backtest settings"
    )
    validate_backtest.add_argument("config", type=Path)
    validate_backtest.set_defaults(handler=_validate_backtest)

    run_backtest = commands.add_parser(
        "run-risk-backtest", help="Backtest five rolling VaR methods chronologically"
    )
    run_backtest.add_argument("config", type=Path)
    run_backtest.set_defaults(handler=_run_backtest)

    validate_path = commands.add_parser(
        "validate-path-risk", help="Validate day-ahead price curve scenario settings"
    )
    validate_path.add_argument("config", type=Path)
    validate_path.set_defaults(handler=_validate_path)

    run_path = commands.add_parser(
        "run-path-risk",
        help="Compare next-day cumulative cost VaR and ES across five curve generators",
    )
    run_path.add_argument("config", type=Path)
    run_path.set_defaults(handler=_run_path)


def _validate(args: argparse.Namespace) -> int:
    """Check input pins and risk settings without reading raw data."""
    config = load_risk_config(args.config)
    source = load_risk_source(config)
    logger.info(
        "Validated settings: analysis=%s, source=%s, exposure=%s, levels=%s",
        config.analysis_id,
        source.source_id,
        config.exposure.name,
        ",".join(str(level) for level in config.methods.confidence_levels),
    )
    return 0


def _run(args: argparse.Namespace) -> int:
    """Compute risk estimates for three methods from pinned inputs."""
    run_risk_analysis(args.config)
    return 0


def _validate_backtest(args: argparse.Namespace) -> int:
    """Check chronological evaluation dates and input versions without reading source bytes."""
    config = load_risk_backtest_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.market_state is not None and config.market_state.database.is_file():
        config = load_risk_backtest_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    source = load_risk_backtest_source(config)
    logger.info(
        "Validated settings: analysis=%s, source=%s, evaluation=%s/%s, window=%s days, database=%s",
        config.analysis_id,
        source.source_id,
        config.window.evaluation_start,
        config.window.evaluation_end,
        config.window.estimation_window_days,
        database_status,
    )
    return 0


def _run_backtest(args: argparse.Namespace) -> int:
    """Generate rolling VaR results for five methods from pinned inputs."""
    run_risk_backtest(args.config)
    return 0


def _validate_path(args: argparse.Namespace) -> int:
    """Validate settings and check the input version when DuckDB is present."""
    config = load_path_risk_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        # The database stays outside public Git. Verify its hash when present locally.
        config = load_path_risk_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "Validated settings: analysis=%s, processes=%s, simulations=%s, database=%s",
        config.analysis_id,
        ",".join(config.methods.processes),
        config.methods.simulations,
        database_status,
    )
    return 0


def _run_path(args: argparse.Namespace) -> int:
    """Compute tail risk of next-day cumulative costs for five curve generators."""
    run_path_risk(args.config)
    return 0
