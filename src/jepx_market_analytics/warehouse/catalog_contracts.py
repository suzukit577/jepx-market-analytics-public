"""Define relation metadata and observed profiles for the data catalog."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RelationSpec:
    """Describe the role and row granularity of one public warehouse relation."""

    schema: str
    name: str
    kind: str
    grain: str
    purpose: str

    @property
    def qualified_name(self) -> str:
        """Return the schema-qualified name used to match Markdown with SQL results."""
        return f"{self.schema}.{self.name}"


@dataclass(frozen=True)
class RelationProfile:
    """Store row count, coverage and column definitions for one relation."""

    spec: RelationSpec
    row_count: int
    period_start: str | None
    period_end: str | None
    columns: tuple[tuple[str, str], ...]
