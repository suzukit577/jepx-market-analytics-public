"""Pythonのdocstringと通常コメントを日本語で書く規則を検査する"""

from __future__ import annotations

import ast
import io
import re
import tokenize
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOTS = (ROOT / "src", ROOT / "tests", ROOT / "scripts")
REQUIRED_DEFINITION_DOCSTRING_ROOTS = (ROOT / "src", ROOT / "scripts")
JAPANESE_PATTERN = re.compile(r"[ぁ-んァ-ヶ一-龯]")
DIRECTIVE_PATTERN = re.compile(
    r"^#\s*(?:!|[-*\s]*coding[:=]|noqa\b|nosec\b|type:\s*ignore\b|pyright:|mypy:|ruff:|fmt:|pragma:)",
    re.IGNORECASE,
)


def _python_files() -> Iterator[Path]:
    """公開対象の本体、テスト、保守用スクリプトを順に返す"""
    for directory in SOURCE_ROOTS:
        yield from sorted(directory.rglob("*.py"))


def _definitions(tree: ast.AST) -> Iterator[ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef]:
    """docstringを持ち得る関数とクラスを構文木から返す"""
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield node


def _requires_definition_docstring(path: Path) -> bool:
    """本体と保守用スクリプトだけを、全定義docstringの必須対象にする"""
    return any(path.is_relative_to(root) for root in REQUIRED_DEFINITION_DOCSTRING_ROOTS)


def test_tool_directives_are_excluded() -> None:
    """Pythonのツールが解釈するコメント構文を言語検査から除外する"""
    directives = (
        "#!/usr/bin/env python",
        "# -*- coding: utf-8 -*-",
        "# noqa: E501",
        "# nosec B310",
        "# type: ignore[arg-type]",
        "# pyright: ignore",
    )
    assert all(DIRECTIVE_PATTERN.match(comment) for comment in directives)


def test_docstrings_are_written_in_japanese() -> None:
    """モジュールと本体の定義を日本語で説明する"""
    issues: list[str] = []
    for path in _python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        module_docstring = ast.get_docstring(tree, clean=False)
        if path.name != "__init__.py" and module_docstring is None:
            issues.append(f"{path.relative_to(ROOT)}: module docstring is missing")
        elif module_docstring and not JAPANESE_PATTERN.search(module_docstring):
            issues.append(f"{path.relative_to(ROOT)}: module docstring is not Japanese")

        for node in _definitions(tree):
            docstring = ast.get_docstring(node, clean=False)
            if docstring is None and _requires_definition_docstring(path):
                location = f"{path.relative_to(ROOT)}:{node.lineno}"
                issues.append(f"{location}: {node.name} has no docstring")
            elif docstring and not JAPANESE_PATTERN.search(docstring):
                location = f"{path.relative_to(ROOT)}:{node.lineno}"
                issues.append(f"{location}: {node.name} is not Japanese")
    assert not issues, "Invalid docstrings:\n" + "\n".join(issues)


def test_inline_comments_are_written_in_japanese() -> None:
    """ツール向けの指示を除き、通常コメントを日本語で記述する"""
    issues: list[str] = []
    for path in _python_files():
        text = path.read_text(encoding="utf-8")
        tokens = tokenize.generate_tokens(io.StringIO(text).readline)
        for token in tokens:
            if token.type != tokenize.COMMENT or DIRECTIVE_PATTERN.match(token.string):
                continue
            # ツール向けの指示以外は、短いコメントでも日本語で判断理由を残す
            if not JAPANESE_PATTERN.search(token.string):
                issues.append(f"{path.relative_to(ROOT)}:{token.start[0]}: {token.string}")
    assert not issues, "Non-Japanese comments:\n" + "\n".join(issues)


def test_japanese_documentation_omits_terminal_periods() -> None:
    """日本語docstringと通常コメントの末尾に句点を置かない"""
    issues: list[str] = []
    for path in _python_files():
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text, filename=str(path))
        documented_nodes = (tree, *_definitions(tree))
        for node in documented_nodes:
            docstring = ast.get_docstring(node, clean=False)
            if docstring and docstring.rstrip().endswith("。"):
                line_number = getattr(node, "lineno", 1)
                issues.append(f"{path.relative_to(ROOT)}:{line_number}: docstring")

        tokens = tokenize.generate_tokens(io.StringIO(text).readline)
        for token in tokens:
            if token.type != tokenize.COMMENT or DIRECTIVE_PATTERN.match(token.string):
                continue
            if token.string.rstrip().endswith("。"):
                issues.append(f"{path.relative_to(ROOT)}:{token.start[0]}: comment")
    assert not issues, "Terminal Japanese periods:\n" + "\n".join(issues)
