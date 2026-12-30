"""Combine data acquisition, storage, analysis and public reporting in one CLI."""

from __future__ import annotations

import argparse
import logging
from collections.abc import Callable, Sequence
from typing import cast

from jepx_market_analytics.analytics.cli import (
    register_commands as register_analytics_commands,
)
from jepx_market_analytics.core.config import ConfigError
from jepx_market_analytics.data.cli import register_commands as register_data_commands
from jepx_market_analytics.experiments.cli import (
    register_commands as register_experiment_commands,
)
from jepx_market_analytics.forecasting.cli import (
    register_commands as register_forecasting_commands,
)
from jepx_market_analytics.presentation.cli import (
    register_commands as register_presentation_commands,
)
from jepx_market_analytics.risk.cli import register_commands as register_risk_commands
from jepx_market_analytics.studies.cli import register_commands as register_study_commands
from jepx_market_analytics.topology.cli import register_commands as register_topology_commands
from jepx_market_analytics.warehouse.cli import register_commands as register_warehouse_commands

logger = logging.getLogger(__name__)
type CommandHandler = Callable[[argparse.Namespace], int]


def main(argv: Sequence[str] | None = None) -> int:
    """Dispatch the command and return 2 for input or data errors."""
    parser = argparse.ArgumentParser(prog="jepx-market")
    commands = parser.add_subparsers(dest="command", required=True)
    # Centralize exceptions and exit codes here. Define arguments alongside each command.
    register_data_commands(commands)
    register_analytics_commands(commands)
    register_warehouse_commands(commands)
    register_risk_commands(commands)
    register_forecasting_commands(commands)
    register_experiment_commands(commands)
    register_topology_commands(commands)
    register_study_commands(commands)
    register_presentation_commands(commands)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    handler = cast(CommandHandler, args.handler)
    try:
        return handler(args)
    # Use a consistent exit code without a traceback for input and validation errors.
    except (ConfigError, ValueError, OSError) as exc:
        logger.error("%s", exc)
        return 2
