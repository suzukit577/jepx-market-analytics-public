"""Append verified JEPX sensitivity data to an existing market DuckDB."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import duckdb

from jepx_market_analytics.data.contracts import SourceRecord
from jepx_market_analytics.data.price_sensitivity import (
    PriceSensitivityInterval,
    PriceSensitivityTable,
)


def _snapshot_id(record: SourceRecord) -> str:
    """Include the dataset name in a path-independent input version ID."""
    return f"jepx:price_sensitivity:fy{record.fiscal_year}:{record.sha256[:16]}"


def _fiscal_year(delivery: datetime) -> int:
    """Derive the April-based JEPX fiscal year from delivery time."""
    return delivery.year if delivery.month >= 4 else delivery.year - 1


def _interval_values(row: PriceSensitivityInterval, snapshot_id: str) -> tuple[object, ...]:
    """Map one sensitivity record to Silver column order."""
    slot = row.delivery_start.hour * 2 + row.delivery_start.minute // 30 + 1
    return (
        row.delivery_start,
        row.delivery_start.date(),
        slot,
        row.system_price_yen_per_kwh,
        row.sell_500_mw_price_yen_per_kwh,
        row.buy_500_mw_price_yen_per_kwh,
        row.sell_1000_mw_price_yen_per_kwh,
        row.buy_1000_mw_price_yen_per_kwh,
        row.sell_5000_mw_price_yen_per_kwh,
        row.buy_5000_mw_price_yen_per_kwh,
        None,
        row.available_at_assumed,
        row.availability_basis,
        snapshot_id,
    )


def append_price_sensitivity(
    path: Path,
    table: PriceSensitivityTable,
    records: list[SourceRecord],
) -> None:
    """Add sensitivity input metadata and half-hour values in one transaction."""
    snapshot_ids = {record.fiscal_year: _snapshot_id(record) for record in records}
    query_begin = "BEGIN TRANSACTION;"
    query_commit = "COMMIT;"
    query_rollback = "ROLLBACK;"
    query_create = """
        CREATE TABLE silver.price_sensitivity_interval (
            delivery_start TIMESTAMPTZ PRIMARY KEY
            , delivery_date DATE NOT NULL
            , slot SMALLINT NOT NULL CHECK (slot BETWEEN 1 AND 48)
            , source_system_price_yen_per_kwh DOUBLE NOT NULL
            , sell_500_mw_price_yen_per_kwh DOUBLE NOT NULL
            , buy_500_mw_price_yen_per_kwh DOUBLE NOT NULL
            , sell_1000_mw_price_yen_per_kwh DOUBLE NOT NULL
            , buy_1000_mw_price_yen_per_kwh DOUBLE NOT NULL
            , sell_5000_mw_price_yen_per_kwh DOUBLE NOT NULL
            , buy_5000_mw_price_yen_per_kwh DOUBLE NOT NULL
            , available_at TIMESTAMPTZ
            , available_at_assumed TIMESTAMPTZ NOT NULL
            , availability_basis VARCHAR NOT NULL
            , source_snapshot_id VARCHAR NOT NULL
        )
        ;
    """
    query_insert_snapshot = """
        INSERT INTO
            bronze.source_snapshot (
                snapshot_id
                , provider
                , dataset
                , period_label
                , fiscal_year
                , filename
                , sha256
                , byte_count
                , row_count
                , source_url
                , release_timestamp_status
                , downloaded_at
            )
        VALUES
            (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ;
    """
    query_insert_intervals = """
        INSERT INTO
            silver.price_sensitivity_interval (
                delivery_start
                , delivery_date
                , slot
                , source_system_price_yen_per_kwh
                , sell_500_mw_price_yen_per_kwh
                , buy_500_mw_price_yen_per_kwh
                , sell_1000_mw_price_yen_per_kwh
                , buy_1000_mw_price_yen_per_kwh
                , sell_5000_mw_price_yen_per_kwh
                , buy_5000_mw_price_yen_per_kwh
                , available_at
                , available_at_assumed
                , availability_basis
                , source_snapshot_id
            )
        VALUES
            (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ;
    """
    connection = duckdb.connect(str(path))
    try:
        connection.execute(query_begin)
        connection.execute(query_create)
        connection.executemany(
            query_insert_snapshot,
            [
                (
                    snapshot_ids[record.fiscal_year],
                    "JEPX",
                    "price_sensitivity",
                    f"FY{record.fiscal_year}",
                    record.fiscal_year,
                    record.filename,
                    record.sha256,
                    record.bytes,
                    record.rows,
                    "https://www.jepx.jp/electricpower/market-data/spot/virtualprice.html",
                    "unavailable_in_source",
                    None,
                )
                for record in records
            ],
        )
        connection.executemany(
            query_insert_intervals,
            [
                _interval_values(row, snapshot_ids[_fiscal_year(row.delivery_start)])
                for row in table.intervals
            ],
        )
        connection.execute(query_commit)
    except Exception:
        connection.execute(query_rollback)
        raise
    finally:
        connection.close()
