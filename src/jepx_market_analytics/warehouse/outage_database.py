"""Append one normalized HJKS outage snapshot to the market DuckDB."""

from __future__ import annotations

from pathlib import Path

import duckdb

from jepx_market_analytics.data.outage import OutageEvent, OutageSnapshot


def outage_snapshot_id(snapshot: OutageSnapshot) -> str:
    """Identify the input version independently of machine paths."""
    return f"hjks:outages:{snapshot.sha256[:16]}"


def _event_values(
    event: OutageEvent, snapshot: OutageSnapshot, snapshot_id: str
) -> tuple[object, ...]:
    """Map one outage revision to the fixed table column order."""
    return (
        snapshot_id,
        event.source_row_number,
        event.area_id,
        event.operator,
        event.plant_code,
        event.plant_name,
        event.generation_type,
        event.unit_name,
        event.capacity_mw,
        event.outage_type,
        event.classification,
        event.reduction_mw,
        event.outage_start,
        event.recovery_outlook,
        event.recovery_scheduled_date,
        event.reason,
        event.last_updated_at,
        snapshot.downloaded_at,
    )


def append_outage_snapshot(path: Path, snapshot: OutageSnapshot) -> None:
    """Append the Bronze register and every Silver revision in one operation."""
    snapshot_id = outage_snapshot_id(snapshot)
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
    query_create_outage_event = """
        CREATE TABLE silver.unit_outage_event (
            source_snapshot_id VARCHAR NOT NULL
            , source_row_number INTEGER NOT NULL
            , area_id VARCHAR NOT NULL
            , operator VARCHAR NOT NULL
            , plant_code VARCHAR NOT NULL
            , plant_name VARCHAR NOT NULL
            , generation_type VARCHAR
            , unit_name VARCHAR NOT NULL
            , capacity_mw DOUBLE NOT NULL
            , outage_type VARCHAR NOT NULL
            , classification VARCHAR
            , reduction_mw DOUBLE
            , outage_start TIMESTAMPTZ NOT NULL
            , recovery_outlook BOOLEAN NOT NULL
            , recovery_scheduled_date DATE
            , reason VARCHAR
            , last_updated_at TIMESTAMPTZ NOT NULL
            , ingested_at TIMESTAMPTZ NOT NULL
            , PRIMARY KEY (source_snapshot_id, source_row_number)
        )
        ;
    """
    query_insert_events = """
        INSERT INTO
            silver.unit_outage_event (
                source_snapshot_id
                , source_row_number
                , area_id
                , operator
                , plant_code
                , plant_name
                , generation_type
                , unit_name
                , capacity_mw
                , outage_type
                , classification
                , reduction_mw
                , outage_start
                , recovery_outlook
                , recovery_scheduled_date
                , reason
                , last_updated_at
                , ingested_at
            )
        VALUES
            (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ;
    """
    connection = duckdb.connect(str(path))
    try:
        # Commit input records and outage rows together under the same input ID.
        connection.execute(query_begin)
        connection.execute(
            query_insert_snapshot,
            (
                snapshot_id,
                "JEPX HJKS",
                "outages",
                snapshot.downloaded_at.isoformat(),
                None,
                snapshot.filename,
                snapshot.sha256,
                snapshot.bytes,
                len(snapshot.events),
                "https://hjks.jepx.or.jp/hjks/outages",
                "last_updated_at_per_row",
                snapshot.downloaded_at,
            ),
        )
        connection.execute(query_create_outage_event)
        connection.executemany(
            query_insert_events,
            [_event_values(event, snapshot, snapshot_id) for event in snapshot.events],
        )
        connection.execute(query_commit)
    except Exception:
        connection.execute(query_rollback)
        raise
    finally:
        connection.close()
