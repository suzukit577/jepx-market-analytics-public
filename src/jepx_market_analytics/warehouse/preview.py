"""公開用DuckDBを変更せず、公式DuckDB UIから参照できる状態にする"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import duckdb

from jepx_market_analytics.warehouse.publisher import load_market_catalog

logger = logging.getLogger(__name__)


def _sql_string_literal(value: str) -> str:
    """bind変数を受け付けないATTACH文のパスをSQL文字列として安全に引用する"""
    if "\x00" in value:
        raise ValueError("Database path must not contain a NUL character.")
    return "'" + value.replace("'", "''") + "'"


def attach_market_read_only(
    connection: duckdb.DuckDBPyConnection,
    database: Path,
) -> None:
    """存在するDuckDBをmarketカタログとして読み取り専用で接続する"""
    resolved = database.resolve(strict=True)
    database_sql_literal = _sql_string_literal(str(resolved))
    # DuckDBのATTACHはファイル名のbind変数を受け付けないため、引用済みリテラルだけを補間する
    query_attach = f"ATTACH {database_sql_literal} AS market (READ_ONLY);"
    query_verify = """
        SELECT
            count(*)
        FROM
            information_schema.tables
        WHERE
            table_catalog = 'market'
            AND table_schema IN ('bronze', 'silver', 'gold')
        ;
    """
    connection.execute(query_attach)
    result = connection.execute(query_verify).fetchone()
    if result is None or int(result[0]) == 0:
        raise ValueError("Attached market database has no medallion relations.")


def start_market_preview(warehouse_dir: Path, ui_catalog: Path) -> None:
    """別の書込み可能なカタログから公開DuckDBを参照し、UIを起動し続ける"""
    catalog = load_market_catalog(warehouse_dir)
    ui_catalog.parent.mkdir(parents=True, exist_ok=True)
    if ui_catalog.resolve() == catalog.database.resolve():
        raise ValueError("UI catalog must be separate from the market database.")

    query_install = "INSTALL ui;"
    query_load = "LOAD ui;"
    query_start = "CALL start_ui();"
    query_stop = "CALL stop_ui_server();"
    with duckdb.connect(str(ui_catalog)) as connection:
        attach_market_read_only(connection, catalog.database)
        # UI本体は拡張として配布されるため、初回だけ公式配布元への接続が発生する
        connection.execute(query_install)
        connection.execute(query_load)
        connection.execute(query_start)
        logger.info("DuckDB UIを起動しました: http://localhost:4213")
        logger.info("左側のDatabasesからmarketを選択してください。終了はCtrl-Cです。")
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            logger.info("DuckDB UIを停止します。")
        finally:
            connection.execute(query_stop)
