"""Plot observed minus nominal rates for five day-ahead price curve methods."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes

from jepx_market_analytics.presentation.analysis_models import PathRiskModel
from jepx_market_analytics.presentation.figure_style import (
    MARKER_SIZE,
    PRIMARY,
    SECONDARY,
    add_figure_legend,
    add_figure_note,
    add_reference_line,
    publication_style,
    save_svg,
    set_figure_title,
    set_panel_title,
    style_axes,
)
from jepx_market_analytics.presentation.path_risk_models import (
    PathRiskFigureResult,
    RollingPathSummary,
)

_MODEL_ORDER: tuple[PathRiskModel, ...] = (
    "day_vector_bootstrap",
    "day_vector_bootstrap_additive",
    "filtered_day_vector_bootstrap",
    "factor_gaussian",
    "daily_ou",
)
_MODEL_LABELS = {
    "day_vector_bootstrap": "乗法再標本化",
    "day_vector_bootstrap_additive": "加法再標本化",
    "filtered_day_vector_bootstrap": "EWMA再標本化",
    "factor_gaussian": "因子正規",
    "daily_ou": "日次OU",
}


def _rows(
    result: PathRiskFigureResult,
    confidence_level: float,
) -> dict[PathRiskModel, RollingPathSummary]:
    """Map the five methods at one level to model names."""
    return {
        row.model: row
        for row in result.rolling_backtest.summaries
        if row.confidence_level == confidence_level
    }


def _rate_gap(row: RollingPathSummary, *, coverage: bool) -> float:
    """Subtract the nominal rate from the observed rate and convert to percentage points."""
    observed = row.mean_pointwise_interval_coverage_rate if coverage else row.exceedance_rate
    nominal = row.confidence_level if coverage else 1.0 - row.confidence_level
    return 100.0 * (observed - nominal)


def _draw_rate_gaps(
    ax: Axes,
    result: PathRiskFigureResult,
    *,
    coverage: bool,
    panel_label: str,
) -> None:
    """Show rate differences at 95% and 99% on a common zero axis."""
    positions = np.arange(len(_MODEL_ORDER))
    for offset, level, color, marker in (
        (-0.13, 0.95, PRIMARY, "o"),
        (0.13, 0.99, SECONDARY, "D"),
    ):
        selected = _rows(result, level)
        values = [_rate_gap(selected[model], coverage=coverage) for model in _MODEL_ORDER]
        ax.scatter(
            values,
            positions + offset,
            s=MARKER_SIZE**2,
            color=color,
            marker=marker,
            label=f"{level:.0%}水準" if panel_label == "a" else None,
            zorder=3,
        )
        for index, value in enumerate(values):
            horizontal_alignment = "left" if value >= 0 else "right"
            horizontal_offset = 4 if value >= 0 else -4
            ax.annotate(
                f"{value:+.2f} pp",
                (value, index + offset),
                xytext=(horizontal_offset, 0),
                textcoords="offset points",
                ha=horizontal_alignment,
                va="center",
                fontsize=7.2,
                color=color,
            )

    add_reference_line(ax, 0.0)
    ax.set_yticks(positions, [_MODEL_LABELS[model] for model in _MODEL_ORDER])
    ax.invert_yaxis()
    ax.set_xlabel("観測率 − 名目率（パーセントポイント）")
    ax.tick_params(axis="y", length=0)
    title = "点別価格区間の被覆率" if coverage else "累積損失VaRの超過率"
    set_panel_title(ax, panel_label, title)
    style_axes(ax, grid_axis="x", hide_left_spine=True)


def build_path_risk_backtest_figure(result_path: Path, output_path: Path) -> Path:
    """Plot rolling observed minus nominal rates for five methods in SVG."""
    result = PathRiskFigureResult.model_validate_json(result_path.read_text(encoding="utf-8"))
    gaps = [
        _rate_gap(row, coverage=coverage)
        for row in result.rolling_backtest.summaries
        for coverage in (False, True)
    ]
    # Give positive and negative deviations equal space and leave room for edge labels.
    limit = max(1.0, math.ceil(max(abs(value) for value in gaps) * 2.0) / 2.0 + 0.75)
    period_start, period_end = result.rolling_backtest.evaluation_period

    with publication_style():
        fig, axes = plt.subplots(1, 2, figsize=(10.0, 5.6), sharex=True)
        _draw_rate_gaps(axes[0], result, coverage=False, panel_label="a")
        _draw_rate_gaps(axes[1], result, coverage=True, panel_label="b")
        axes[0].set_xlim(-limit, limit)
        set_figure_title(
            fig,
            "翌日価格曲線シナリオの観測率 − 名目率",
            subtitle=(
                f"評価期間 {period_start.isoformat()}–{period_end.isoformat()}、"
                f"直前 {result.rolling_backtest.calibration_window_days} 日で各起点を再校正"
            ),
        )
        handles, labels = axes[0].get_legend_handles_labels()
        add_figure_legend(fig, handles, labels, columns=2)
        add_figure_note(
            fig,
            (
                f"各起点・各方式 {result.rolling_backtest.simulations_per_origin:,} 本。"
                "負は名目率未満、正は名目率超過"
            ),
        )
        fig.subplots_adjust(left=0.15, right=0.97, top=0.78, bottom=0.22, wspace=0.34)
        return save_svg(
            fig,
            output_path,
            title="翌日価格曲線シナリオの観測率 − 名目率",
            description=(
                "乗法・加法・EWMA再標本化、因子正規、日次OUについて、"
                "95パーセントおよび99パーセント水準の累積損失VaR超過率と"
                "点別価格区間被覆率が名目率から何パーセントポイント異なるかを示す。"
            ),
        )
