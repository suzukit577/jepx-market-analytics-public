"""Check English Python docstrings and explanatory comments."""

from __future__ import annotations

import ast
import io
import re
import tokenize
from collections.abc import Iterator
from itertools import pairwise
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
    """Yield published source, tests and maintenance scripts in order."""
    for directory in SOURCE_ROOTS:
        yield from sorted(directory.rglob("*.py"))


def _definitions(tree: ast.AST) -> Iterator[ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef]:
    """Find functions and classes eligible for docstrings in the syntax tree."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield node


def _requires_definition_docstring(path: Path) -> bool:
    """Require every definition to carry a docstring only in source and maintenance scripts."""
    return any(path.is_relative_to(root) for root in REQUIRED_DEFINITION_DOCSTRING_ROOTS)


def _has_english_text(text: str) -> bool:
    """Require Latin letters and reject Japanese text in developer explanations."""
    return re.search(r"[A-Za-z]", text) is not None and not JAPANESE_PATTERN.search(text)


def test_language_check_distinguishes_english_text_from_japanese_and_empty_notes() -> None:
    for text in ("Verify hourly demand.", "# Use JST.", "Report ΔMAE in ¥/kWh."):
        assert _has_english_text(text)
    for text in ("", "123", "# 需要を確認する", "Use 前日 for comparison."):
        assert not _has_english_text(text)


def test_tool_directives_are_excluded() -> None:
    """Exclude Python tool directives from language checks."""
    directives = (
        "#!/usr/bin/env python",
        "# -*- coding: utf-8 -*-",
        "# noqa: E501",
        "# nosec B310",
        "# type: ignore[arg-type]",
        "# pyright: ignore",
    )
    assert all(DIRECTIVE_PATTERN.match(comment) for comment in directives)


def test_docstrings_follow_english_conventions() -> None:
    """Check module and source definition documentation for English text."""
    issues: list[str] = []
    for path in _python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        module_docstring = ast.get_docstring(tree, clean=False)
        if path.name != "__init__.py" and module_docstring is None:
            issues.append(f"{path.relative_to(ROOT)}: module docstring is missing")
        elif module_docstring is not None and not _has_english_text(module_docstring):
            issues.append(f"{path.relative_to(ROOT)}: module docstring needs English text")

        for node in _definitions(tree):
            docstring = ast.get_docstring(node, clean=False)
            if docstring is None and _requires_definition_docstring(path):
                location = f"{path.relative_to(ROOT)}:{node.lineno}"
                issues.append(f"{location}: {node.name} has no docstring")
            elif docstring is not None and not _has_english_text(docstring):
                location = f"{path.relative_to(ROOT)}:{node.lineno}"
                issues.append(f"{location}: {node.name} needs English text")
    assert not issues, "Invalid docstrings:\n" + "\n".join(issues)


def test_attribute_docstrings_follow_english_conventions() -> None:
    """Check documentation strings after assignments, which ast.get_docstring omits."""
    issues: list[str] = []
    for path in _python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for owner in (tree, *_definitions(tree)):
            for assignment, note in pairwise(owner.body):
                if not isinstance(assignment, (ast.Assign, ast.AnnAssign)):
                    continue
                if not isinstance(note, ast.Expr) or not isinstance(note.value, ast.Constant):
                    continue
                text = note.value.value
                if isinstance(text, str) and (
                    not _has_english_text(text) or text.rstrip().endswith("。")
                ):
                    issues.append(f"{path.relative_to(ROOT)}:{note.lineno}")
    assert not issues, "Invalid attribute documentation:\n" + "\n".join(issues)


def test_comments_follow_english_conventions() -> None:
    """Check explanatory comments for English text while exempting tool directives."""
    issues: list[str] = []
    for path in _python_files():
        text = path.read_text(encoding="utf-8")
        tokens = tokenize.generate_tokens(io.StringIO(text).readline)
        for token in tokens:
            if token.type != tokenize.COMMENT or DIRECTIVE_PATTERN.match(token.string):
                continue
            # Check brief explanations too while preserving tool directives.
            if not _has_english_text(token.string):
                issues.append(f"{path.relative_to(ROOT)}:{token.start[0]}: {token.string}")
    assert not issues, "Comments needing English text:\n" + "\n".join(issues)


def test_documentation_omits_terminal_japanese_periods() -> None:
    """Check that docstrings and ordinary comments omit Japanese terminal periods."""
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
