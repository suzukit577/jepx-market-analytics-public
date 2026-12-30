"""Create Gold views comparing observed prices and sensitivity."""

from __future__ import annotations

from pathlib import Path

import duckdb


def create_price_sensitivity_views(path: Path) -> None:
    """Join current prices to sensitivity data retaining the original reference price."""
    query_begin = "BEGIN TRANSACTION;"
    query_commit = "COMMIT;"
    query_rollback = "ROLLBACK;"
    query_interval_view = """
        CREATE VIEW gold.price_sensitivity AS
        SELECT
            market.delivery_start
            , market.delivery_date
            , market.slot
            , market.system_price_yen_per_kwh
            , sensitivity.source_system_price_yen_per_kwh
            , sensitivity.source_system_price_yen_per_kwh
                - market.system_price_yen_per_kwh
                AS system_price_difference_yen_per_kwh
            , sensitivity.sell_500_mw_price_yen_per_kwh
                - sensitivity.source_system_price_yen_per_kwh
                AS sell_500_change_yen_per_kwh
            , sensitivity.buy_500_mw_price_yen_per_kwh
                - sensitivity.source_system_price_yen_per_kwh
                AS buy_500_change_yen_per_kwh
            , sensitivity.sell_1000_mw_price_yen_per_kwh
                - sensitivity.source_system_price_yen_per_kwh
                AS sell_1000_change_yen_per_kwh
            , sensitivity.buy_1000_mw_price_yen_per_kwh
                - sensitivity.source_system_price_yen_per_kwh
                AS buy_1000_change_yen_per_kwh
            , sensitivity.sell_5000_mw_price_yen_per_kwh
                - sensitivity.source_system_price_yen_per_kwh
                AS sell_5000_change_yen_per_kwh
            , sensitivity.buy_5000_mw_price_yen_per_kwh
                - sensitivity.source_system_price_yen_per_kwh
                AS buy_5000_change_yen_per_kwh
            , sensitivity.available_at
            , sensitivity.available_at_assumed
            , sensitivity.availability_basis
            , sensitivity.source_snapshot_id
        FROM
            silver.market_interval AS market
        INNER JOIN
            silver.price_sensitivity_interval AS sensitivity
        ON
            market.delivery_start = sensitivity.delivery_start
        ;
    """
    query_daily_view = """
        CREATE VIEW gold.daily_price_sensitivity AS
        SELECT
            delivery_date
            , count(*) AS interval_count
            , avg(abs(system_price_difference_yen_per_kwh))
                AS mean_abs_system_price_difference_yen_per_kwh
            , max(abs(system_price_difference_yen_per_kwh))
                AS max_abs_system_price_difference_yen_per_kwh
            , avg(sell_1000_change_yen_per_kwh) AS mean_sell_1000_change_yen_per_kwh
            , avg(buy_1000_change_yen_per_kwh) AS mean_buy_1000_change_yen_per_kwh
        FROM
            gold.price_sensitivity
        GROUP BY
            delivery_date
        ;
    """
    connection = duckdb.connect(str(path))
    try:
        # Publish both views together to avoid partial updates.
        connection.execute(query_begin)
        connection.execute(query_interval_view)
        connection.execute(query_daily_view)
        connection.execute(query_commit)
    except Exception:
        connection.execute(query_rollback)
        raise
    finally:
        connection.close()
