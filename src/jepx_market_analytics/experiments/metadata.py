"""複数世代の成果物からrunを代表するmetadataを選ぶ"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime

from jepx_market_analytics.experiments.documents import (
    Document,
    flatten_document,
    is_absolute_local_path,
)
from jepx_market_analytics.experiments.integrity import SHA256_PATTERN

RUN_ID_PATTERN = re.compile(r"^(?P<run_type>.+)-\d{8}T\d{6}Z-[0-9a-f]{8}$")
GIT_COMMIT_PATTERN = re.compile(r"^[0-9a-fA-F]{7,64}$")


def _metadata_value(documents: Sequence[Document], names: Sequence[str]) -> object | None:
    """文書を渡された順に調べ、各文書で候補名の順に検索して最初に一致した値を返す"""
    for document in documents:
        flattened = flatten_document(document)
        for name in names:
            for path, value in flattened.items():
                if path == name or path.endswith(f".{name}"):
                    return value
    return None


def metadata_text(documents: Sequence[Document], names: Sequence[str]) -> str | None:
    """端末の絶対パスではない文字列metadataだけを返す"""
    value = _metadata_value(documents, names)
    if not isinstance(value, str) or is_absolute_local_path(value):
        return None
    return value


def metadata_sha256(documents: Sequence[Document], names: Sequence[str]) -> str | None:
    """文書の順、次に候補名の順で検索し、SHA-256 の形式に合う最初の値を返す"""
    for document in documents:
        flattened = flatten_document(document)
        for name in names:
            for path, value in flattened.items():
                if (
                    (path == name or path.endswith(f".{name}"))
                    and isinstance(value, str)
                    and SHA256_PATTERN.fullmatch(value) is not None
                ):
                    return value
    return None


def metadata_boolean(documents: Sequence[Document], names: Sequence[str]) -> bool | None:
    """曖昧な文字列変換をせず、既存metadataの真偽値だけを返す"""
    value = _metadata_value(documents, names)
    return value if isinstance(value, bool) else None


def metadata_integer(documents: Sequence[Document], names: Sequence[str]) -> int | None:
    """seedとして意味が変わらない整数値だけを返す"""
    value = _metadata_value(documents, names)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    integer = int(value)
    return integer if float(integer) == float(value) else None


def metadata_date(documents: Sequence[Document], names: Sequence[str]) -> date | None:
    """評価または受渡期間をDATEへそろえ、不明な形式は推測しない"""
    value = _metadata_value(documents, names)
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def source_digest(environment: Document | None) -> str | None:
    """全Python source hashを順序非依存の1つのcode digestへ集約する"""
    if environment is None:
        return None
    source_hashes = environment.get("package_source_sha256")
    if not isinstance(source_hashes, Mapping):
        return None
    normalized = sorted(
        (name, source_sha256)
        for name, source_sha256 in source_hashes.items()
        if isinstance(name, str)
        and isinstance(source_sha256, str)
        and not is_absolute_local_path(name)
        and SHA256_PATTERN.fullmatch(source_sha256) is not None
    )
    if not normalized:
        return None
    digest = hashlib.sha256()
    for name, source_sha256 in normalized:
        # 区切りを入れ、ファイル名とhashの連結位置が異なる組合せの衝突を防ぐ
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(source_sha256.encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


def valid_git_commit(value: str | None) -> str | None:
    """既存metadataにあるGit commitだけを検証し、Git自体は呼び出さない"""
    return value if value is not None and GIT_COMMIT_PATTERN.fullmatch(value) else None


def run_type(run_id: str, manifest: Document | None) -> str:
    """明示された分析・構築IDを優先し、旧manifestだけ名前から補う"""
    if manifest is not None:
        for field in ("analysis_id", "build_id", "experiment_id"):
            value = manifest.get(field)
            if isinstance(value, str) and value.strip() and not is_absolute_local_path(value):
                return value
    matched = RUN_ID_PATTERN.fullmatch(run_id)
    return matched.group("run_type") if matched is not None else run_id


def status_detail(defects: Sequence[str]) -> str | None:
    """端末パスを含まない短い理由へ重複した検査結果をまとめる"""
    unique = tuple(dict.fromkeys(defects))
    return "; ".join(unique[:20]) if unique else None
