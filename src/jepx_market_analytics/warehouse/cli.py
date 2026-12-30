"""Define commands for building, validating and inspecting the market DuckDB."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.warehouse.catalog import build_data_catalog
from jepx_market_analytics.warehouse.config import (
    load_market_area_energy_source,
    load_market_interconnector_source,
    load_market_price_sensitivity_source,
    load_market_source,
    load_warehouse_config,
)
from jepx_market_analytics.warehouse.fundamentals.catalog import build_fundamentals_catalog
from jepx_market_analytics.warehouse.fundamentals.pipeline import build_fundamentals_warehouse
from jepx_market_analytics.warehouse.pipeline import (
    build_market_warehouse,
    build_public_market_warehouse,
)
from jepx_market_analytics.warehouse.preview import start_market_preview
from jepx_market_analytics.warehouse.public_config import (
    load_public_sources,
    load_public_warehouse_config,
)
from jepx_market_analytics.warehouse.publisher import warehouse_dir_for
from jepx_market_analytics.warehouse.status import (
    format_market_warehouse_status,
    load_market_warehouse_status,
)

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """Register market database subcommands and handlers."""
    validate = commands.add_parser(
        "validate-market", help="Validate DuckDB settings for all inputs"
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate)

    run = commands.add_parser("run-market", help="Aggregate all inputs and build DuckDB")
    run.add_argument("config", type=Path)
    run.set_defaults(handler=_run)

    validate_public = commands.add_parser(
        "validate-public-market", help="Check public build settings for JEPX and OCCTO only"
    )
    validate_public.add_argument("config", type=Path)
    validate_public.set_defaults(handler=_validate_public)

    run_public = commands.add_parser(
        "run-public-market", help="Build DuckDB using only public JEPX and OCCTO inputs"
    )
    run_public.add_argument("config", type=Path)
    run_public.set_defaults(handler=_run_public)

    status = commands.add_parser("data-status", help="Show working DuckDB integrity and row counts")
    status.add_argument(
        "config",
        nargs="?",
        type=Path,
        default=Path("configs/warehouse.toml"),
        help="Market settings specifying data and artifact locations",
    )
    status.set_defaults(handler=_status)

    catalog = commands.add_parser(
        "build-data-catalog",
        help="Export public DuckDB structure and counts as GitHub Markdown",
    )
    catalog.add_argument(
        "warehouse_dir",
        nargs="?",
        type=Path,
        default=Path("data/public-warehouse"),
    )
    catalog.add_argument(
        "output",
        nargs="?",
        type=Path,
        default=Path("docs/results/data-catalog-v1.md"),
    )
    catalog.set_defaults(handler=_catalog)

    fundamentals_catalog = commands.add_parser(
        "build-fundamentals-data-catalog",
        help="Export extended DuckDB structure and counts as Markdown",
    )
    fundamentals_catalog.add_argument(
        "database",
        nargs="?",
        type=Path,
        default=Path("data/fundamentals-warehouse/market.duckdb"),
    )
    fundamentals_catalog.add_argument(
        "output",
        nargs="?",
        type=Path,
        default=Path("docs/results/fundamentals-data-catalog-v1.md"),
    )
    fundamentals_catalog.set_defaults(handler=_fundamentals_catalog)

    preview = commands.add_parser(
        "preview-db",
        help="Attach public DuckDB read-only and launch the official UI",
    )
    preview.add_argument(
        "warehouse_dir",
        nargs="?",
        type=Path,
        default=Path("data/public-warehouse"),
    )
    preview.add_argument(
        "--ui-catalog",
        type=Path,
        default=Path("data/.preview/duckdb-ui.duckdb"),
    )
    preview.set_defaults(handler=_preview)

    run_fundamentals = commands.add_parser(
        "run-fundamentals",
        help="Extend the market database with demand, generation, weather and fuel data",
    )
    run_fundamentals.add_argument("config", type=Path)
    run_fundamentals.set_defaults(handler=_run_fundamentals)


def _validate(args: argparse.Namespace) -> int:
    """Validate every input configuration including local-only data."""
    config = load_warehouse_config(args.config)
    source = load_market_source(config)
    sensitivity = load_market_price_sensitivity_source(config)
    interconnector = load_market_interconnector_source(config)
    source_ids = [source.source_id, sensitivity.source_id, interconnector.source_id]
    if config.area_energy_source_config is not None:
        source_ids.append(load_market_area_energy_source(config).source_id)
    logger.info(
        "Validated settings: build=%s, period=%s/%s, sources=%s",
        config.build_id,
        config.analysis.delivery_start,
        config.analysis.delivery_end,
        "/".join(source_ids),
    )
    return 0


def _run(args: argparse.Namespace) -> int:
    """Build the market DuckDB and descriptive statistics from all pinned inputs."""
    build_market_warehouse(args.config)
    return 0


def _validate_public(args: argparse.Namespace) -> int:
    """Validate the four input configurations cleared for publication and their periods."""
    config = load_public_warehouse_config(args.config)
    market, sensitivity, interconnector, mapping = load_public_sources(config)
    logger.info(
        "Validated settings: build=%s, sources=%s/%s/%s, boundaries=%s",
        config.build_id,
        market.source_id,
        sensitivity.source_id,
        interconnector.source_id,
        len(mapping.boundaries),
    )
    return 0


def _run_public(args: argparse.Namespace) -> int:
    """Build the public market DuckDB and summary statistics from JEPX and OCCTO alone."""
    build_public_market_warehouse(args.config)
    return 0


def _status(args: argparse.Namespace) -> int:
    """Check the working DuckDB hash and row counts by layer."""
    config = load_warehouse_config(args.config)
    status = load_market_warehouse_status(warehouse_dir_for(config.output.run_dir))
    print(format_market_warehouse_status(status))
    return 0


def _catalog(args: argparse.Namespace) -> int:
    """Generate a GitHub catalog from the verified public DuckDB."""
    output = build_data_catalog(args.warehouse_dir, args.output)
    logger.info("Saved data catalog: %s", output)
    return 0


def _fundamentals_catalog(args: argparse.Namespace) -> int:
    """Generate a GitHub catalog from the extended DuckDB."""
    output = build_fundamentals_catalog(args.database, args.output)
    logger.info("Saved fundamentals data catalog: %s", output)
    return 0


def _preview(args: argparse.Namespace) -> int:
    """Open the public DuckDB read-only from a writable UI database."""
    start_market_preview(args.warehouse_dir, args.ui_catalog)
    return 0


def _run_fundamentals(args: argparse.Namespace) -> int:
    """Build the extended fundamentals warehouse from raw snapshots."""
    build_fundamentals_warehouse(args.config)
    return 0
