"""OCCTO連系線潮流の月次固定版を市場DuckDBへ追加する"""

from __future__ import annotations

import csv
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

import duckdb

from jepx_market_analytics.data.interconnector_config import InterconnectorDataConfig
from jepx_market_analytics.data.interconnector_contracts import InterconnectorFlowInterval
from jepx_market_analytics.data.interconnector_source import (
    InterconnectorSourceRecord,
    iter_interconnector_snapshots,
)
from jepx_market_analytics.data.occto import SOURCE_PAGE


def _interval_values(row: InterconnectorFlowInterval, snapshot_id: str) -> tuple[object, ...]:
    """1つの5分値をSilverテーブルの列順へ変換する"""
    return (
        row.interval_start.isoformat(),
        row.market_interval_start.isoformat(),
        row.interval_start.date().isoformat(),
        row.interval_index,
        row.interconnector_code,
        row.interconnector_name,
        row.forward_operating_capacity_mw,
        row.reverse_operating_capacity_mw,
        row.forward_wide_area_adjustment_mw,
        row.reverse_wide_area_adjustment_mw,
        row.forward_margin_mw,
        row.reverse_margin_mw,
        row.forward_available_capacity_mw,
        row.reverse_available_capacity_mw,
        row.forward_planned_flow_mw,
        row.reverse_planned_flow_mw,
        row.actual_flow_mw,
        row.forward_capacity_expansion_mw,
        row.reverse_capacity_expansion_mw,
        "retrieved_snapshot_only",
        snapshot_id,
    )


@contextmanager
def _normalized_interval_csv(
    intervals: tuple[InterconnectorFlowInterval, ...],
    snapshot_id: str,
) -> Iterator[Path]:
    """1か月分をUTF-8の一時CSVへ書き、利用後は成功・失敗を問わず削除する"""
    temporary = NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="",
        prefix="jepx-interconnector-",
        suffix=".csv",
        delete=False,
    )
    path = Path(temporary.name)
    try:
        with temporary:
            writer = csv.writer(temporary)
            writer.writerows(_interval_values(row, snapshot_id) for row in intervals)
        # CP932の元CSVを直接読ませず、Python側で検査した行だけを一括投入する
        yield path
    finally:
        path.unlink(missing_ok=True)


def _snapshot_id(record: InterconnectorSourceRecord) -> str:
    """月とバイト列ハッシュから端末非依存の入力版IDを作る"""
    return f"occto:interconnector_flow:{record.period}:{record.sha256[:16]}"


def _create_table(connection: duckdb.DuckDBPyConnection) -> None:
    """1行を一設備・一5分区間とするSilverテーブルを作る"""
    query = """
        CREATE TABLE silver.interconnector_flow_interval (
            interval_start TIMESTAMPTZ NOT NULL
            , market_interval_start TIMESTAMPTZ NOT NULL
            , delivery_date DATE NOT NULL
            , five_minute_slot SMALLINT NOT NULL CHECK (five_minute_slot BETWEEN 1 AND 288)
            , interconnector_code VARCHAR NOT NULL
            , interconnector_name VARCHAR NOT NULL
            , forward_operating_capacity_mw DOUBLE
            , reverse_operating_capacity_mw DOUBLE
            , forward_wide_area_adjustment_mw DOUBLE
            , reverse_wide_area_adjustment_mw DOUBLE
            , forward_margin_mw DOUBLE
            , reverse_margin_mw DOUBLE
            , forward_available_capacity_mw DOUBLE
            , reverse_available_capacity_mw DOUBLE
            , forward_planned_flow_mw DOUBLE
            , reverse_planned_flow_mw DOUBLE
            , actual_flow_mw DOUBLE
            , forward_capacity_expansion_mw DOUBLE
            , reverse_capacity_expansion_mw DOUBLE
            , availability_basis VARCHAR NOT NULL
            , source_snapshot_id VARCHAR NOT NULL
            , PRIMARY KEY (interconnector_code, interval_start)
        )
        ;
    """
    connection.execute(query)


def _insert_month(
    connection: duckdb.DuckDBPyConnection,
    intervals: tuple[InterconnectorFlowInterval, ...],
    record: InterconnectorSourceRecord,
) -> None:
    """1か月分の入力台帳と検査済み5分値を同じトランザクションへ入れる"""
    snapshot_id = _snapshot_id(record)
    query_snapshot = """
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
    query_intervals = """
        INSERT INTO
            silver.interconnector_flow_interval (
                interval_start
                , market_interval_start
                , delivery_date
                , five_minute_slot
                , interconnector_code
                , interconnector_name
                , forward_operating_capacity_mw
                , reverse_operating_capacity_mw
                , forward_wide_area_adjustment_mw
                , reverse_wide_area_adjustment_mw
                , forward_margin_mw
                , reverse_margin_mw
                , forward_available_capacity_mw
                , reverse_available_capacity_mw
                , forward_planned_flow_mw
                , reverse_planned_flow_mw
                , actual_flow_mw
                , forward_capacity_expansion_mw
                , reverse_capacity_expansion_mw
                , availability_basis
                , source_snapshot_id
            )
        SELECT
            interval_start
            , market_interval_start
            , delivery_date
            , five_minute_slot
            , interconnector_code
            , interconnector_name
            , forward_operating_capacity_mw
            , reverse_operating_capacity_mw
            , forward_wide_area_adjustment_mw
            , reverse_wide_area_adjustment_mw
            , forward_margin_mw
            , reverse_margin_mw
            , forward_available_capacity_mw
            , reverse_available_capacity_mw
            , forward_planned_flow_mw
            , reverse_planned_flow_mw
            , actual_flow_mw
            , forward_capacity_expansion_mw
            , reverse_capacity_expansion_mw
            , availability_basis
            , source_snapshot_id
        FROM
            read_csv(
                ?
                , header = false
                , columns = {
                    'interval_start': 'TIMESTAMPTZ'
                    , 'market_interval_start': 'TIMESTAMPTZ'
                    , 'delivery_date': 'DATE'
                    , 'five_minute_slot': 'SMALLINT'
                    , 'interconnector_code': 'VARCHAR'
                    , 'interconnector_name': 'VARCHAR'
                    , 'forward_operating_capacity_mw': 'DOUBLE'
                    , 'reverse_operating_capacity_mw': 'DOUBLE'
                    , 'forward_wide_area_adjustment_mw': 'DOUBLE'
                    , 'reverse_wide_area_adjustment_mw': 'DOUBLE'
                    , 'forward_margin_mw': 'DOUBLE'
                    , 'reverse_margin_mw': 'DOUBLE'
                    , 'forward_available_capacity_mw': 'DOUBLE'
                    , 'reverse_available_capacity_mw': 'DOUBLE'
                    , 'forward_planned_flow_mw': 'DOUBLE'
                    , 'reverse_planned_flow_mw': 'DOUBLE'
                    , 'actual_flow_mw': 'DOUBLE'
                    , 'forward_capacity_expansion_mw': 'DOUBLE'
                    , 'reverse_capacity_expansion_mw': 'DOUBLE'
                    , 'availability_basis': 'VARCHAR'
                    , 'source_snapshot_id': 'VARCHAR'
                }
            )
        ;
    """
    query_begin = "BEGIN TRANSACTION;"
    query_commit = "COMMIT;"
    query_rollback = "ROLLBACK;"
    # 一時CSVの作成はトランザクション前に済ませ、DBのロック時間を短くする
    with _normalized_interval_csv(intervals, snapshot_id) as staging:
        connection.execute(query_begin)
        try:
            connection.execute(
                query_snapshot,
                (
                    snapshot_id,
                    "OCCTO",
                    "interconnector_flow_actual",
                    record.period,
                    None,
                    record.filename,
                    record.sha256,
                    record.bytes,
                    record.rows,
                    SOURCE_PAGE,
                    "retrieved_snapshot_only",
                    record.downloaded_at,
                ),
            )
            connection.execute(query_intervals, [str(staging)])
            connection.execute(query_commit)
        except Exception:
            connection.execute(query_rollback)
            raise


def append_interconnector_flow(
    path: Path,
    config: InterconnectorDataConfig,
) -> list[InterconnectorSourceRecord]:
    """検査済み月次版を順次追加し、Bronze台帳用の記録を返す"""
    records: list[InterconnectorSourceRecord] = []
    with duckdb.connect(str(path)) as connection:
        _create_table(connection)
        # 新規runの未公開DBなので、月単位で原子的に入れれば途中失敗版は公開されない
        for table, record in iter_interconnector_snapshots(config):
            _insert_month(connection, table.intervals, record)
            records.append(record)
    return records
