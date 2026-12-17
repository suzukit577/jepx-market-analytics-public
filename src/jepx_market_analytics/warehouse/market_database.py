"""検査済みのJEPX市場30分値から、持ち運べるDuckDBを構築する"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import duckdb

from jepx_market_analytics.data.contracts import SourceRecord
from jepx_market_analytics.data.market import MarketInterval, MarketTable
from jepx_market_analytics.warehouse.schema import create_market_schema


def _snapshot_id(record: SourceRecord) -> str:
    """端末固有のパスを含めず、入力版を識別するキーを作る"""
    return f"jepx:spot_summary:fy{record.fiscal_year}:{record.sha256[:16]}"


def _fiscal_year(delivery: datetime) -> int:
    """受渡時刻を、4月から翌3月までのJEPX年度へ対応付ける"""
    return delivery.year if delivery.month >= 4 else delivery.year - 1


def _interval_values(row: MarketInterval, snapshot_id: str) -> tuple[object, ...]:
    """市場データの1行を、固定したテーブルの列順へ変換する"""
    slot = row.delivery_start.hour * 2 + row.delivery_start.minute // 30 + 1
    return (
        row.delivery_start,
        row.delivery_start.date(),
        slot,
        row.sell_bid_mwh,
        row.buy_bid_mwh,
        row.matched_mwh,
        row.system_price_yen_per_kwh,
        row.hokkaido_price_yen_per_kwh,
        row.tohoku_price_yen_per_kwh,
        row.tokyo_price_yen_per_kwh,
        row.chubu_price_yen_per_kwh,
        row.hokuriku_price_yen_per_kwh,
        row.kansai_price_yen_per_kwh,
        row.chugoku_price_yen_per_kwh,
        row.shikoku_price_yen_per_kwh,
        row.kyushu_price_yen_per_kwh,
        row.block_sell_bid_mwh,
        row.block_sell_matched_mwh,
        row.block_buy_bid_mwh,
        row.block_buy_matched_mwh,
        None,
        row.available_at_assumed,
        "assumed_delivery_day_start",
        snapshot_id,
    )


def build_market_database(path: Path, table: MarketTable, records: list[SourceRecord]) -> None:
    """新しいDuckDBへBronzeの入力台帳とSilverの市場30分値を作る"""
    if path.exists():
        raise ValueError(f"Refusing to replace existing database {path.name}.")
    snapshot_ids = {record.fiscal_year: _snapshot_id(record) for record in records}
    query_begin = "BEGIN TRANSACTION;"
    query_commit = "COMMIT;"
    query_rollback = "ROLLBACK;"
    query_insert_snapshots = """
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
            silver.market_interval (
                delivery_start
                , delivery_date
                , slot
                , sell_bid_mwh
                , buy_bid_mwh
                , matched_mwh
                , system_price_yen_per_kwh
                , hokkaido_price_yen_per_kwh
                , tohoku_price_yen_per_kwh
                , tokyo_price_yen_per_kwh
                , chubu_price_yen_per_kwh
                , hokuriku_price_yen_per_kwh
                , kansai_price_yen_per_kwh
                , chugoku_price_yen_per_kwh
                , shikoku_price_yen_per_kwh
                , kyushu_price_yen_per_kwh
                , block_sell_bid_mwh
                , block_sell_matched_mwh
                , block_buy_bid_mwh
                , block_buy_matched_mwh
                , available_at
                , available_at_assumed
                , availability_basis
                , source_snapshot_id
            )
        VALUES
            (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ;
    """
    connection = duckdb.connect(str(path))
    try:
        # テーブル作成と2つの挿入を1つのトランザクションにまとめ、入力版が混在した状態を残さない
        connection.execute(query_begin)
        create_market_schema(connection)
        connection.executemany(
            query_insert_snapshots,
            [
                (
                    snapshot_ids[record.fiscal_year],
                    "JEPX",
                    "spot_summary",
                    f"FY{record.fiscal_year}",
                    record.fiscal_year,
                    record.filename,
                    record.sha256,
                    record.bytes,
                    record.rows,
                    "https://www.jepx.jp/electricpower/market-data/spot/",
                    "unavailable_in_source",
                    None,
                )
                for record in records
            ],
        )
        # DuckDBはスキーマ間の外部キーに対応しないため、入力IDは同じトランザクションで
        # 検査済みの取得記録から生成し、結合できることを統合テストでも確認する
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
