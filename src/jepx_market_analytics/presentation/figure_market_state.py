"""Plot price sensitivity and interconnector conditions for publication."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.ticker import PercentFormatter

from jepx_market_analytics.presentation.analysis_models import PriceSensitivityOverview
from jepx_market_analytics.presentation.figure_style import (
    ADVERSE,
    DATA_LINE_WIDTH,
    LIGHT_REFERENCE,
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
from jepx_market_analytics.presentation.models import DashboardResult


def build_price_sensitivity_figure(result_path: Path, output_path: Path) -> Path:
    """Show hypothetical price responses to additional purchase and sale volumes in SVG."""
    result = PriceSensitivityOverview.model_validate_json(result_path.read_text(encoding="utf-8"))
    quantities = np.asarray((500, 1_000, 5_000))
    sell = np.asarray(
        (
            result.mean_sell_500_change_yen_per_kwh,
            result.mean_sell_1000_change_yen_per_kwh,
            result.mean_sell_5000_change_yen_per_kwh,
        )
    )
    buy = np.asarray(
        (
            result.mean_buy_500_change_yen_per_kwh,
            result.mean_buy_1000_change_yen_per_kwh,
            result.mean_buy_5000_change_yen_per_kwh,
        )
    )

    with publication_style():
        fig, ax = plt.subplots(figsize=(9.6, 4.5))
        ax.plot(
            quantities,
            sell,
            color=ADVERSE,
            marker="v",
            markersize=MARKER_SIZE,
            linewidth=DATA_LINE_WIDTH,
            label="売り追加",
        )
        ax.plot(
            quantities,
            buy,
            color=PRIMARY,
            marker="^",
            markersize=MARKER_SIZE,
            linewidth=DATA_LINE_WIDTH,
            label="買い追加",
        )
        add_reference_line(ax, 0, orientation="horizontal", linestyle="-")
        ax.set_xticks(quantities, [f"{quantity:,} MW" for quantity in quantities])
        ax.set_ylabel("基準価格からの平均変化（円/kWh）")
        style_axes(ax, grid_axis="y")
        set_figure_title(
            fig,
            "追加売買量別の仮想システム価格変化",
            subtitle="JEPX公表値に基づく離散的な価格応答",
        )
        for quantity, sell_value, buy_value in zip(quantities, sell, buy, strict=True):
            ax.annotate(
                f"{sell_value:+.2f}",
                (quantity, sell_value),
                xytext=(0, -13),
                textcoords="offset points",
                ha="center",
                fontsize=8,
            )
            ax.annotate(
                f"{buy_value:+.2f}",
                (quantity, buy_value),
                xytext=(0, 7),
                textcoords="offset points",
                ha="center",
                fontsize=8,
            )
        handles, labels = ax.get_legend_handles_labels()
        add_figure_legend(fig, handles, labels, columns=2)
        add_figure_note(
            fig,
            (
                f"対象 {result.intervals:,}コマ。基準価格と市場CSVの不一致率 "
                f"{result.system_price_difference_rate:.2%}"
            ),
        )
        fig.subplots_adjust(left=0.11, right=0.97, top=0.80, bottom=0.20)
        return save_svg(
            fig,
            output_path,
            title="追加売買量別のJEPX仮想システム価格変化",
            description=(
                "500、1000、5000メガワットの売りまたは買いを追加した場合の、"
                "仮想システムプライスの平均変化を点と線で示す。"
            ),
        )


def _market_state_panel(
    ax: Axes,
    values: tuple[float, float],
    *,
    panel_label: str,
    title: str,
    percent: bool = False,
) -> None:
    """Separate metrics with different units when comparing congested and uncongested states."""
    display = [value * 100 for value in values] if percent else list(values)
    positions = (0, 1)
    ax.plot(positions, display, color=LIGHT_REFERENCE, linewidth=DATA_LINE_WIDTH, zorder=1)
    ax.plot(
        positions[0],
        display[0],
        marker="o",
        markersize=MARKER_SIZE,
        color=PRIMARY,
        linestyle="none",
        label="混雑",
        zorder=2,
    )
    ax.plot(
        positions[1],
        display[1],
        marker="s",
        markersize=MARKER_SIZE,
        color=REFERENCE,
        linestyle="none",
        label="非混雑",
        zorder=2,
    )
    ax.set_xticks(positions, ("混雑", "非混雑"))
    set_panel_title(ax, panel_label, title)
    style_axes(ax, grid_axis="y")
    if percent:
        ax.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
        labels = [f"{value:.1f}%" for value in display]
    else:
        labels = [f"{value:.2f}" for value in display]
    ax.set_ylim(0, max(display) * 1.24)
    for position, value, label in zip(positions, display, labels, strict=True):
        ax.annotate(
            label,
            (position, value),
            xytext=(0, 7),
            textcoords="offset points",
            ha="center",
            fontsize=8,
        )


def build_interconnector_state_figure(result_path: Path, output_path: Path) -> Path:
    """Plot area separation, spreads and price responses with and without congestion in SVG."""
    result = DashboardResult.model_validate_json(result_path.read_text(encoding="utf-8"))
    market_state = result.interconnector
    with publication_style():
        fig, axes = plt.subplots(1, 3, figsize=(9.6, 4.1))
        _market_state_panel(
            axes[0],
            (
                market_state.congested_price_separation_rate,
                market_state.uncongested_price_separation_rate,
            ),
            panel_label="a",
            title="価格分離率",
            percent=True,
        )
        _market_state_panel(
            axes[1],
            (
                market_state.mean_abs_spread_when_congested_yen_per_kwh,
                market_state.mean_abs_spread_when_uncongested_yen_per_kwh,
            ),
            panel_label="b",
            title="平均絶対価格差（円/kWh）",
        )
        _market_state_panel(
            axes[2],
            (
                market_state.mean_sensitivity_when_congested_yen_per_kwh,
                market_state.mean_sensitivity_when_uncongested_yen_per_kwh,
            ),
            panel_label="c",
            title="1,000 MW価格応答（円/kWh）",
        )
        set_figure_title(
            fig,
            "連系線混雑別の価格分離・価格差・価格応答",
            subtitle="境界と30分コマを観測単位とする同時点の記述統計",
        )
        handles, labels = axes[0].get_legend_handles_labels()
        add_figure_legend(fig, handles, labels, columns=2)
        add_figure_note(
            fig,
            "混雑は計画潮流が利用可能容量の99%以上となる分析上の定義",
        )
        fig.subplots_adjust(left=0.07, right=0.98, top=0.76, bottom=0.20, wspace=0.38)
        return save_svg(
            fig,
            output_path,
            title="連系線混雑別の価格分離・価格差・価格応答",
            description=(
                "連系線の混雑時と非混雑時について、価格分離率、平均絶対価格差、"
                "1000メガワット追加時の価格応答を比較する3つの点図。"
            ),
            source=("日本卸電力取引所（JEPX）と電力広域的運営推進機関（OCCTO）の公表データ"),
        )
