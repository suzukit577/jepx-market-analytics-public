"""指定された Markdown の市場・ファンダメンタルズの表から、表示用の行を抽出する"""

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
    """1つのデータ候補について公開利用の判断を保持する"""

    category: str
    dataset: str
    access: str
    automation: str
    publication: str
    reproducibility: str
    decision: str


def _cells(line: str) -> tuple[str, ...]:
    """Markdown表の1行を前後の空白を除いたセルへ分解する"""
    return tuple(cell.strip() for cell in line.strip().strip("|").split("|"))


def _rows_after_heading(text: str, category: str, heading: str) -> list[EligibilityRow]:
    """指定した見出しの最初の利用可否表を読み取る"""
    lines = text.splitlines()
    try:
        start = lines.index(heading)
    except ValueError as exc:
        raise ValueError(f"Missing eligibility section: {heading}") from exc

    # 別セクションの似た表を誤読しないよう、見出し以降だけを探索する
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
    """利用可否文書の市場・ファンダメンタルズ表をJSON向けに返す"""
    text = path.read_text(encoding="utf-8")
    rows = [
        row
        for category, heading in _SECTION_HEADINGS.items()
        for row in _rows_after_heading(text, category, heading)
    ]
    return [asdict(row) for row in rows]
