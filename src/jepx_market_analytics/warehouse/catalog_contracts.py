"""データカタログで共有するrelation定義と観測profileを表す"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RelationSpec:
    """公開ウェアハウス内のrelationが持つ責務と1行の粒度を表す"""

    schema: str
    name: str
    kind: str
    grain: str
    purpose: str

    @property
    def qualified_name(self) -> str:
        """MarkdownとSQL結果の照合に使うschema付き名称を返す"""
        return f"{self.schema}.{self.name}"


@dataclass(frozen=True)
class RelationProfile:
    """1つのrelationについて件数、期間、列定義を保持する"""

    spec: RelationSpec
    row_count: int
    period_start: str | None
    period_end: str | None
    columns: tuple[tuple[str, str], ...]
