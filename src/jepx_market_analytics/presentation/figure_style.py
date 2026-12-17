"""公開文書用の統計図で共有する表示規則を定義する"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from textwrap import wrap
from typing import Any, Literal, cast

import matplotlib

# CLIとCIで画面serverへ依存せず、同じ描画backendを使う
matplotlib.use("Agg")

from matplotlib import pyplot as plt  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.legend import Legend  # noqa: E402

from jepx_market_analytics.presentation.figure_output import save_svg as save_svg  # noqa: E402

# 色だけへ依存せず、線種とmarkerを併用できるよう役割ごとに色を固定する
PRIMARY = "#1f4e79"
SECONDARY = "#687f8f"
ADVERSE = "#9b4a32"
REFERENCE = "#4d4d4d"
LIGHT_REFERENCE = "#c7c7c7"
MUTED = "#4f4f4f"
GRID = "#dddddd"
INK = "#111111"

# 既存の生成器が段階的に共通規約へ移れるよう、従来名は同じ色へ対応付ける
ACCENT = PRIMARY
NEGATIVE = ADVERSE
NEUTRAL = "#a6a6a6"

FIGURE_TITLE_SIZE = 10.5
PANEL_TITLE_SIZE = 9.0
NOTE_SIZE = 7.0
DATA_LINE_WIDTH = 1.1
REFERENCE_LINE_WIDTH = 0.8
MARKER_SIZE = 4.8
DIVERGING_PALETTE = ("#b35806", "#f7f7f7", "#2166ac")


@contextmanager
def publication_style() -> Iterator[None]:
    """固定図のフォント、配色、SVG再現性を局所的に適用する"""
    style_settings: dict[str, Any] = {
        "axes.edgecolor": REFERENCE,
        "axes.grid": False,
        "axes.axisbelow": True,
        "axes.labelcolor": MUTED,
        "axes.labelsize": 8.5,
        "axes.linewidth": 0.6,
        "axes.titlecolor": INK,
        "figure.facecolor": "white",
        "font.family": "sans-serif",
        "font.sans-serif": [
            "Hiragino Sans",
            "Hiragino Kaku Gothic ProN",
            "Yu Gothic",
            "Noto Sans CJK JP",
            "Helvetica Neue",
            "Arial",
            "DejaVu Sans",
        ],
        "font.size": 8.5,
        "legend.fontsize": 7.5,
        "mathtext.fontset": "dejavusans",
        "savefig.facecolor": "white",
        "grid.color": GRID,
        "grid.linewidth": 0.45,
        "lines.linewidth": DATA_LINE_WIDTH,
        "svg.fonttype": "none",
        # SVG内の要素IDを固定し、同じ入力から不要なGit差分が生じるのを防ぐ
        "svg.hashsalt": "jepx-market-analytics",
        "text.color": INK,
        "xtick.color": MUTED,
        "xtick.direction": "out",
        "xtick.labelsize": 7.5,
        "xtick.major.size": 3.0,
        "xtick.major.width": 0.6,
        "ytick.color": INK,
        "ytick.direction": "out",
        "ytick.labelsize": 7.5,
        "ytick.major.size": 3.0,
        "ytick.major.width": 0.6,
    }
    # 全体設定を汚さず、別の分析図が独自のstyleを選べるようにする
    with plt.rc_context(cast(Any, style_settings)):
        yield


def set_figure_title(fig: Figure, title: str, *, subtitle: str | None = None) -> None:
    """論文図として控えめな図題と分析条件を上部へ置く"""
    title_width = max(36, round(fig.get_figwidth() * 7.0))
    fig.suptitle(
        "\n".join(wrap(title, width=title_width, break_long_words=True)),
        x=0.06,
        y=0.975,
        ha="left",
        va="top",
        fontsize=FIGURE_TITLE_SIZE,
        fontweight="normal",
    )
    if subtitle is not None:
        subtitle_width = max(54, round(fig.get_figwidth() * 11.0))
        # 長い分析条件は折り返し、右端の切れとパネル題への重なりを防ぐ
        fig.text(
            0.06,
            0.925,
            "\n".join(wrap(subtitle, width=subtitle_width, break_long_words=True)),
            va="top",
            color=MUTED,
            fontsize=7.5,
            linespacing=1.25,
        )


def set_panel_title(ax: Axes, label: str, title: str) -> None:
    """複数パネルを本文から参照できるよう識別子と中立的な題を付ける"""
    parent_figure = ax.get_figure()
    if parent_figure is None:
        raise ValueError("Panel title requires an attached figure.")
    # 公開図はSubFigureを使わないため、折返し幅はroot Figureの物理幅から求める
    figure = cast(Figure, parent_figure)
    axis_width_inches = figure.get_figwidth() * ax.get_position().width
    title_width = max(11, round(axis_width_inches * 6.5))
    title_lines = wrap(title, width=title_width, break_long_words=True)
    panel_title = f"({label}) {title_lines[0]}"
    if len(title_lines) > 1:
        panel_title += "\n    " + "\n    ".join(title_lines[1:])
    ax.set_title(
        panel_title,
        loc="left",
        fontsize=PANEL_TITLE_SIZE,
        fontweight="normal",
        linespacing=1.2,
        pad=7,
    )


def style_axes(
    ax: Axes,
    *,
    grid_axis: Literal["x", "y", "both", "none"] = "x",
    hide_left_spine: bool = False,
) -> None:
    """比較軸のgridとspineを、データより目立たない強さへそろえる"""
    ax.grid(False)
    if grid_axis != "none":
        ax.grid(axis=grid_axis, color=GRID, linewidth=0.45)
    hidden = ["top", "right"]
    if hide_left_spine:
        hidden.append("left")
    ax.spines[hidden].set_visible(False)


def add_reference_line(
    ax: Axes,
    value: float,
    *,
    orientation: Literal["vertical", "horizontal"] = "vertical",
    label: str | None = None,
    linestyle: str | tuple[int, tuple[int, ...]] = (0, (4, 3)),
) -> None:
    """ゼロまたは名目水準を、全図で共通する線として示す"""
    if orientation == "vertical":
        ax.axvline(
            value,
            color=REFERENCE,
            linewidth=REFERENCE_LINE_WIDTH,
            linestyle=linestyle,
            label=label,
            zorder=1,
        )
    else:
        ax.axhline(
            value,
            color=REFERENCE,
            linewidth=REFERENCE_LINE_WIDTH,
            linestyle=linestyle,
            label=label,
            zorder=1,
        )


def add_figure_note(
    fig: Figure,
    text: str,
    *,
    x: float = 0.06,
    y: float = 0.032,
    horizontal_alignment: Literal["left", "center", "right"] = "left",
) -> None:
    """対象期間や推定条件を、図の結論と混ぜず下部へ記載する"""
    note_width = max(54, round(fig.get_figwidth() * 11.0))
    wrapped = "\n".join(wrap(text, width=note_width, break_long_words=True))
    fig.text(
        x,
        y,
        wrapped,
        ha=horizontal_alignment,
        va="bottom",
        color=MUTED,
        fontsize=NOTE_SIZE,
        linespacing=1.25,
    )


def add_figure_legend(
    fig: Figure,
    handles: Sequence[Any],
    labels: Sequence[str],
    *,
    columns: int = 1,
    x: float = 0.055,
    y: float = 0.070,
) -> Legend:
    """図全体で重複しない凡例を、データ領域の外へ置く"""
    return fig.legend(
        handles,
        labels,
        loc="lower left",
        bbox_to_anchor=(x, y),
        ncol=columns,
        frameon=False,
        handlelength=2.0,
        columnspacing=1.4,
    )
