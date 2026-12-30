"""Extract display rows from market and fundamentals tables in the selected Markdown file."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

_EXPECTED_HEADER = (
    "データ",
    "無償・認証",
    "自動化",
    "加工結果の公開",
    "版の再現",
    "判定",
)
_SECTION_HEADINGS = {
    "market": "## マーケットデータ",
    "fundamentals": "## ファンダメンタルズデータ",
}


@dataclass(frozen=True)
class EligibilityRow:
    """Record the public use decision for one candidate dataset."""

    category: str
    dataset: str
    access: str
    automation: str
    publication: str
    reproducibility: str
    decision: str


def _cells(line: str) -> tuple[str, ...]:
    """Split a Markdown row into trimmed cells."""
    return tuple(cell.strip() for cell in line.strip().strip("|").split("|"))


def _rows_after_heading(text: str, category: str, heading: str) -> list[EligibilityRow]:
    """Read the first usage table under the requested heading."""
    lines = text.splitlines()
    try:
        start = lines.index(heading)
    except ValueError as exc:
        raise ValueError(f"Missing eligibility section: {heading}") from exc

    # Search below the specified heading to avoid matching similar tables elsewhere.
    header_index = next(
        (
            index
            for index in range(start + 1, len(lines))
            if _cells(lines[index]) == _EXPECTED_HEADER
        ),
        None,
    )
    if header_index is None:
        raise ValueError(f"Missing eligibility table under: {heading}")

    rows: list[EligibilityRow] = []
    for line in lines[header_index + 2 :]:
        if not line.startswith("|"):
            break
        values = _cells(line)
        if len(values) != len(_EXPECTED_HEADER):
            raise ValueError(f"Invalid eligibility row under: {heading}")
        rows.append(EligibilityRow(category, *values))
    if not rows:
        raise ValueError(f"Eligibility table is empty under: {heading}")
    return rows


def load_eligibility(path: Path) -> list[dict[str, str]]:
    """Return the market and fundamentals usage tables for JSON output."""
    text = path.read_text(encoding="utf-8")
    rows = [
        row
        for category, heading in _SECTION_HEADINGS.items()
        for row in _rows_after_heading(text, category, heading)
    ]
    return [asdict(row) for row in rows]
