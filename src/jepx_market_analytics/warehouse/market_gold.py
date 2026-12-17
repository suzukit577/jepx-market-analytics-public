"""JEPXのSilverテーブルから公開・ローカル共通のGoldビューを作る"""

from __future__ import annotations

from pathlib import Path

import duckdb


def create_market_views(path: Path) -> None:
    """日次市場集計とエリア価格の縦持ちビューを同じ版として作る"""
    query_begin = "BEGIN TRANSACTION;"
    query_commit = "COMMIT;"
    query_rollback = "ROLLBACK;"
    query_daily_market = """
        CREATE VIEW gold.daily_market AS
        SELECT
            delivery_date
            , count(*) AS interval_count
            , avg(system_price_yen_per_kwh) AS mean_system_price_yen_per_kwh
            , max(system_price_yen_per_kwh) AS max_system_price_yen_per_kwh
            , avg(matched_mwh) AS mean_matched_mwh
            , max(greatest(
                abs(hokkaido_price_yen_per_kwh - system_price_yen_per_kwh)
                , abs(tohoku_price_yen_per_kwh - system_price_yen_per_kwh)
                , abs(tokyo_price_yen_per_kwh - system_price_yen_per_kwh)
                , abs(chubu_price_yen_per_kwh - system_price_yen_per_kwh)
                , abs(hokuriku_price_yen_per_kwh - system_price_yen_per_kwh)
                , abs(kansai_price_yen_per_kwh - system_price_yen_per_kwh)
                , abs(chugoku_price_yen_per_kwh - system_price_yen_per_kwh)
                , abs(shikoku_price_yen_per_kwh - system_price_yen_per_kwh)
                , abs(kyushu_price_yen_per_kwh - system_price_yen_per_kwh)
            )) AS max_abs_area_basis_yen_per_kwh
        FROM
            silver.market_interval
        GROUP BY
            delivery_date
        ;
    """
    query_area_price = """
        CREATE VIEW gold.area_price AS
        SELECT
            delivery_start
            , delivery_date
            , slot
            , replace(area_column, '_price_yen_per_kwh', '') AS area_id
            , area_price_yen_per_kwh
        FROM
            silver.market_interval
        UNPIVOT (
            area_price_yen_per_kwh FOR area_column IN (
                hokkaido_price_yen_per_kwh
                , tohoku_price_yen_per_kwh
                , tokyo_price_yen_per_kwh
                , chubu_price_yen_per_kwh
                , hokuriku_price_yen_per_kwh
                , kansai_price_yen_per_kwh
                , chugoku_price_yen_per_kwh
                , shikoku_price_yen_per_kwh
                , kyushu_price_yen_per_kwh
            )
        )
        ;
    """
    connection = duckdb.connect(str(path))
    try:
        # 両viewは後段の市場状態計算が同時に参照するため、1つのtransactionで公開する
        connection.execute(query_begin)
        connection.execute(query_daily_market)
        connection.execute(query_area_price)
        connection.execute(query_commit)
    except Exception:
        connection.execute(query_rollback)
        raise
    finally:
        connection.close()
