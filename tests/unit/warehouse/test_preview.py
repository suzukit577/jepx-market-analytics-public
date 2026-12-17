"""DuckDBプレビューが分析DBを読み取り専用で接続することを検査する"""

from pathlib import Path

import duckdb
import pytest

from jepx_market_analytics.warehouse.preview import _sql_string_literal, attach_market_read_only


def test_sql_literal_escapes_single_quote_and_rejects_nul() -> None:
    """ATTACH用の引用処理が文字列境界を壊す入力を無害化する"""
    assert _sql_string_literal("a'b") == "'a''b'"
    with pytest.raises(ValueError, match="NUL"):
        _sql_string_literal("a\x00b")


def test_market_database_is_attached_read_only(tmp_path: Path) -> None:
    """UI側から市場DBを参照できてもテーブルは追加できない"""
    database = tmp_path / "market.duckdb"
    query_schema = "CREATE SCHEMA bronze;"
    query_table = "CREATE TABLE bronze.source_snapshot (snapshot_id VARCHAR);"
    query_insert = "INSERT INTO bronze.source_snapshot (snapshot_id) VALUES (?);"
    with duckdb.connect(str(database)) as source:
        source.execute(query_schema)
        source.execute(query_table)
        source.execute(query_insert, ("snapshot",))

    query_count = "SELECT count(*) FROM market.bronze.source_snapshot;"
    query_mutation = "CREATE TABLE market.bronze.forbidden (value INTEGER);"
    with duckdb.connect() as preview:
        attach_market_read_only(preview, database)
        assert preview.execute(query_count).fetchone() == (1,)
        with pytest.raises(duckdb.Error, match="read-only"):
            preview.execute(query_mutation)
