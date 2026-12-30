"""Store validated interconnector directions in the DuckDB Reference layer."""

from __future__ import annotations

from pathlib import Path

import duckdb

from jepx_market_analytics.warehouse.interconnector.mapping_config import (
    InterconnectorMappingConfig,
)


def append_interconnector_boundaries(path: Path, config: InterconnectorMappingConfig) -> None:
    """Create reference tables by boundary and by area on each boundary side."""
    query_create_boundary = """
        CREATE TABLE reference.interconnector_boundary (
            interconnector_code VARCHAR PRIMARY KEY
            , boundary_label VARCHAR NOT NULL
            , boundary_kind VARCHAR NOT NULL
            , forward_source_area_count SMALLINT NOT NULL
            , forward_sink_area_count SMALLINT NOT NULL
        )
        ;
    """
    query_create_area = """
        CREATE TABLE reference.interconnector_boundary_area (
            interconnector_code VARCHAR NOT NULL
            , boundary_side VARCHAR NOT NULL
            , area_id VARCHAR NOT NULL
            , PRIMARY KEY (interconnector_code, boundary_side, area_id)
        )
        ;
    """
    query_insert_boundary = """
        INSERT INTO
            reference.interconnector_boundary (
                interconnector_code
                , boundary_label
                , boundary_kind
                , forward_source_area_count
                , forward_sink_area_count
            )
        VALUES
            (?, ?, ?, ?, ?)
        ;
    """
    query_insert_area = """
        INSERT INTO
            reference.interconnector_boundary_area (
                interconnector_code
                , boundary_side
                , area_id
            )
        VALUES
            (?, ?, ?)
        ;
    """
    boundary_rows = [
        (
            item.code,
            item.label,
            item.kind,
            len(item.forward_source_areas),
            len(item.forward_sink_areas),
        )
        for item in config.boundaries
    ]
    area_rows = [
        (item.code, side, area)
        for item in config.boundaries
        for side, areas in (
            ("source", item.forward_source_areas),
            ("sink", item.forward_sink_areas),
        )
        for area in areas
    ]
    query_begin = "BEGIN TRANSACTION;"
    query_commit = "COMMIT;"
    query_rollback = "ROLLBACK;"
    with duckdb.connect(str(path)) as connection:
        connection.execute(query_begin)
        try:
            # Publish both tables together because they represent the same configuration.
            connection.execute(query_create_boundary)
            connection.execute(query_create_area)
            connection.executemany(query_insert_boundary, boundary_rows)
            connection.executemany(query_insert_area, area_rows)
            connection.execute(query_commit)
        except Exception:
            connection.execute(query_rollback)
            raise
