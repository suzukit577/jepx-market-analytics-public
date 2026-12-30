"""Build Gold views from local outage data and optional area balances."""

from __future__ import annotations

from pathlib import Path

import duckdb


def create_gold_views(path: Path, *, include_area_energy: bool = False) -> None:
    """Resolve outage revisions and create daily area balance views only when configured."""
    query_begin = "BEGIN TRANSACTION;"
    query_commit = "COMMIT;"
    query_rollback = "ROLLBACK;"
    query_latest_outage = """
        CREATE VIEW gold.latest_unit_outage_event AS
        SELECT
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
        FROM
            (
                SELECT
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
                    , row_number() OVER (
                        PARTITION BY
                            area_id
                            , plant_code
                            , unit_name
                            , outage_start
                        ORDER BY
                            last_updated_at DESC
                            , source_row_number DESC
                    ) AS revision_rank
                FROM
                    silver.unit_outage_event
            )
        WHERE
            revision_rank = 1
        ;
    """
    query_daily_outage_start = """
        CREATE VIEW gold.daily_outage_start AS
        SELECT
            CAST(timezone('Asia/Tokyo', outage_start) AS DATE) AS outage_start_date
            , outage_type
            , count(*) AS event_count
            , sum(coalesce(reduction_mw, capacity_mw)) AS disclosed_impact_mw
        FROM
            gold.latest_unit_outage_event
        GROUP BY
            outage_start_date
            , outage_type
        ;
    """
    query_daily_area_energy = """
        CREATE VIEW gold.daily_area_energy AS
        SELECT
            area_id
            , delivery_date
            , series
            , count(*) AS interval_count
            , sum(demand_mwh) AS demand_mwh
            , sum(generation_mwh) AS generation_mwh
            , sum(wind_solar_mwh) AS wind_solar_mwh
            , max(demand_mwh * 2.0) AS peak_demand_mw
            , sum(wind_solar_mwh) / nullif(sum(generation_mwh), 0.0) AS wind_solar_share
            , count(available_at) AS verified_available_interval_count
        FROM
            silver.area_energy_interval
        GROUP BY
            area_id
            , delivery_date
            , series
        ;
    """
    connection = duckdb.connect(str(path))
    try:
        connection.execute(query_begin)
        # Views keep all revisions in Silver and allow Gold to be rebuilt.
        connection.execute(query_latest_outage)
        connection.execute(query_daily_outage_start)
        if include_area_energy:
            connection.execute(query_daily_area_energy)
        connection.execute(query_commit)
    except Exception:
        connection.execute(query_rollback)
        raise
    finally:
        connection.close()
