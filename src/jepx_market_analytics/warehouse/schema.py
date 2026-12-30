"""Create Bronze, Silver, Reference and Gold schemas and core market tables."""

from __future__ import annotations

import duckdb


def create_market_schema(connection: duckdb.DuckDBPyConnection) -> None:
    """Create empty schemas, the input register and half-hour tables for one build."""
    query_create_bronze = "CREATE SCHEMA bronze;"
    query_create_silver = "CREATE SCHEMA silver;"
    query_create_reference = "CREATE SCHEMA reference;"
    query_create_gold = "CREATE SCHEMA gold;"
    query_create_source_snapshot = """
        CREATE TABLE bronze.source_snapshot (
            snapshot_id VARCHAR PRIMARY KEY
            , provider VARCHAR NOT NULL
            , dataset VARCHAR NOT NULL
            , period_label VARCHAR NOT NULL
            , fiscal_year INTEGER
            , filename VARCHAR NOT NULL
            , sha256 VARCHAR NOT NULL
            , byte_count BIGINT NOT NULL
            , row_count BIGINT NOT NULL
            , source_url VARCHAR NOT NULL
            , release_timestamp_status VARCHAR NOT NULL
            , downloaded_at TIMESTAMPTZ
        )
        ;
    """
    query_create_market_interval = """
        CREATE TABLE silver.market_interval (
            delivery_start TIMESTAMPTZ PRIMARY KEY
            , delivery_date DATE NOT NULL
            , slot SMALLINT NOT NULL CHECK (slot BETWEEN 1 AND 48)
            , sell_bid_mwh DOUBLE NOT NULL
            , buy_bid_mwh DOUBLE NOT NULL
            , matched_mwh DOUBLE NOT NULL
            , system_price_yen_per_kwh DOUBLE NOT NULL
            , hokkaido_price_yen_per_kwh DOUBLE NOT NULL
            , tohoku_price_yen_per_kwh DOUBLE NOT NULL
            , tokyo_price_yen_per_kwh DOUBLE NOT NULL
            , chubu_price_yen_per_kwh DOUBLE NOT NULL
            , hokuriku_price_yen_per_kwh DOUBLE NOT NULL
            , kansai_price_yen_per_kwh DOUBLE NOT NULL
            , chugoku_price_yen_per_kwh DOUBLE NOT NULL
            , shikoku_price_yen_per_kwh DOUBLE NOT NULL
            , kyushu_price_yen_per_kwh DOUBLE NOT NULL
            , block_sell_bid_mwh DOUBLE NOT NULL
            , block_sell_matched_mwh DOUBLE NOT NULL
            , block_buy_bid_mwh DOUBLE NOT NULL
            , block_buy_matched_mwh DOUBLE NOT NULL
            , available_at TIMESTAMPTZ
            , available_at_assumed TIMESTAMPTZ NOT NULL
            , availability_basis VARCHAR NOT NULL
            , source_snapshot_id VARCHAR NOT NULL
        )
        ;
    """

    # Run one SQL statement at a time for connections that disallow batches.
    connection.execute(query_create_bronze)
    connection.execute(query_create_silver)
    connection.execute(query_create_reference)
    connection.execute(query_create_gold)
    connection.execute(query_create_source_snapshot)
    connection.execute(query_create_market_interval)
