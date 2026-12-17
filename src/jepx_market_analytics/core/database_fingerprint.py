"""DuckDBの論理内容から、取得時刻に依存しない入力識別子を作る"""

from __future__ import annotations

import hashlib
import json
import math
import struct
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import duckdb

from jepx_market_analytics.core.artifacts import sha256_file

# 取得時刻は同じ公表版をいつ保存したかという運用記録であり、分析入力の値ではない
_VOLATILE_COLUMNS = frozenset({"downloaded_at"})
_SYSTEM_SCHEMAS = frozenset({"information_schema", "pg_catalog"})
_SHA256_LENGTH = 64


class _Digest(Protocol):
    """フィンガープリント生成で使うhashlibオブジェクトの最小契約を表す"""

    def update(self, value: bytes) -> None:
        """ハッシュへバイト列を追加する"""

    def hexdigest(self) -> str:
        """16進数のダイジェストを返す"""


def _quoted_identifier(value: str) -> str:
    """DuckDBが返した識別子をSQLの識別子として安全に引用する"""
    return '"' + value.replace('"', '""') + '"'


def _update_length_prefixed(digest: _Digest, marker: bytes, payload: bytes) -> None:
    """値の連結位置が曖昧にならないよう、型印とバイト長を含める"""
    digest.update(marker)
    digest.update(struct.pack(">Q", len(payload)))
    digest.update(payload)


def _update_value(digest: _Digest, value: object) -> None:
    """DuckDBから得た値を型付きの決定的なバイト列へ変換する"""
    if value is None:
        digest.update(b"N")
    elif isinstance(value, bool):
        digest.update(b"B1" if value else b"B0")
    elif isinstance(value, int):
        _update_length_prefixed(digest, b"I", str(value).encode("ascii"))
    elif isinstance(value, float):
        # IEEE 754表現を直接使い、-0.0や極小値も文字列表現に依存せず区別する
        payload = b"nan" if math.isnan(value) else struct.pack(">d", value)
        _update_length_prefixed(digest, b"F", payload)
    elif isinstance(value, Decimal):
        _update_length_prefixed(digest, b"D", str(value).encode("ascii"))
    elif isinstance(value, datetime):
        normalized = value.astimezone(UTC) if value.tzinfo is not None else value
        _update_length_prefixed(digest, b"T", normalized.isoformat().encode("ascii"))
    elif isinstance(value, date):
        _update_length_prefixed(digest, b"A", value.isoformat().encode("ascii"))
    elif isinstance(value, bytes):
        _update_length_prefixed(digest, b"Y", value)
    elif isinstance(value, str):
        _update_length_prefixed(digest, b"S", value.encode("utf-8"))
    else:
        raise TypeError(f"Unsupported DuckDB fingerprint value: {type(value).__name__}")


def _relation_columns(
    connection: duckdb.DuckDBPyConnection,
    schema: str,
    relation: str,
) -> tuple[tuple[str, str], ...]:
    """列順と型を取得し、取得時刻だけを論理入力から除外する"""
    query_columns = """
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = ?
          AND table_name = ?
        ORDER BY ordinal_position ASC
        ;
    """
    rows = connection.execute(query_columns, (schema, relation)).fetchall()
    return tuple(
        (str(name), str(data_type)) for name, data_type in rows if name not in _VOLATILE_COLUMNS
    )


def _update_relation(
    digest: _Digest,
    connection: duckdb.DuckDBPyConnection,
    schema: str,
    relation: str,
) -> None:
    """1つのbase tableを型、列順、行順まで含めてハッシュ化する"""
    columns = _relation_columns(connection, schema, relation)
    if not columns:
        raise ValueError(f"Relation {schema}.{relation} has no stable columns.")
    _update_length_prefixed(digest, b"R", f"{schema}.{relation}".encode())
    for name, data_type in columns:
        _update_length_prefixed(digest, b"C", f"{name}:{data_type}".encode())

    select_clause_sql_literal = ", ".join(
        (
            f"CAST({_quoted_identifier(name)} AS VARCHAR) AS {_quoted_identifier(name)}"
            if data_type.startswith("TIMESTAMP")
            else _quoted_identifier(name)
        )
        for name, data_type in columns
    )
    qualified_relation_sql_literal = f"{_quoted_identifier(schema)}.{_quoted_identifier(relation)}"
    order_clause_sql_literal = ", ".join(
        f"{_quoted_identifier(name)} ASC NULLS FIRST" for name, _ in columns
    )
    # schema/table/column名はinformation_schema由来で引用済みであり、値はSQLへ連結しない
    query_rows = " ".join(
        (
            "SELECT",
            select_clause_sql_literal,
            "FROM",
            qualified_relation_sql_literal,
            "ORDER BY",
            order_clause_sql_literal + ";",
        )
    )
    cursor = connection.execute(query_rows)
    row_count = 0
    while rows := cursor.fetchmany(4_096):
        for row in rows:
            digest.update(b"[")
            for value in row:
                _update_value(digest, value)
            digest.update(b"]")
            row_count += 1
    _update_length_prefixed(digest, b"Q", str(row_count).encode("ascii"))


@lru_cache(maxsize=16)
def _database_content_fingerprint(path: str, size: int, modified_ns: int) -> str:
    """同じプロセス内で変更のない大規模DBを再走査しない"""
    del size, modified_ns
    digest = hashlib.sha256()
    with duckdb.connect(path, read_only=True) as connection:
        query_timezone = "SET TimeZone = 'UTC';"
        query_relations = """
            SELECT table_schema, table_name
            FROM information_schema.tables
            WHERE table_type = 'BASE TABLE'
            ORDER BY table_schema ASC, table_name ASC
            ;
        """
        connection.execute(query_timezone)
        relations = connection.execute(query_relations).fetchall()
        stable_relations = tuple(
            (str(schema), str(relation))
            for schema, relation in relations
            if schema not in _SYSTEM_SCHEMAS
        )
        if not stable_relations:
            raise ValueError("DuckDB contains no user base tables.")
        for schema, relation in stable_relations:
            _update_relation(digest, connection, schema, relation)
    return digest.hexdigest()


def database_content_fingerprint(path: Path) -> str:
    """base tableの論理内容を、運用上の取得時刻を除いてSHA-256へ要約する"""
    resolved = path.resolve()
    catalog_path = resolved.parent / "current.json"
    if catalog_path.is_file():
        try:
            catalog: object = json.loads(catalog_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Cannot read database catalog {catalog_path.name}: {exc}") from exc
        if isinstance(catalog, dict) and catalog.get("database") == resolved.name:
            expected_file_hash = catalog.get("database_sha256")
            fingerprint = catalog.get("database_fingerprint")
            valid_fingerprint = (
                isinstance(fingerprint, str)
                and len(fingerprint) == _SHA256_LENGTH
                and all(character in "0123456789abcdef" for character in fingerprint)
            )
            if (
                not isinstance(expected_file_hash, str)
                or sha256_file(resolved) != expected_file_hash
            ):
                raise ValueError("Database does not match its verified catalog hash.")
            if valid_fingerprint:
                return str(fingerprint)
    stat = resolved.stat()
    return _database_content_fingerprint(str(resolved), stat.st_size, stat.st_mtime_ns)
