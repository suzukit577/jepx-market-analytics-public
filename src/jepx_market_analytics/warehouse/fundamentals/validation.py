"""Validate relations, granularity and lineage for the fundamentals extension."""

from __future__ import annotations

from pathlib import Path

import duckdb


def _scalar(connection: duckdb.DuckDBPyConnection, query: str) -> int:
    """Read one integer from a validation query."""
    row = connection.execute(query).fetchone()
    if row is None or row[0] is None:
        raise ValueError("Fundamentals validation returned no scalar value.")
    return int(row[0])


def inspect_fundamentals(database: Path) -> dict[str, object]:
    """Check the extended DuckDB read-only and return publication eligibility and measurements."""
    checks: list[dict[str, object]] = []
    relations = (
        ("silver", "area_demand_hour", "BASE TABLE"),
        ("silver", "unit_generation_interval", "BASE TABLE"),
        ("silver", "weather_observation_hour", "BASE TABLE"),
        ("silver", "fuel_import_month", "BASE TABLE"),
        ("gold", "area_generation_mix_interval", "VIEW"),
        ("gold", "area_fundamentals_interval", "VIEW"),
        ("gold", "daily_area_fundamentals", "VIEW"),
        ("gold", "monthly_fuel_market", "VIEW"),
    )
    query_relation = """
        SELECT
            table_type
        FROM
            information_schema.tables
        WHERE
            table_schema = ?
            AND table_name = ?
        ;
    """
    with duckdb.connect(str(database), read_only=True) as connection:
        # Include relation type because tables and views with identical names have different update
        # responsibilities.
        for schema, name, expected in relations:
            row = connection.execute(query_relation, (schema, name)).fetchone()
            relation_observed = "missing" if row is None else str(row[0])
            checks.append(
                {
                    "name": f"relation:{schema}.{name}",
                    "expectation": expected,
                    "observed": relation_observed,
                    "passed": relation_observed == expected,
                }
            )
        # Stop on missing relations before subsequent SQL produces a less specific binder error.
        if any(check["passed"] is not True for check in checks):
            return {"passed": False, "checks": checks}

        queries: tuple[tuple[str, str, str, str], ...] = (
            (
                "demand_nonempty",
                "> 0",
                "SELECT count(*) FROM silver.area_demand_hour;",
                "positive",
            ),
            (
                "generation_nonempty",
                "> 0",
                "SELECT count(*) FROM silver.unit_generation_interval;",
                "positive",
            ),
            (
                "weather_nonempty",
                "> 0",
                "SELECT count(*) FROM silver.weather_observation_hour;",
                "positive",
            ),
            (
                "fuel_import_nonempty",
                "> 0",
                "SELECT count(*) FROM silver.fuel_import_month;",
                "positive",
            ),
            (
                "complete_demand_days",
                "0 incomplete days",
                """
                    SELECT count(*) FROM (
                        SELECT CAST(timezone('Asia/Tokyo', delivery_start) AS DATE)
                            AS delivery_date, area_id
                        FROM silver.area_demand_hour
                        GROUP BY delivery_date, area_id
                        HAVING count(*) <> 24
                    ) AS invalid_day;
                """,
                "zero",
            ),
            (
                "complete_generation_units",
                "0 incomplete unit-days",
                """
                    SELECT count(*) FROM (
                        SELECT CAST(timezone('Asia/Tokyo', delivery_start) AS DATE)
                            AS delivery_date
                            , plant_code, plant_name, unit_name
                        FROM silver.unit_generation_interval
                        GROUP BY delivery_date, plant_code, plant_name, unit_name
                        HAVING count(*) <> 48 OR count(DISTINCT slot) <> 48
                    ) AS invalid_unit_day;
                """,
                "zero",
            ),
            (
                "fundamentals_lineage",
                "0 orphan rows",
                """
                    SELECT count(*) FROM (
                        SELECT source_snapshot_id FROM silver.area_demand_hour
                        UNION ALL
                        SELECT source_snapshot_id FROM silver.unit_generation_interval
                        UNION ALL
                        SELECT source_snapshot_id FROM silver.weather_observation_hour
                        UNION ALL
                        SELECT source_snapshot_id FROM silver.fuel_import_month
                    ) AS value
                    LEFT JOIN bronze.source_snapshot AS source
                        ON value.source_snapshot_id = source.snapshot_id
                    WHERE source.snapshot_id IS NULL;
                """,
                "zero",
            ),
            (
                "gold_market_coverage",
                "> 0",
                """
                    SELECT count(*) FROM gold.area_fundamentals_interval
                    WHERE area_id = 'tokyo' AND demand_mwh_per_hour IS NOT NULL;
                """,
                "positive",
            ),
        )
        # Distinguish nonempty and complete data explicitly without assuming a missingness
        # tolerance.
        for name, expectation, query, rule in queries:
            count_observed = _scalar(connection, query)
            checks.append(
                {
                    "name": name,
                    "expectation": expectation,
                    "observed": count_observed,
                    "passed": count_observed > 0 if rule == "positive" else count_observed == 0,
                }
            )
    return {"passed": all(check["passed"] is True for check in checks), "checks": checks}
