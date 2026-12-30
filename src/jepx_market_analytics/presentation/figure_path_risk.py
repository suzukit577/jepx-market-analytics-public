"""Plot VaR and expected shortfall for day-ahead price curve scenarios."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes

from jepx_market_analytics.presentation.analysis_models import PathRiskModel
from jepx_market_analytics.presentation.figure_style import (
    ADVERSE,
    LIGHT_REFERENCE,
    MARKER_SIZE,
    PRIMARY,
    add_figure_legend,
    add_figure_note,
    publication_style,
    save_svg,
    set_figure_title,
    set_panel_title,
    style_axes,
)
from jepx_market_analytics.presentation.models import DashboardResult

_MODEL_ORDER: tuple[PathRiskModel, ...] = (
    "day_vector_bootstrap",
    "day_vector_bootstrap_additive",
    "filtered_day_vector_bootstrap",
    "factor_gaussian",
    "daily_ou",
)
_MODEL_NAMES = {
    "day_vector_bootstrap": "乗法再標本化",
    "day_vector_bootstrap_additive": "加法再標本化",
    "filtered_day_vector_bootstrap": "EWMA再標本化",
    "factor_gaussian": "因子正規",
    "daily_ou": "日次OU",
}


def _draw_level(
    ax: Axes,
    result: DashboardResult,
    *,
    confidence_level: float,
    panel_label: str,
) -> None:
    """Draw the gap from VaR to expected shortfall at one confidence level."""
    rows = {
        row.model: row
        for row in result.path_risk.estimates
        if row.confidence_level == confidence_level
    }
    positions = np.arange(len(_MODEL_ORDER))
    var = np.asarray([rows[model].var_yen / 1_000_000 for model in _MODEL_ORDER])
    expected_shortfall = np.asarray(
        [rows[model].expected_shortfall_yen / 1_000_000 for model in _MODEL_ORDER]
    )
    show_legend = panel_label == "a"

    # Use endpoints on a common scale to show the gap between the two metrics.
    ax.hlines(positions, var, expected_shortfall, color=LIGHT_REFERENCE, linewidth=2.4, zorder=1)
    ax.scatter(
        var,
        positions,
        s=MARKER_SIZE**2,
        facecolor="white",
        edgecolor=PRIMARY,
        linewidth=1.3,
        label="VaR" if show_legend else None,
        zorder=3,
    )
    ax.scatter(
        expected_shortfall,
        positions,
        s=(MARKER_SIZE + 0.5) ** 2,
        color=ADVERSE,
        marker="D",
        label="Expected Shortfall" if show_legend else None,
        zorder=3,
    )
    ax.set_yticks(positions, [_MODEL_NAMES[model] for model in _MODEL_ORDER])
    ax.invert_yaxis()
    ax.set_xlabel("累積購入コスト損失（百万円）")
    ax.tick_params(axis="y", length=0)
    set_panel_title(ax, panel_label, f"{confidence_level:.0%}水準")
    style_axes(ax, grid_axis="x", hide_left_spine=True)

    for index, (var_value, es_value) in enumerate(zip(var, expected_shortfall, strict=True)):
        ax.annotate(
            f"{var_value:.2f}",
            (var_value, index),
            xytext=(0, -9),
            textcoords="offset points",
            ha="center",
            va="top",
            fontsize=7.5,
            color=PRIMARY,
        )
        ax.annotate(
            f"{es_value:.2f}",
            (es_value, index),
            xytext=(0, 9),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=7.5,
            color=ADVERSE,
        )


def build_path_risk_figure(result_path: Path, output_path: Path) -> Path:
    """Plot VaR and expected shortfall for five price curve generators in SVG."""
    result = DashboardResult.model_validate_json(result_path.read_text(encoding="utf-8"))
    maximum = max(row.expected_shortfall_yen for row in result.path_risk.estimates) / 1_000_000
    simulations = result.path_risk.estimates[0].simulations

    with publication_style():
        fig, axes = plt.subplots(1, 2, figsize=(9.6, 5.6), sharex=True)
        _draw_level(axes[0], result, confidence_level=0.95, panel_label="a")
        _draw_level(axes[1], result, confidence_level=0.99, panel_label="b")
        axes[0].set_xlim(0, maximum * 1.12)
        set_figure_title(
            fig,
            "翌日価格曲線シナリオのVaRとExpected Shortfall",
            subtitle=(
                "翌日累積購入コスト損失、"
                f"校正期間 {result.path_risk.calibration_start.isoformat()}–"
                f"{result.path_risk.calibration_end.isoformat()}、各方式 {simulations:,} 本"
            ),
        )
        handles, labels = axes[0].get_legend_handles_labels()
        add_figure_legend(fig, handles, labels, columns=2)
        add_figure_note(
            fig,
            "直前日同コマ価格の累積購入コストを参照値とする。金額単位は百万円",
        )
        fig.subplots_adjust(left=0.16, right=0.97, top=0.78, bottom=0.22, wspace=0.30)
        return save_svg(
            fig,
            output_path,
            title="翌日価格曲線シナリオのVaRとExpected Shortfall",
            description=(
                "乗法・加法・EWMA再標本化、因子正規、日次OUについて、"
                "95パーセントおよび99パーセント水準のVaRとExpected Shortfallを"
                "共通の金額軸で示す。"
            ),
        )
