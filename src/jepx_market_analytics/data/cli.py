"""Define commands for validating and fetching external inputs."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.data.config import load_jepx_source_config
from jepx_market_analytics.data.fundamentals_acquisition import acquire_fundamentals
from jepx_market_analytics.data.fundamentals_config import load_fundamentals_config
from jepx_market_analytics.data.hjks import download_outage_snapshot
from jepx_market_analytics.data.interconnector_config import (
    load_interconnector_source_config,
)
from jepx_market_analytics.data.jepx import download_data
from jepx_market_analytics.data.jepx_sensitivity import download_price_sensitivity
from jepx_market_analytics.data.occto_download import download_interconnector_flow
from jepx_market_analytics.data.public_archive import acquire_public_archive
from jepx_market_analytics.data.public_archive_config import load_public_archive_config
from jepx_market_analytics.data.sensitivity_config import (
    load_price_sensitivity_source_config,
)

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """Register data acquisition subcommands and handlers."""
    # Separate configuration checks from fetching so input pins can be checked first.
    validate = commands.add_parser(
        "validate-jepx-source", help="Validate pinned JEPX input settings"
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate_jepx)

    download = commands.add_parser("download-jepx", help="Download missing JEPX fiscal-year CSVs")
    download.add_argument("config", type=Path)
    download.set_defaults(handler=_download_jepx)

    sensitivity_validate = commands.add_parser(
        "validate-price-sensitivity-source",
        help="Validate JEPX price sensitivity settings",
    )
    sensitivity_validate.add_argument("config", type=Path)
    sensitivity_validate.set_defaults(handler=_validate_price_sensitivity)

    sensitivity_download = commands.add_parser(
        "download-price-sensitivity",
        help="Download missing JEPX price sensitivity CSVs by fiscal year",
    )
    sensitivity_download.add_argument("config", type=Path)
    sensitivity_download.set_defaults(handler=_download_price_sensitivity)

    hjks = commands.add_parser("download-hjks", help="Download the current HJKS outage CSV")
    hjks.add_argument("output_dir", type=Path)
    hjks.set_defaults(handler=_download_hjks)

    interconnector_validate = commands.add_parser(
        "validate-interconnector-source", help="Validate OCCTO flow input settings"
    )
    interconnector_validate.add_argument("config", type=Path)
    interconnector_validate.set_defaults(handler=_validate_interconnector)

    interconnector_download = commands.add_parser(
        "download-interconnector", help="Download missing monthly OCCTO flow CSVs"
    )
    interconnector_download.add_argument("config", type=Path)
    interconnector_download.set_defaults(handler=_download_interconnector)

    validate_fundamentals = commands.add_parser(
        "validate-fundamentals", help="Check public fundamentals download and build settings"
    )
    validate_fundamentals.add_argument("config", type=Path)
    validate_fundamentals.set_defaults(handler=_validate_fundamentals)

    acquire = commands.add_parser(
        "acquire-fundamentals",
        help="Download official raw demand, generation, weather and fuel data",
    )
    acquire.add_argument("config", type=Path)
    acquire.set_defaults(handler=_acquire_fundamentals)

    validate_public_archive = commands.add_parser(
        "validate-public-archive",
        help="Validate public archive coverage and destinations by purpose",
    )
    validate_public_archive.add_argument("config", type=Path)
    validate_public_archive.set_defaults(handler=_validate_public_archive)

    public_archive = commands.add_parser(
        "acquire-public-archive",
        help=(
            "Download official inputs for price formation, forecasting, market "
            "risk and forward market analysis"
        ),
    )
    public_archive.add_argument("config", type=Path)
    public_archive.add_argument(
        "--group",
        choices=(
            "all",
            "jepx-annual",
            "jepx-daily",
            "occto",
            "jma-observation",
            "jma-forecast",
        ),
        default="all",
    )
    public_archive.set_defaults(handler=_acquire_public_archive)


def _validate_jepx(args: argparse.Namespace) -> int:
    """Check pinned JEPX settings without reading raw inputs."""
    config = load_jepx_source_config(args.config)
    logger.info(
        "Validated settings: source=%s, fiscal_years=%s, source_end=%s",
        config.source_id,
        ",".join(str(year) for year in config.data.fiscal_years),
        config.data.source_end,
    )
    return 0


def _download_jepx(args: argparse.Namespace) -> int:
    """Fetch only missing JEPX files listed in the configuration."""
    config = load_jepx_source_config(args.config)
    records = download_data(config.data)
    logger.info("Checked input files: source=%s, files=%d", config.source_id, len(records))
    return 0


def _validate_price_sensitivity(args: argparse.Namespace) -> int:
    """Check price sensitivity pins without reading raw data."""
    config = load_price_sensitivity_source_config(args.config)
    logger.info(
        "Validated settings: source=%s, fiscal_years=%s, source_end=%s",
        config.source_id,
        ",".join(str(year) for year in config.data.fiscal_years),
        config.data.source_end,
    )
    return 0


def _download_price_sensitivity(args: argparse.Namespace) -> int:
    """Fetch or recheck pinned price sensitivity CSVs."""
    config = load_price_sensitivity_source_config(args.config)
    records = download_price_sensitivity(config.data)
    logger.info("Checked input files: source=%s, files=%d", config.source_id, len(records))
    return 0


def _download_hjks(args: argparse.Namespace) -> int:
    """Fetch one current HJKS outage snapshot from the public form."""
    snapshot = download_outage_snapshot(args.output_dir)
    logger.info(
        "Saved file: file=%s, rows=%d, sha256=%s",
        snapshot.filename,
        len(snapshot.events),
        snapshot.sha256,
    )
    return 0


def _validate_interconnector(args: argparse.Namespace) -> int:
    """Check monthly interconnector flow pins without reading raw data."""
    config = load_interconnector_source_config(args.config)
    logger.info(
        "Validated settings: source=%s, period=%s/%s, months=%d",
        config.source_id,
        config.data.start_date,
        config.data.end_date,
        len(config.data.expected_sha256),
    )
    return 0


def _download_interconnector(args: argparse.Namespace) -> int:
    """Download missing months from the official bulk export and recheck every monthly version."""
    config = load_interconnector_source_config(args.config)
    records = download_interconnector_flow(config.data)
    logger.info("Checked input files: source=%s, files=%d", config.source_id, len(records))
    return 0


def _validate_fundamentals(args: argparse.Namespace) -> int:
    """Validate settings and check input versions wherever the baseline DuckDB exists."""
    config = load_fundamentals_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.base_database.is_file():
        # Verify pinned hashes locally without copying the market database into CI.
        config = load_fundamentals_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "Validated settings: analysis=%s, period=%s/%s, database=%s",
        config.analysis_id,
        config.window.delivery_start,
        config.window.delivery_end,
        database_status,
    )
    return 0


def _acquire_fundamentals(args: argparse.Namespace) -> int:
    """Fetch the four raw fundamentals snapshots from official sites."""
    acquire_fundamentals(args.config)
    return 0


def _validate_public_archive(args: argparse.Namespace) -> int:
    """Validate coverage and destinations for all providers offline."""
    config = load_public_archive_config(args.config)
    logger.info(
        "Validated settings: archive=%s, jepx-daily=%s/%s, occto=%s/%s, jma=%s/%s",
        config.archive_id,
        config.jepx.daily_start,
        config.jepx.daily_end,
        config.occto.start_date,
        config.occto.end_date,
        config.jma_observation.start_date,
        config.jma_observation.end_date,
    )
    return 0


def _acquire_public_archive(args: argparse.Namespace) -> int:
    """Fetch or recheck all public data collections pinned for each purpose."""
    config = load_public_archive_config(args.config)
    results = acquire_public_archive(config, args.group)
    logger.info(
        "Checked public inputs: archive=%s, files=%s",
        config.archive_id,
        ",".join(f"{group}:{count}" for group, count in results.items()),
    )
    return 0
