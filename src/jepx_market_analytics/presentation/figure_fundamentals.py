"""Plot correlations between public fundamentals and prices."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes

from jepx_market_analytics.presentation.figure_style import (
    ADVERSE,
    LIGHT_REFERENCE,
    MARKER_SIZE,
    PRIMARY,
    add_figure_note,
    add_reference_line,
    publication_style,
    save_svg,
    set_figure_title,
    set_panel_title,
    style_axes,
)
from jepx_market_analytics.presentation.models import DashboardResult

_DAILY_FACTORS = {
    "demand": "需要",
    "temperature": "気温",
    "solar_radiation": "日射量",
    "gas_generation": "ガス火力公表発電量",
    "coal_generation": "石炭火力公表発電量",
    "nuclear_generation": "原子力公表発電量",
    "hydro_generation": "水力公表発電量",
}
_MONTHLY_FACTORS = {
    "coal_import": "石炭輸入単価",
    "crude_oil_import": "原油輸入単価",
    "lng_import": "LNG輸入単価",
}


def _correlations(
    result: DashboardResult,
    *,
    frequency: str,
    price_measure: str,
    names: dict[str, str],
) -> tuple[list[str], list[float]]:
    """Select valid correlations in display order by frequency and price measure."""
    by_factor = {
        row.factor: row.pearson_correlation
        for row in result.fundamentals.correlations
        if row.frequency == frequency
        and row.price_measure == price_measure
        and row.status == "ok"
        and row.pearson_correlation is not None
    }
    values = [by_factor[factor] for factor in names]
    if any(value is None for value in values):
        raise ValueError("Selected fundamentals correlations must be available.")
    return list(names.values()), values


def _draw_correlations(
    ax: Axes,
    labels: list[str],
    values: list[float],
    *,
    panel_label: str,
    title: str,
    axis_limit: float,
) -> None:
    """Show correlations on a shared axis centered on zero."""
    positions = np.arange(len(values))
    ax.hlines(positions, 0, values, color=LIGHT_REFERENCE, linewidth=1.2, zorder=1)
    for position, value in zip(positions, values, strict=True):
        positive = value >= 0
        ax.plot(
            value,
            position,
            marker="o" if positive else "s",
            markersize=MARKER_SIZE,
            color=PRIMARY if positive else ADVERSE,
            linestyle="none",
            zorder=2,
        )
        offset = 5 if positive else -5
        ax.annotate(
            f"{value:.2f}",
            (value, position),
            xytext=(offset, 0),
            textcoords="offset points",
            ha="left" if positive else "right",
            va="center",
            fontsize=8,
        )
    add_reference_line(ax, 0)
    ax.set_yticks(positions, labels)
    ax.invert_yaxis()
    ax.set_xlim(-axis_limit, axis_limit)
    ax.set_xlabel("Pearson相関係数")
    set_panel_title(ax, panel_label, title)
    style_axes(ax, grid_axis="x", hide_left_spine=True)
    ax.tick_params(axis="y", length=0, labelsize=8.5)


def build_fundamentals_figure(result_path: Path, output_path: Path) -> Path:
    """
    Plot contemporaneous correlations for daily factors and monthly fuel costs in two SVG panels.
    """
    result = DashboardResult.model_validate_json(result_path.read_text(encoding="utf-8"))
    daily_labels, daily_values = _correlations(
        result,
        frequency="daily",
        price_measure="daily_mean",
        names=_DAILY_FACTORS,
    )
    monthly_labels, monthly_values = _correlations(
        result,
        frequency="monthly",
        price_measure="monthly_mean",
        names=_MONTHLY_FACTORS,
    )
    # Center both panels on zero to give equal magnitudes equal distances.
    maximum = max(abs(value) for value in (*daily_values, *monthly_values))
    axis_limit = max(0.2, np.ceil(maximum * 10) / 10 + 0.1)

    with publication_style():
        fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.8), gridspec_kw={"width_ratios": (1.35, 1)})
        _draw_correlations(
            axes[0],
            daily_labels,
            daily_values,
            panel_label="a",
            title=f"日平均価格（{result.fundamentals.daily_observations:,}日）",
            axis_limit=axis_limit,
        )
        _draw_correlations(
            axes[1],
            monthly_labels,
            monthly_values,
            panel_label="b",
            title=f"月平均価格（{result.fundamentals.complete_fuel_months}か月）",
            axis_limit=axis_limit,
        )
        set_figure_title(
            fig,
            "東京エリア価格と公開ファンダメンタルズの同時点相関",
            subtitle="季節、共通トレンド、他要因を調整していない記述統計",
        )
        add_figure_note(
            fig,
            "相関係数は因果効果、翌日予測力、個別発電所の限界費用を示さない",
        )
        fig.subplots_adjust(left=0.20, right=0.97, top=0.80, bottom=0.17, wspace=0.48)
        return save_svg(
            fig,
            output_path,
            title="東京エリア価格と公開ファンダメンタルズの同時点相関",
            description=(
                "東京エリアの日平均価格と需要、気象、公開発電実績の相関、ならびに"
                "月平均価格と全国燃料輸入単価の代理指標の相関を、ゼロ対称の共通軸で示す。"
            ),
            source=(
                "日本卸電力取引所（JEPX）・電力広域的運営推進機関（OCCTO）の公表データ、"
                "気象庁ホームページの観測データ、財務省『貿易統計』"
            ),
        )
