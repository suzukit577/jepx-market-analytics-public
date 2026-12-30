"""Add monthly area supply and demand snapshots cleared for use to the market DuckDB."""

from __future__ import annotations

from pathlib import Path

import duckdb

from jepx_market_analytics.data.area_energy import AreaEnergyInterval, AreaEnergySnapshot


def area_energy_snapshot_id(snapshot: AreaEnergySnapshot) -> str:
    """Identify a monthly ZIP by contents independently of machine paths."""
    provider = snapshot.provider.lower().replace(" ", "-")
    return f"{provider}:area_energy:{snapshot.year_month}:{snapshot.sha256[:16]}"


def _interval_values(
    interval: AreaEnergyInterval, snapshot: AreaEnergySnapshot, snapshot_id: str
) -> tuple[object, ...]:
    """Map one half-hour value to the fixed table column order."""
    return (
        snapshot_id,
        interval.source_file,
        interval.series,
        snapshot.area_id,
        interval.delivery_start,
        interval.delivery_start.date(),
        interval.delivery_end,
        interval.slot,
        interval.demand_mwh,
        interval.generation_mwh,
        interval.wind_solar_mwh,
        interval.source_updated_at,
        interval.available_at,
        interval.availability_basis,
        snapshot.downloaded_at,
    )


def append_area_energy_snapshot(path: Path, snapshot: AreaEnergySnapshot) -> None:
    """Insert Bronze snapshot records and Silver half-hourly balances in one transaction."""
    snapshot_id = area_energy_snapshot_id(snapshot)
    query_begin = "BEGIN TRANSACTION;"
    query_commit = "COMMIT;"
    query_rollback = "ROLLBACK;"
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
    query_create_intervals = """
        CREATE TABLE silver.area_energy_interval (
            source_snapshot_id VARCHAR NOT NULL
            , source_file VARCHAR NOT NULL
            , series VARCHAR NOT NULL CHECK (series IN ('actual', 'forecast', 'bg_plan'))
            , area_id VARCHAR NOT NULL
            , delivery_start TIMESTAMPTZ NOT NULL
            , delivery_date DATE NOT NULL
            , delivery_end TIMESTAMPTZ NOT NULL
            , slot SMALLINT NOT NULL CHECK (slot BETWEEN 1 AND 48)
            , demand_mwh DOUBLE NOT NULL
            , generation_mwh DOUBLE NOT NULL
            , wind_solar_mwh DOUBLE NOT NULL
            , source_updated_at TIMESTAMPTZ NOT NULL
            , available_at TIMESTAMPTZ
            , availability_basis VARCHAR NOT NULL
            , ingested_at TIMESTAMPTZ NOT NULL
            , PRIMARY KEY (source_snapshot_id, series, delivery_start)
        )
        ;
    """
    query_insert_intervals = """
        INSERT INTO
            silver.area_energy_interval (
                source_snapshot_id
                , source_file
                , series
                , area_id
                , delivery_start
                , delivery_date
                , delivery_end
                , slot
                , demand_mwh
                , generation_mwh
                , wind_solar_mwh
                , source_updated_at
                , available_at
                , availability_basis
                , ingested_at
            )
        VALUES
            (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ;
    """
    connection = duckdb.connect(str(path))
    try:
        # Commit the input register and all series together to prevent partial months.
        connection.execute(query_begin)
        connection.execute(
            query_insert_snapshot,
            (
                snapshot_id,
                snapshot.provider,
                snapshot.dataset,
                snapshot.year_month,
                None,
                snapshot.filename,
                snapshot.sha256,
                snapshot.bytes,
                len(snapshot.intervals),
                "urn:local:authorized-area-energy",
                "source_updated_at_per_daily_extract",
                snapshot.downloaded_at,
            ),
        )
        connection.execute(query_create_intervals)
        connection.executemany(
            query_insert_intervals,
            [_interval_values(row, snapshot, snapshot_id) for row in snapshot.intervals],
        )
        connection.execute(query_commit)
    except Exception:
        connection.execute(query_rollback)
        raise
    finally:
        connection.close()
