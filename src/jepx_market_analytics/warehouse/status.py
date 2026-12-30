"""Inspect the working market DuckDB without modifying it."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb

from jepx_market_analytics.warehouse.publisher import load_market_catalog


@dataclass(frozen=True)
class MarketSourceStatus:
    """Describe one Bronze input in the working DuckDB."""

    provider: str
    dataset: str
    period: str
    filename: str
    sha256: str
    rows: int
    downloaded_at: str | None


@dataclass(frozen=True)
class MarketWarehouseStatus:
    """Store the verified database, input versions and row counts by layer."""

    run_id: str
    database: Path
    database_sha256: str
    database_fingerprint: str
    selected_at: str
    source_run: str
    warehouse_contract_version: int
    sources: tuple[MarketSourceStatus, ...]
    row_counts: dict[str, int]


def _row_counts(database: Path) -> dict[str, int]:
    """Count rows in existing core relations to summarize DuckDB contents."""
    relations = (
        ("source_snapshots", "bronze", "source_snapshot"),
        ("market_intervals", "silver", "market_interval"),
        ("price_sensitivity_intervals", "silver", "price_sensitivity_interval"),
        ("outage_rows", "silver", "unit_outage_event"),
        ("latest_outage_events", "gold", "latest_unit_outage_event"),
        ("daily_market_rows", "gold", "daily_market"),
        ("daily_outage_rows", "gold", "daily_outage_start"),
        ("area_energy_rows", "silver", "area_energy_interval"),
        ("daily_area_energy_rows", "gold", "daily_area_energy"),
        ("daily_price_sensitivity_rows", "gold", "daily_price_sensitivity"),
        ("interconnector_flow_rows", "silver", "interconnector_flow_interval"),
        ("interconnector_market_rows", "gold", "interconnector_market_interval"),
        ("interconnector_market_state_rows", "gold", "interconnector_market_state"),
        ("interconnector_boundaries", "reference", "interconnector_boundary"),
    )
    counts: dict[str, int] = {}
    try:
        # Open DuckDB read-only to prevent changes during status checks.
        with duckdb.connect(str(database), read_only=True) as connection:
            for name, schema, relation in relations:
                query_relation_exists = """
                    SELECT count(*)
                    FROM information_schema.tables
                    WHERE table_schema = ? AND table_name = ?
                    ;
                """
                exists = connection.execute(query_relation_exists, [schema, relation]).fetchone()
                if exists is None or int(exists[0]) == 0:
                    # Support status checks for public builds without optional local data.
                    continue
                # Use fixed relation names from this module without appending external identifiers.
                qualified_relation_sql_literal = f'"{schema}"."{relation}"'
                query_count = " ".join(
                    ("SELECT count(*) FROM", f"{qualified_relation_sql_literal};")
                )
                result = connection.execute(query_count).fetchone()
                if result is None:
                    raise ValueError(f"Market warehouse returned no count for {name}.")
                counts[name] = int(result[0])
    except duckdb.Error as exc:
        raise ValueError(f"Cannot inspect market warehouse: {exc}") from exc
    return counts


def _source_statuses(database: Path) -> tuple[MarketSourceStatus, ...]:
    """Return input versions recorded in Bronze."""
    query_sources = """
        SELECT
            provider
            , dataset
            , period_label
            , filename
            , sha256
            , row_count
            , CAST(downloaded_at AS VARCHAR) AS downloaded_at
        FROM
            bronze.source_snapshot
        ORDER BY
            provider ASC
            , dataset ASC
            , period_label ASC
        ;
    """
    try:
        with duckdb.connect(str(database), read_only=True) as connection:
            rows = connection.execute(query_sources).fetchall()
    except duckdb.Error as exc:
        raise ValueError(f"Cannot inspect market warehouse sources: {exc}") from exc
    return tuple(
        MarketSourceStatus(
            provider=str(row[0]),
            dataset=str(row[1]),
            period=str(row[2]),
            filename=str(row[3]),
            sha256=str(row[4]),
            rows=int(row[5]),
            downloaded_at=str(row[6]) if row[6] is not None else None,
        )
        for row in rows
    )


def load_market_warehouse_status(warehouse_dir: Path) -> MarketWarehouseStatus:
    """Check the working copy before returning input versions and row counts."""
    catalog = load_market_catalog(warehouse_dir)
    return MarketWarehouseStatus(
        run_id=catalog.run_id,
        database=catalog.database,
        database_sha256=catalog.database_sha256,
        database_fingerprint=catalog.database_fingerprint,
        selected_at=catalog.selected_at,
        source_run=catalog.source_run,
        warehouse_contract_version=catalog.warehouse_contract_version,
        sources=_source_statuses(catalog.database),
        row_counts=_row_counts(catalog.database),
    )


def format_market_warehouse_status(status: MarketWarehouseStatus) -> str:
    """Format data IDs, input versions and counts by layer for readers."""
    lines = [
        "Current market warehouse",
        f"run_id: {status.run_id}",
        f"database: {status.database}",
        f"sha256: {status.database_sha256} (verified)",
        f"content_fingerprint: {status.database_fingerprint} (verified)",
        f"selected_at: {status.selected_at}",
        f"source_run: {status.source_run}",
        f"warehouse_contract_version: {status.warehouse_contract_version}",
        "sources:",
    ]
    lines.extend(
        f"- {source.provider}/{source.dataset}/{source.period}: {source.filename}, "
        f"rows={source.rows}, sha256={source.sha256}, "
        f"downloaded_at={source.downloaded_at or 'not recorded'}"
        for source in status.sources
    )
    lines.extend(f"{name}: {count}" for name, count in status.row_counts.items())
    return "\n".join(lines)
