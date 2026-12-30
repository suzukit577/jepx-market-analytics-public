"""Plot day-ahead forecasts across nine areas for publication."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

from jepx_market_analytics.presentation.area_models import AreaComparisonResult, AreaModel
from jepx_market_analytics.presentation.figure_style import (
    DIVERGING_PALETTE,
    INK,
    add_figure_note,
    publication_style,
    save_svg,
    set_figure_title,
    style_axes,
)

_AREA_NAMES = {
    "hokkaido": "北海道",
    "tohoku": "東北",
    "tokyo": "東京",
    "chubu": "中部",
    "hokuriku": "北陸",
    "kansai": "関西",
    "chugoku": "中国",
    "shikoku": "四国",
    "kyushu": "九州",
}
_HEATMAP_MODELS: tuple[tuple[AreaModel, str], ...] = (
    ("naive_previous_week", "前週同コマ"),
    ("naive_seasonal_median", "曜日・コマ中央値"),
    ("ridge", "Ridge"),
    ("lightgbm", "LightGBM"),
    ("mlp", "全結合NN"),
)


def _improvement_matrix(result: AreaComparisonResult) -> np.ndarray:
    """Calculate MAE improvements over the same slot on the previous day."""
    values: list[list[float]] = []
    for area in result.areas:
        metrics = {
            row.model_name: row.mae_yen_per_kwh
            for row in result.forecast_metrics
            if row.area == area
        }
        reference = metrics["naive_previous_day"]
        # Compare performance against the baseline while accounting for regional differences in
        # absolute error.
        values.append([100 * (1 - metrics[model] / reference) for model, _ in _HEATMAP_MODELS])
    return np.asarray(values, dtype=float)


def build_area_comparison_figure(result_path: Path, output_path: Path) -> Path:
    """Compare candidate MAE improvements across nine areas in SVG."""
    result = AreaComparisonResult.model_validate_json(result_path.read_text(encoding="utf-8"))
    matrix = _improvement_matrix(result)
    # Scale colors symmetrically so intensity shows the size of improvements and declines.
    color_limit = max(float(np.max(np.abs(matrix))), 1.0)
    norm = TwoSlopeNorm(vmin=-color_limit, vcenter=0, vmax=color_limit)
    color_map = LinearSegmentedColormap.from_list("mae_change", DIVERGING_PALETTE)
    with publication_style():
        fig, ax = plt.subplots(figsize=(9.6, 5.6))
        # Draw all 45 cells as SVG rectangles for browser and Markdown preview compatibility.
        mesh = ax.pcolormesh(matrix, cmap=color_map, norm=norm, shading="nearest")
        ax.set_ylim(len(result.areas) - 0.5, -0.5)
        ax.set_xticks(
            np.arange(len(_HEATMAP_MODELS)),
            [label for _, label in _HEATMAP_MODELS],
            rotation=18,
            ha="right",
            rotation_mode="anchor",
        )
        ax.set_yticks(
            np.arange(len(result.areas)),
            [_AREA_NAMES[area] for area in result.areas],
        )
        set_figure_title(
            fig,
            "9エリアの前日同コマ基準MAE低下率",
            subtitle="前日同コマに対するMAE低下率。正は誤差減少、負は誤差増加",
        )
        for row_index in range(matrix.shape[0]):
            for column_index in range(matrix.shape[1]):
                value = matrix[row_index, column_index]
                # Use white text on dark cells to keep both extremes legible.
                text_color = "white" if abs(value) >= color_limit * 0.55 else INK
                ax.text(
                    column_index,
                    row_index,
                    f"{value:+.1f}%",
                    ha="center",
                    va="center",
                    color=text_color,
                    fontsize=8.5,
                )
        # Discrete colors avoid embedded raster images and work in local SVG previews.
        colorbar = fig.colorbar(
            mesh,
            ax=ax,
            boundaries=np.linspace(-color_limit, color_limit, 9),
            fraction=0.035,
            pad=0.03,
        )
        colorbar.set_label("MAE低下率（%）")
        colorbar.outline.set_visible(False)
        style_axes(ax, grid_axis="none")
        ax.tick_params(axis="both", length=0)
        ax.spines[:].set_visible(False)
        add_figure_note(fig, "評価期間 2025-10-01 – 2026-10-03")
        fig.subplots_adjust(left=0.10, right=0.91, top=0.84, bottom=0.18)
        return save_svg(
            fig,
            output_path,
            title="9エリアの前日同コマ基準MAE低下率",
            description=(
                "前日同コマの平均絶対誤差を基準として、全9エリアで同じ5候補の"
                "MAE低下率を比較するヒートマップ。正の値は誤差減少を示す。"
            ),
        )
