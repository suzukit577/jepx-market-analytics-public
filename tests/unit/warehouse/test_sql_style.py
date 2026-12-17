"""埋め込みSQLの変数、終端、列指定、動的補間を検査する"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SQL_FILES = tuple((*ROOT.joinpath("src").rglob("*.py"), *ROOT.joinpath("tests").rglob("*.py")))
SELECT_WILDCARD = re.compile(r"\bSELECT\s+\*", re.IGNORECASE)
INSERT_WITHOUT_COLUMNS = re.compile(
    r"\bINSERT\s+INTO\s+[a-z_][a-z0-9_.]*\s+VALUES\b",
    re.IGNORECASE,
)
ORDER_BY_ALL = re.compile(r"\bORDER\s+BY\s+ALL\b", re.IGNORECASE)
ORDER_BY_CLAUSE = re.compile(
    r"\bORDER\s+BY\s+(?P<body>.*?)(?:\bLIMIT\b|;)",
    re.IGNORECASE | re.DOTALL,
)


def test_sql_contract_discovers_repository_sources() -> None:
    """誤った探索起点でSQL検査が空になる回帰を防ぐ"""
    assert ROOT.joinpath("pyproject.toml").is_file()
    assert any(path.is_relative_to(ROOT / "src") for path in SQL_FILES)


def _query_assignments() -> Iterator[tuple[Path, ast.Assign | ast.AnnAssign, ast.expr | None]]:
    """queryで始まる変数への代入を、ファイル位置と一緒に返す"""
    for path in sorted(SQL_FILES):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Assign, ast.AnnAssign)):
                continue
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            is_query_name = any(
                isinstance(target, ast.Name) and target.id.startswith("query") for target in targets
            )
            # query_count等の業務変数は対象外とし、静的なSQL文字列だけを検査する
            if is_query_name and _sql_text(node.value) is not None:
                yield path, node, node.value


def _sql_text(node: ast.expr | None) -> str | None:
    """静的文字列と、補間位置を除いたf-stringからSQL本文を取り出す"""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(str(part.value) for part in node.values if isinstance(part, ast.Constant))
    return None


def _unsafe_fstring_fields(node: ast.expr | None) -> list[str]:
    """プレースホルダーと検査済みSQLリテラル以外のf-string補間を返す"""
    if not isinstance(node, ast.JoinedStr):
        return []
    fields: list[str] = []
    for part in node.values:
        if not isinstance(part, ast.FormattedValue):
            continue
        value = part.value
        if not isinstance(value, ast.Name) or not value.id.endswith(
            ("placeholders", "sql_literal")
        ):
            fields.append(ast.unparse(value))
    return fields


def test_embedded_sql_uses_named_query_variables() -> None:
    """executeへのSQL直書きを拒否し、実行するSQLの役割を変数名に残す"""
    problems: list[str] = []
    for path in sorted(SQL_FILES):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            if node.func.attr not in {"execute", "executemany"} or not node.args:
                continue
            first = node.args[0]
            if not isinstance(first, ast.Name) or not first.id.startswith("query"):
                problems.append(f"{path}:{node.lineno}: SQL must use a named query variable")
    assert not problems, "\n".join(problems)


def test_query_variables_contain_a_terminated_sql_string() -> None:
    """query変数には、セミコロンで終わる1つのSQL文字列だけを許可する"""
    problems: list[str] = []
    for path, node, value in _query_assignments():
        sql = _sql_text(value)
        if sql is not None and not sql.strip().endswith(";"):
            problems.append(f"{path}:{node.lineno}: query must end with semicolon")
    assert not problems, "\n".join(problems)


def test_select_lists_columns_explicitly() -> None:
    """入力列の追加で出力契約が変わらないよう、SELECTのワイルドカードを拒否する"""
    problems: list[str] = []
    for path, node, value in _query_assignments():
        sql = _sql_text(value)
        if sql is not None and SELECT_WILDCARD.search(sql):
            problems.append(f"{path}:{node.lineno}: SELECT must list columns explicitly")
    assert not problems, "\n".join(problems)


def test_insert_lists_target_columns() -> None:
    """テーブル定義の列順へ依存するINSERTを拒否する"""
    problems: list[str] = []
    for path, node, value in _query_assignments():
        sql = _sql_text(value)
        if sql is not None and INSERT_WITHOUT_COLUMNS.search(sql):
            problems.append(f"{path}:{node.lineno}: INSERT must list target columns")
    assert not problems, "\n".join(problems)


def test_query_fstrings_only_expand_placeholders() -> None:
    """値、未検証の識別子、未引用のファイル名をSQLへ直接埋め込むことを拒否する"""
    problems: list[str] = []
    for path, node, value in _query_assignments():
        fields = _unsafe_fstring_fields(value)
        if fields:
            problems.append(
                f"{path}:{node.lineno}: query f-string has unsafe fields: {', '.join(fields)}"
            )
    assert not problems, "\n".join(problems)


def test_order_by_lists_direction_for_every_key() -> None:
    """暗黙の昇順と列集合依存のALLを拒否し、行順の契約を明示する"""
    problems: list[str] = []
    for path, node, value in _query_assignments():
        sql = _sql_text(value)
        if sql is None:
            continue
        if ORDER_BY_ALL.search(sql):
            problems.append(f"{path}:{node.lineno}: ORDER BY ALL is not allowed")
        for match in ORDER_BY_CLAUSE.finditer(sql):
            for key in match.group("body").split(","):
                if not re.search(r"\b(?:ASC|DESC)\b", key, re.IGNORECASE):
                    problems.append(
                        f"{path}:{node.lineno}: ORDER BY key needs ASC or DESC: {key.strip()}"
                    )
    assert not problems, "\n".join(problems)
