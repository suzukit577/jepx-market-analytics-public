"""データ源に依存しない時刻、入力識別子、検証エラーを定義する"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from zoneinfo import ZoneInfo

JST = ZoneInfo("Asia/Tokyo")


class DataError(ValueError):
    """外部入力が固定したデータ契約に違反していることを表す"""


@dataclass(frozen=True)
class SourceRecord:
    """分析に使った入力バイト列を識別し、行数と対応付ける"""

    fiscal_year: int
    filename: str
    sha256: str
    bytes: int
    rows: int


def verify_hash(payload: bytes, expected: str, filename: str) -> str:
    """設定したSHA-256と一致する場合だけ、入力データのハッシュを返す"""
    # 解析前のバイト列を照合し、文字コード変換や正規化で版の違いを隠さない
    actual = hashlib.sha256(payload).hexdigest()
    if actual != expected:
        raise DataError(f"{filename}: SHA-256 differs from the pinned configuration ({actual}).")
    return actual
