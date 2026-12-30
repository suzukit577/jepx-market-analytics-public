"""Validate cross-layer market warehouse contracts before publication."""

from __future__ import annotations

from pathlib import Path

import duckdb

from jepx_market_analytics.warehouse.contract import (
    WAREHOUSE_CONTRACT_VERSION,
    WarehouseCheck,
    WarehouseValidationReport,
)

_REQUIRED_RELATIONS = (
    ("bronze", "source_snapshot", "BASE TABLE"),
    ("silver", "market_interval", "BASE TABLE"),
    ("silver", "price_sensitivity_interval", "BASE TABLE"),
    ("silver", "interconnector_flow_interval", "BASE TABLE"),
    ("reference", "interconnector_boundary", "BASE TABLE"),
    ("reference", "interconnector_boundary_area", "BASE TABLE"),
    ("reference", "interconnector_market_parameter", "BASE TABLE"),
    ("gold", "area_price", "VIEW"),
    ("gold", "daily_market", "VIEW"),
    ("gold", "price_sensitivity", "VIEW"),
    ("gold", "daily_price_sensitivity", "VIEW"),
    ("gold", "interconnector_market_interval", "VIEW"),
    ("gold", "interconnector_market_state", "VIEW"),
)


def _scalar(connection: duckdb.DuckDBPyConnection, query: str) -> int:
    """Execute an integer check query and reject an empty result."""
    row = connection.execute(query).fetchone()
    if row is None or row[0] is None:
        raise ValueError("Warehouse validation query returned no scalar value.")
    return int(row[0])


def _relation_checks(connection: duckdb.DuckDBPyConnection) -> list[WarehouseCheck]:
    """Check for required relations and distinguish tables from views."""
    query = """
        SELECT
            table_type
        FROM
            information_schema.tables
        WHERE
            table_schema = ?
            AND table_name = ?
        ;
    """
    checks = []
    # Include relation type because tables and views with identical names have different update
    # responsibilities.
    for schema, name, expected_kind in _REQUIRED_RELATIONS:
        row = connection.execute(query, (schema, name)).fetchone()
        observed = "missing" if row is None else str(row[0])
        checks.append(
            WarehouseCheck(
                name=f"relation:{schema}.{name}",
                expectation=expected_kind,
                observed=observed,
                passed=observed == expected_kind,
            )
        )
    return checks


def _content_checks(connection: duckdb.DuckDBPyConnection) -> list[WarehouseCheck]:
    """Verify lineage, granularity, counts and reference consistency across layers."""
    query_snapshot_count = "SELECT count(*) FROM bronze.source_snapshot;"
    query_market_count = "SELECT count(*) FROM silver.market_interval;"
    query_sensitivity_count = "SELECT count(*) FROM silver.price_sensitivity_interval;"
    query_area_price_count = "SELECT count(*) FROM gold.area_price;"
    query_incomplete_market_days = """
        SELECT
            count(*)
        FROM (
            SELECT
                delivery_date
            FROM
                silver.market_interval
            GROUP BY
                delivery_date
            HAVING
                count(*) <> 48
                OR count(DISTINCT slot) <> 48
                OR min(slot) <> 1
                OR max(slot) <> 48
        ) AS invalid_day
        ;
    """
    query_market_sensitivity_mismatch = """
        SELECT
            count(*)
        FROM
            silver.market_interval AS market
        FULL OUTER JOIN
            silver.price_sensitivity_interval AS sensitivity
        ON
            market.delivery_start = sensitivity.delivery_start
        WHERE
            market.delivery_start IS NULL
            OR sensitivity.delivery_start IS NULL
        ;
    """
    query_lineage_orphans = """
        SELECT
            count(*)
        FROM (
            SELECT
                market.source_snapshot_id
            FROM
                silver.market_interval AS market
            LEFT JOIN
                bronze.source_snapshot AS source
            ON
                market.source_snapshot_id = source.snapshot_id
            WHERE
                source.snapshot_id IS NULL
            UNION ALL
            SELECT
                sensitivity.source_snapshot_id
            FROM
                silver.price_sensitivity_interval AS sensitivity
            LEFT JOIN
                bronze.source_snapshot AS source
            ON
                sensitivity.source_snapshot_id = source.snapshot_id
            WHERE
                source.snapshot_id IS NULL
            UNION ALL
            SELECT
                flow.source_snapshot_id
            FROM
                silver.interconnector_flow_interval AS flow
            LEFT JOIN
                bronze.source_snapshot AS source
            ON
                flow.source_snapshot_id = source.snapshot_id
            WHERE
                source.snapshot_id IS NULL
        ) AS orphan
        ;
    """
    query_boundary_count_mismatch = """
        SELECT
            count(*)
        FROM
            reference.interconnector_boundary AS boundary
        LEFT JOIN (
            SELECT
                interconnector_code
                , count(*) FILTER (WHERE boundary_side = 'source') AS source_count
                , count(*) FILTER (WHERE boundary_side = 'sink') AS sink_count
            FROM
                reference.interconnector_boundary_area
            GROUP BY
                interconnector_code
        ) AS area
        ON
            boundary.interconnector_code = area.interconnector_code
        WHERE
            coalesce(area.source_count, 0) <> boundary.forward_source_area_count
            OR coalesce(area.sink_count, 0) <> boundary.forward_sink_area_count
        ;
    """
    query_invalid_parameter = """
        SELECT
            count(*)
        FROM
            reference.interconnector_market_parameter
        WHERE
            basis_tolerance_yen_per_kwh < 0.0
            OR congestion_threshold <= 0.0
            OR congestion_threshold > 1.0
        ;
    """
    query_parameter_count = "SELECT count(*) FROM reference.interconnector_market_parameter;"
    query_invalid_interconnector_aggregation = """
        SELECT
            count(*)
        FROM
            gold.interconnector_market_interval
        WHERE
            observation_count NOT BETWEEN 1 AND 6
            OR actual_flow_count NOT BETWEEN 0 AND observation_count
            OR planned_flow_count NOT BETWEEN 0 AND observation_count
            OR planned_capacity_count NOT BETWEEN 0 AND observation_count
        ;
    """
    query_unmapped_interconnector = """
        SELECT
            count(*)
        FROM
            gold.interconnector_market_interval AS flow
        LEFT JOIN
            reference.interconnector_boundary AS boundary
        ON
            flow.interconnector_code = boundary.interconnector_code
        WHERE
            boundary.interconnector_code IS NULL
        ;
    """

    # Count failures independently so each check has a specific diagnostic.
    snapshots = _scalar(connection, query_snapshot_count)
    market = _scalar(connection, query_market_count)
    sensitivity = _scalar(connection, query_sensitivity_count)
    area_prices = _scalar(connection, query_area_price_count)
    incomplete_days = _scalar(connection, query_incomplete_market_days)
    unmatched_intervals = _scalar(connection, query_market_sensitivity_mismatch)
    lineage_orphans = _scalar(connection, query_lineage_orphans)
    boundary_mismatches = _scalar(connection, query_boundary_count_mismatch)
    parameter_count = _scalar(connection, query_parameter_count)
    invalid_parameters = _scalar(connection, query_invalid_parameter)
    invalid_aggregations = _scalar(connection, query_invalid_interconnector_aggregation)
    unmapped_interconnectors = _scalar(connection, query_unmapped_interconnector)
    return [
        WarehouseCheck("bronze_nonempty", "> 0", snapshots, snapshots > 0),
        WarehouseCheck("silver_market_nonempty", "> 0", market, market > 0),
        WarehouseCheck(
            "market_sensitivity_row_count",
            f"{market}",
            sensitivity,
            sensitivity == market,
        ),
        WarehouseCheck(
            "area_price_row_count",
            f"{market * 9}",
            area_prices,
            # Check that each Gold market slot includes all nine areas.
            area_prices == market * 9,
        ),
        WarehouseCheck(
            "complete_market_days",
            "0 incomplete days",
            incomplete_days,
            incomplete_days == 0,
        ),
        WarehouseCheck(
            "market_sensitivity_keys",
            "0 unmatched intervals",
            unmatched_intervals,
            unmatched_intervals == 0,
        ),
        WarehouseCheck(
            "silver_bronze_lineage",
            "0 orphan rows",
            lineage_orphans,
            lineage_orphans == 0,
        ),
        WarehouseCheck(
            "reference_boundary_area_counts",
            "0 mismatched boundaries",
            boundary_mismatches,
            boundary_mismatches == 0,
        ),
        WarehouseCheck(
            "reference_parameter_count",
            "1 parameter row",
            parameter_count,
            parameter_count == 1,
        ),
        WarehouseCheck(
            "reference_parameter_range",
            "0 invalid rows",
            invalid_parameters,
            invalid_parameters == 0,
        ),
        WarehouseCheck(
            "interconnector_aggregation_counts",
            "0 invalid rows",
            invalid_aggregations,
            invalid_aggregations == 0,
        ),
        WarehouseCheck(
            "interconnector_reference_coverage",
            "0 unmapped rows",
            unmapped_interconnectors,
            unmapped_interconnectors == 0,
        ),
    ]


def inspect_market_warehouse(path: Path) -> WarehouseValidationReport:
    """Check required publication contracts without modifying the built DuckDB."""
    try:
        with duckdb.connect(str(path), read_only=True) as connection:
            relation_checks = _relation_checks(connection)
            # Report missing relations before subsequent SQL produces a binder error.
            if any(not check.passed for check in relation_checks):
                checks = tuple(relation_checks)
            else:
                checks = tuple([*relation_checks, *_content_checks(connection)])
    except duckdb.Error as exc:
        raise ValueError(f"Cannot validate market warehouse: {exc}") from exc
    return WarehouseValidationReport(
        warehouse_contract_version=WAREHOUSE_CONTRACT_VERSION,
        passed=all(check.passed for check in checks),
        checks=checks,
    )
