"""Register CLI commands to validate and compare day-ahead price forecasts."""

from __future__ import annotations

import argparse
import logging
from datetime import date
from pathlib import Path

from jepx_market_analytics.forecasting.config import load_forecast_config
from jepx_market_analytics.forecasting.fundamental_study_config import (
    load_fundamental_study_config,
)
from jepx_market_analytics.forecasting.rolling_config import load_rolling_forecast_config

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """Register forecast validation and execution commands."""
    validate = commands.add_parser(
        "validate-forecast",
        help="Validate day-ahead price forecast inputs, dates and models",
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate)

    run = commands.add_parser(
        "run-forecast",
        help="Compare day-ahead forecasts on identical chronological splits",
    )
    run.add_argument("config", type=Path)
    run.set_defaults(handler=_run)

    validate_rolling = commands.add_parser(
        "validate-rolling-forecast",
        help="Validate multi-origin splits, model coverage and inference settings",
    )
    validate_rolling.add_argument("config", type=Path)
    validate_rolling.set_defaults(handler=_validate_rolling)

    run_rolling = commands.add_parser(
        "run-rolling-forecast",
        help="Compare key forecast models across chronological origins",
    )
    run_rolling.add_argument("config", type=Path)
    run_rolling.set_defaults(handler=_run_rolling)

    validate_fundamental_study = commands.add_parser(
        "validate-fundamental-study",
        help="Validate origins, model selection and inference settings for exogenous inputs",
    )
    validate_fundamental_study.add_argument("config", type=Path)
    validate_fundamental_study.set_defaults(handler=_validate_fundamental_study)

    run_fundamental_study = commands.add_parser(
        "run-fundamental-study",
        help="Analyze exogenous predictive value by feature group, model and regime",
    )
    run_fundamental_study.add_argument("config", type=Path)
    run_fundamental_study.set_defaults(handler=_run_fundamental_study)

    freeze = commands.add_parser(
        "freeze-forecast-spec",
        help="Lock prospective settings, input history, code and seeds",
    )
    freeze.add_argument("config", type=Path)
    freeze.add_argument("lock", type=Path)
    freeze.add_argument("--evaluation-start", required=True, type=date.fromisoformat)
    freeze.set_defaults(handler=_freeze_forward)

    score = commands.add_parser(
        "score-forward-forecast",
        help="Score a frozen period of at least 90 unseen days once",
    )
    score.add_argument("config", type=Path)
    score.add_argument("lock", type=Path)
    score.set_defaults(handler=_score_forward)


def _validate(args: argparse.Namespace) -> int:
    """Validate forecast settings and check the input version if DuckDB exists."""
    config = load_forecast_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        # CI lacks the untracked DuckDB file. Check its version wherever it is available.
        config = load_forecast_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "Validated settings: analysis=%s, period=%s/%s, area=%s, database=%s",
        config.analysis_id,
        config.window.delivery_start,
        config.window.evaluation_end,
        config.features.target_area,
        database_status,
    )
    return 0


def _run(args: argparse.Namespace) -> int:
    """Generate comparison artifacts for all forecasting models from the pinned public DuckDB."""
    # Load heavy ML dependencies only for training so fetch and validation commands stay
    # independent.
    from jepx_market_analytics.forecasting.pipeline import run_forecast_comparison

    run_forecast_comparison(args.config)
    return 0


def _validate_rolling(args: argparse.Namespace) -> int:
    """Validate multiple origins and check available DuckDB input versions."""
    config = load_rolling_forecast_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        config = load_rolling_forecast_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "Validated settings: analysis=%s, origins=%s, window=%s, database=%s",
        config.analysis_id,
        config.window.origin_count,
        config.window.training_window,
        database_status,
    )
    return 0


def _run_rolling(args: argparse.Namespace) -> int:
    """Generate multi-origin comparisons from the pinned public DuckDB."""
    from jepx_market_analytics.forecasting.rolling_pipeline import (
        run_rolling_forecast_comparison,
    )

    run_rolling_forecast_comparison(args.config)
    return 0


def _validate_fundamental_study(args: argparse.Namespace) -> int:
    """Validate incremental value settings and check available DuckDB input versions."""
    config = load_fundamental_study_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        config = load_fundamental_study_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "Validated settings: analysis=%s, origins=%s, recipes=%s, database=%s",
        config.analysis_id,
        config.window.origin_count,
        len(config.study.recipes),
        database_status,
    )
    return 0


def _run_fundamental_study(args: argparse.Namespace) -> int:
    """Measure the incremental value of exogenous features using the extended DuckDB."""
    from jepx_market_analytics.forecasting.fundamental_study_pipeline import (
        run_fundamental_predictive_value_study,
    )

    run_fundamental_predictive_value_study(args.config)
    return 0


def _freeze_forward(args: argparse.Namespace) -> int:
    """Pin the prospective evaluation specification to a clean Git commit."""
    from jepx_market_analytics.forecasting.forward import freeze_forecast_spec

    lock = freeze_forecast_spec(args.config, args.lock, args.evaluation_start)
    logger.info(
        "Locked prospective evaluation: commit=%s, evaluation_start=%s",
        lock.git_commit,
        lock.evaluation_start,
    )
    return 0


def _score_forward(args: argparse.Namespace) -> int:
    """Verify the frozen specification and run prospective evaluation once."""
    from jepx_market_analytics.forecasting.forward import score_forward_forecast

    score_forward_forecast(args.config, args.lock)
    return 0
