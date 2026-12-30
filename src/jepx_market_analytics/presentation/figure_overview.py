"""Illustrate the workflow from public data to analysis results."""

from __future__ import annotations

from html import escape
from pathlib import Path

from jepx_market_analytics.presentation.figure_style import GRID, INK, MUTED, PRIMARY


def _text(
    x: float,
    y: float,
    value: str,
    *,
    size: int,
    class_name: str | None = None,
    anchor: str | None = None,
    weight: int | None = None,
) -> str:
    """Escape diagram text and convert it to SVG elements."""
    attributes = [f'x="{x}"', f'y="{y}"', f'font-size="{size}"']
    if class_name:
        attributes.append(f'class="{class_name}"')
    if anchor:
        attributes.append(f'text-anchor="{anchor}"')
    if weight:
        attributes.append(f'font-weight="{weight}"')
    return f"<text {' '.join(attributes)}>{escape(value)}</text>"


def _start_svg(*, title: str, description: str, styles: str) -> list[str]:
    """Start an accessible SVG document for a schematic."""
    font = (
        "text{font-family:'Hiragino Sans','Hiragino Kaku Gothic ProN',"
        "'Yu Gothic','Noto Sans CJK JP','Helvetica Neue',Arial,sans-serif;"
        f"fill:{INK}" + "}"
    )
    return [
        (
            '<svg xmlns="http://www.w3.org/2000/svg" role="img" '
            'aria-labelledby="title description" viewBox="0 0 960 458">'
        ),
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="description">{escape(description)}</desc>',
        "<style>",
        font + styles,
        "</style>",
        '<rect width="960" height="458" fill="#ffffff"/>',
    ]


def _box(x: int, y: int, width: int, height: int, class_name: str = "box") -> str:
    """Draw a box grouping analysis steps."""
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="2" class="{class_name}"/>'


def _arrow(x1: int, y1: int, x2: int, y2: int) -> str:
    """Draw an arrow indicating processing direction."""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" class="arrow"/>'


def build_analysis_overview_figure(output_path: Path) -> Path:
    """
    Connect acquisition, preparation, descriptive statistics and analyses in one self-contained SVG.
    """
    lines = _start_svg(
        title="公開データから固定分析結果までの処理",
        description=(
            "JEPX、OCCTO、気象庁、財務省の公開データをRaw、Bronze、Silver、Goldの順に"
            "検査・変換し、市場構造、予測、位相解析、リスク分析へ渡す処理。"
        ),
        styles=(
            f".muted{{fill:{MUTED}}}.box{{fill:#fff;stroke:{GRID};stroke-width:.9}}"
            f".source{{fill:#fff;stroke:{PRIMARY};stroke-width:.9}}"
            f".analysis{{fill:#fff;stroke:{MUTED};stroke-width:.9}}"
            f".connector{{stroke:{MUTED};stroke-width:.9}}"
            f".arrow{{stroke:{MUTED};stroke-width:.9;marker-end:url(#arrowhead)}}"
        ),
    )
    lines.extend(
        [
            '<defs><marker id="arrowhead" markerWidth="8" markerHeight="8" '
            'refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" '
            f'fill="{MUTED}"/></marker></defs>',
            _text(52, 43, "分析パイプラインと公開成果物", size=16, weight=400),
            _text(
                52,
                70,
                "入力の粒度と層間処理を固定し、同じ検査済みデータから各分析を再生成",
                size=10,
                class_name="muted",
            ),
            _box(52, 100, 200, 116, "source"),
            _text(70, 126, "公開元データ", size=12, weight=400),
            _text(70, 151, "JEPX：受渡日・48コマ", size=10),
            _text(70, 172, "システム価格・9エリア価格", size=10),
            _text(70, 193, "OCCTO・気象庁・財務省", size=10),
            _arrow(252, 158, 282, 158),
            _box(282, 100, 282, 116),
            _text(300, 126, "DuckDB・メダリオン層", size=12, weight=400),
            _text(300, 151, "Raw　元ファイルと取得情報", size=10),
            _text(300, 172, "Bronze　型と由来を保持して読込", size=10),
            _text(300, 193, "Silver・Gold　時刻と単位を統一して集計", size=10),
            _arrow(564, 158, 594, 158),
            _box(594, 100, 314, 116),
            _text(612, 126, "層間検査を通過した分析入力", size=12, weight=400),
            _text(612, 151, "期間・粒度・一意キー・欠損を検査", size=10),
            _text(612, 172, "入力ハッシュと設定を分析実行へ記録", size=10),
            _text(612, 193, "元CSVと個別設備明細は公開しない", size=10),
            '<line x1="751" y1="216" x2="751" y2="244" class="connector"/>',
            '<line x1="150" y1="244" x2="810" y2="244" class="connector"/>',
        ]
    )

    analyses = (
        (52, "記述統計・市場構造", "分布・季節性・エリア差"),
        (272, "翌日価格予測", "時間順評価・基準比較"),
        (492, "位相的データ解析", "曲線形状・特徴追加比較"),
        (712, "リスク計測", "VaR・ES・バックテスト"),
    )
    for x, title, detail in analyses:
        lines.extend(
            [
                _arrow(x + 98, 244, x + 98, 266),
                _box(x, 266, 196, 76, "analysis"),
                _text(x + 16, 293, title, size=11, weight=400),
                _text(x + 16, 318, detail, size=9, class_name="muted"),
            ]
        )
    lines.extend(
        [
            _arrow(150, 342, 150, 374),
            _arrow(370, 342, 370, 374),
            _arrow(590, 342, 590, 374),
            _arrow(810, 342, 810, 374),
            _text(
                480,
                405,
                "固定JSON・SVGから文書と静的画面を生成",
                size=10,
                class_name="muted",
                anchor="middle",
                weight=400,
            ),
            _text(
                16,
                447,
                "出典：JEPX・OCCTO公表データ、気象庁観測データ、財務省『貿易統計』を加工して作成。",
                size=7,
                class_name="muted",
            ),
            _text(
                944,
                447,
                "個人による非公式分析。各データ提供機関とは無関係。",
                size=7,
                class_name="muted",
                anchor="end",
            ),
        ]
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join([*lines, "</svg>"]) + "\n", encoding="utf-8")
    return output_path
