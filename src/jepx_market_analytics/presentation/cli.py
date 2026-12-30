"""Define commands for generating the static analysis dashboard."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.presentation.builder import build_dashboard
from jepx_market_analytics.presentation.figures import build_publication_figures

type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]
logger = logging.getLogger(__name__)


def register_commands(commands: Subparsers) -> None:
    """Register the preview site command for pinned results."""
    build = commands.add_parser(
        "build-dashboard",
        help="Generate the static dashboard from pinned public results",
    )
    # Use repository-relative defaults to align local and Actions inputs.
    build.add_argument(
        "--result",
        type=Path,
        default=Path("docs/results/dashboard-public-analysis-v2.json"),
    )
    build.add_argument(
        "--eligibility",
        type=Path,
        default=Path("docs/sources/data-sources.md"),
    )
    build.add_argument(
        "--area-comparison",
        type=Path,
        default=Path("docs/results/area-comparison-v1.json"),
    )
    build.add_argument(
        "--fundamental-value",
        type=Path,
        default=Path("docs/results/fundamental-predictive-value-v1.json"),
    )
    build.add_argument("--output", type=Path, default=Path("site"))
    build.set_defaults(handler=_build)

    figure = commands.add_parser(
        "build-figures",
        help="Generate documentation figures from pinned public results",
    )
    figure.add_argument(
        "--dashboard-result",
        type=Path,
        default=Path("docs/results/dashboard-public-analysis-v2.json"),
    )
    figure.add_argument(
        "--market-eda",
        type=Path,
        default=Path("docs/results/market-eda-v1.json"),
    )
    figure.add_argument(
        "--area-comparison",
        type=Path,
        default=Path("docs/results/area-comparison-v1.json"),
    )
    figure.add_argument(
        "--price-sensitivity",
        type=Path,
        default=Path("docs/results/price-sensitivity-v1.json"),
    )
    figure.add_argument(
        "--risk-backtest",
        type=Path,
        default=Path("docs/results/risk-backtest-v1.json"),
    )
    figure.add_argument(
        "--topology",
        type=Path,
        default=Path("docs/results/market-topology-v1.json"),
    )
    figure.add_argument(
        "--rolling-forecast",
        type=Path,
        default=Path("docs/results/price-forecast-rolling-v1.json"),
    )
    figure.add_argument(
        "--fundamental-value",
        type=Path,
        default=Path("docs/results/fundamental-predictive-value-v1.json"),
    )
    figure.add_argument(
        "--path-risk",
        type=Path,
        default=Path("docs/results/path-risk-v2.json"),
    )
    figure.add_argument("--output-dir", type=Path, default=Path("docs/assets"))
    figure.set_defaults(handler=_build_figures)


def _build(args: argparse.Namespace) -> int:
    """Generate validated static files at the requested destination."""
    output = build_dashboard(
        args.result,
        args.eligibility,
        args.output,
        args.area_comparison,
        args.fundamental_value,
    )
    logger.info("Generated dashboard: path=%s", output)
    return 0


def _build_figures(args: argparse.Namespace) -> int:
    """Generate documentation SVGs from verified market, forecast, risk and TDA results."""
    outputs = build_publication_figures(
        args.dashboard_result,
        args.market_eda,
        args.price_sensitivity,
        args.area_comparison,
        args.risk_backtest,
        args.topology,
        args.rolling_forecast,
        args.fundamental_value,
        args.path_risk,
        args.output_dir,
    )
    logger.info("Generated documentation figures: paths=%s", ", ".join(map(str, outputs)))
    return 0
