"""Define commands for area comparisons and Tokyo forecast and procurement cost evaluation."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.studies.config import (
    load_area_comparison_config,
    load_area_comparison_inputs,
)

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """Register national comparison validation and execution commands."""
    for action in ("backtest", "freeze", "record", "score", "daily"):
        parser = commands.add_parser(
            f"{action}-forecast-risk", help="Compare point forecasts and purchase costs for Tokyo"
        )
        parser.add_argument("config", type=Path)
        if action != "backtest":
            parser.add_argument("lock", type=Path)
        if action in {"record", "score", "daily"}:
            parser.add_argument("archive", type=Path)
            if action == "record":
                parser.add_argument(
                    "--csv",
                    type=Path,
                    help="Fiscal 2026 CSV through today. Omit to fetch from the official site",
                )
            elif action == "score":
                parser.add_argument("csv", type=Path, help="Final fiscal 2026 CSV")
        parser.set_defaults(handler=_forecast_risk, action=action)
    validate = commands.add_parser(
        "validate-area-comparison",
        help="Validate references and scope for the nine-area comparison",
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate)

    run = commands.add_parser(
        "run-area-comparison",
        help="Compare distributions, day-ahead forecasts and rolling VaR across nine areas",
    )
    run.add_argument("config", type=Path)
    run.set_defaults(handler=_run)


def _validate(args: argparse.Namespace) -> int:
    """Check referenced settings and verify the DuckDB version where available."""
    config = load_area_comparison_config(args.config)
    forecast, risk = load_area_comparison_inputs(config, verify_database=False)
    database_status = "not-present"
    if forecast.database.is_file():
        load_area_comparison_inputs(config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "Validated settings: analysis=%s, areas=%s, models=6, database=%s, risk=%s",
        config.analysis_id,
        len(config.areas),
        database_status,
        risk.analysis_id,
    )
    return 0


def _run(args: argparse.Namespace) -> int:
    """Generate nine-area comparisons from pinned public market data."""
    # Defer training imports until execution to keep configuration checks lightweight.
    from jepx_market_analytics.studies.pipeline import run_area_comparison

    run_area_comparison(args.config)
    return 0


def _forecast_risk(args: argparse.Namespace) -> int:
    """Use separate entry points for historical reanalysis and prospective evaluation."""
    from jepx_market_analytics.studies.forecast_risk_run import (
        backtest,
        freeze,
        record,
        scheduled_run,
        score_forward,
    )

    if args.action == "backtest":
        logger.info("Saved retrospective results to %s", backtest(args.config).name)
    elif args.action == "freeze":
        freeze(args.config, args.lock)
    elif args.action == "daily":
        logger.info("%s", scheduled_run(args.config, args.lock, args.archive))
    elif args.action == "record":
        logger.info(
            "Saved forecast for delivery on %s",
            record(args.config, args.lock, args.archive, args.csv),
        )
    else:
        logger.info(
            "Saved prospective results to %s",
            score_forward(args.config, args.lock, args.archive, args.csv).name,
        )
    return 0
