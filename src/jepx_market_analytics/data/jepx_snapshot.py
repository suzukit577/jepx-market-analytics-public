"""年度途中で更新されるJEPX CSVから、固定した分析時点の入力を切り出す"""

from __future__ import annotations

from datetime import date
from typing import Protocol

from jepx_market_analytics.data.contracts import verify_hash


class AnnualJepxConfig(Protocol):
    """追記型の年度CSVを固定するために必要な設定項目を表す"""

    fiscal_years: list[int]
    source_end: date | None
    expected_sha256: dict[str, str]


def _partial_source_end(config: AnnualJepxConfig, fiscal_year: int) -> date | None:
    """最終年度が未完了の場合だけ、固定した受渡末日を返す"""
    fiscal_year_end = date(fiscal_year + 1, 3, 31)
    if (
        fiscal_year != config.fiscal_years[-1]
        or config.source_end is None
        or config.source_end == fiscal_year_end
    ):
        return None
    return config.source_end


def select_fiscal_snapshot(payload: bytes, fiscal_year: int, source_end: date) -> bytes:
    """追記型CSVから、ヘッダーと指定日までの48コマだけを元バイト列のまま返す"""
    start = date(fiscal_year, 4, 1)
    expected_rows = (source_end - start).days * 48 + 48
    lines = payload.splitlines(keepends=True)
    # 値を再直列化すると表記変更を見逃すため、監査済み時点のバイト列をそのまま照合する
    return b"".join(lines[: expected_rows + 1])


def verify_jepx_payload(
    payload: bytes,
    config: AnnualJepxConfig,
    fiscal_year: int,
    filename: str,
) -> tuple[bytes, str]:
    """分析対象の固定スナップショットを選び、そのSHA-256を検証する"""
    source_end = _partial_source_end(config, fiscal_year)
    snapshot = (
        select_fiscal_snapshot(payload, fiscal_year, source_end)
        if source_end is not None
        else payload
    )
    digest = verify_hash(snapshot, config.expected_sha256[str(fiscal_year)], filename)
    return snapshot, digest
