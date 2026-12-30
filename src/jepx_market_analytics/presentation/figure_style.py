"""Define shared presentation rules for published statistical figures."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from textwrap import wrap
from typing import Any, Literal, cast

import matplotlib

# Use the same headless plotting backend for the CLI and CI.
matplotlib.use("Agg")

from matplotlib import pyplot as plt  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.legend import Legend  # noqa: E402

from jepx_market_analytics.presentation.figure_output import save_svg as save_svg  # noqa: E402

# Assign colors by role so markers and line styles can supplement them.
PRIMARY = "#1f4e79"
SECONDARY = "#687f8f"
ADVERSE = "#9b4a32"
REFERENCE = "#4d4d4d"
LIGHT_REFERENCE = "#c7c7c7"
MUTED = "#4f4f4f"
GRID = "#dddddd"
INK = "#111111"

# Map legacy names to the same colors while generators adopt common conventions.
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
    """Apply fonts, colors and reproducible SVG settings locally."""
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
        # Stabilize SVG element IDs to prevent unrelated Git changes on identical inputs.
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
    # Scope settings locally so other figures can choose independent styles.
    with plt.rc_context(cast(Any, style_settings)):
        yield


def set_figure_title(fig: Figure, title: str, *, subtitle: str | None = None) -> None:
    """Place a restrained title and analysis settings above the plot."""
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
        # Wrap long analysis settings to prevent clipping and overlap with panel titles.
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
    """Label panels with identifiers and neutral titles for references in the text."""
    parent_figure = ax.get_figure()
    if parent_figure is None:
        raise ValueError("Panel title requires an attached figure.")
    # Public plots use no SubFigure. Derive wrapping width from the root Figure's physical width.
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
    """Keep grids and spines less prominent than data across comparison axes."""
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
    """Use a consistent reference line for zero or the nominal level."""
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
    """Place periods and estimation settings below the plot, separate from conclusions."""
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
    """Place a deduplicated figure legend outside the data region."""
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
