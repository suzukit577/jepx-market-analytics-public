"""Plot rolling VaR exceedance rates for publication."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter

from jepx_market_analytics.presentation.figure_style import (
    ADVERSE,
    MARKER_SIZE,
    PRIMARY,
    REFERENCE,
    add_figure_legend,
    add_figure_note,
    add_reference_line,
    publication_style,
    save_svg,
    set_figure_title,
    set_panel_title,
    style_axes,
)
from jepx_market_analytics.presentation.models import (
    BacktestMethodResult,
    RiskBacktestOverview,
    RiskMethod,
)

_METHOD_ORDER: tuple[RiskMethod, ...] = (
    "historical",
    "ewma_filtered_historical",
    "season_time_historical",
    "variance_covariance",
    "gaussian_monte_carlo",
)
_METHOD_NAMES = {
    "historical": "ヒストリカル",
    "ewma_filtered_historical": "EWMAフィルタード",
    "season_time_historical": "季節・時間帯別",
    "variance_covariance": "分散共分散",
    "gaussian_monte_carlo": "正規モンテカルロ",
}


def _level_rows(
    result: RiskBacktestOverview,
    confidence_level: float,
) -> tuple[BacktestMethodResult, ...]:
    """Order results at each confidence level by the predefined method order."""
    by_method = {
        row.method: row for row in result.methods if row.confidence_level == confidence_level
    }
    return tuple(by_method[method] for method in _METHOD_ORDER)


def _draw_panel(
    ax: Axes,
    rows: tuple[BacktestMethodResult, ...],
    *,
    panel_label: str,
    confidence_level: float,
) -> None:
    """Plot observed exceedance rates and test results for one confidence level."""
    expected_rates = {round(row.kupiec.expected_rate, 12) for row in rows}
    if len(expected_rates) != 1:
        raise ValueError("Expected exceedance rates must match within a confidence level.")
    expected = rows[0].kupiec.expected_rate * 100
    observed = [row.kupiec.observed_rate * 100 for row in rows]
    positions = np.arange(len(rows))

    add_reference_line(ax, expected, label="期待超過率")
    for position, row, value in zip(positions, rows, observed, strict=True):
        rejected = row.kupiec.p_value < 0.05
        ax.plot(
            value,
            position,
            marker="x" if rejected else "o",
            markersize=MARKER_SIZE + (0.5 if rejected else 0),
            markeredgewidth=1.4,
            color=ADVERSE if rejected else PRIMARY,
            linestyle="none",
            zorder=2,
        )
        ax.annotate(
            f"{value:.2f}%",
            (value, position),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            fontsize=8,
        )
    ax.set_yticks(positions, [_METHOD_NAMES[row.method] for row in rows])
    ax.invert_yaxis()
    set_panel_title(ax, panel_label, f"{confidence_level:.0%} VaR")
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=1))
    ax.set_xlabel("観測超過率")
    ax.set_xlim(0, max(expected, *observed) * 1.20)
    style_axes(ax, grid_axis="x", hide_left_spine=True)
    ax.tick_params(axis="y", length=0)


def build_risk_backtest_figure(result_path: Path, output_path: Path) -> Path:
    """Compare observed and expected VaR exceedance rates across five methods in SVG."""
    result = RiskBacktestOverview.model_validate_json(result_path.read_text(encoding="utf-8"))
    with publication_style():
        fig, axes = plt.subplots(2, 1, figsize=(9.6, 5.7))
        _draw_panel(
            axes[0],
            _level_rows(result, 0.95),
            panel_label="a",
            confidence_level=0.95,
        )
        _draw_panel(
            axes[1],
            _level_rows(result, 0.99),
            panel_label="b",
            confidence_level=0.99,
        )
        set_figure_title(
            fig,
            "365日ローリングVaRの観測超過率",
            subtitle="点は観測値、縦線は名目超過率。記号はKupiec無条件被覆検定の判定",
        )
        legend_handles = (
            Line2D([], [], color=REFERENCE, linestyle=(0, (4, 3)), label="期待超過率"),
            Line2D([], [], color=PRIMARY, marker="o", linestyle="none", label="非棄却"),
            Line2D([], [], color=ADVERSE, marker="x", linestyle="none", label="5%水準で棄却"),
        )
        add_figure_legend(
            fig,
            legend_handles,
            ("期待超過率", "非棄却", "5%水準で棄却"),
            columns=3,
        )
        add_figure_note(
            fig,
            (
                "東京エリア1 MWh購入。評価期間 "
                f"{result.window.evaluation_start.isoformat()} – "
                f"{result.window.evaluation_end.isoformat()}。超過の独立性は別途検定"
            ),
        )
        fig.subplots_adjust(left=0.25, right=0.93, top=0.80, bottom=0.17, hspace=0.66)
        return save_svg(
            fig,
            output_path,
            title="365日ローリングVaRの観測超過率",
            description=(
                "95パーセントと99パーセントのVaRについて、5方式の観測超過率を"
                "期待超過率と比較し、Kupiec無条件被覆検定の判定を記号で示す。"
            ),
        )
