"""Plot multi-origin forecast errors and differences from the prior-day same-slot baseline."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.lines import Line2D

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
from jepx_market_analytics.presentation.rolling_forecast_models import (
    RollingForecastFigureResult,
    RollingModelName,
)

_MODEL_ORDER: tuple[RollingModelName, ...] = (
    "ridge",
    "lightgbm",
    "mlp",
    "naive_previous_day",
    "naive_previous_week",
    "naive_seasonal_median",
)
_MODEL_LABELS = {
    "ridge": "Ridge",
    "lightgbm": "LightGBM",
    "mlp": "全結合NN",
    "naive_previous_day": "前日同コマ",
    "naive_previous_week": "前週同コマ",
    "naive_seasonal_median": "同曜日中央値",
}
_LEARNED_MODELS = {"ridge", "lightgbm", "mlp"}


def _draw_mae(ax: Axes, result: RollingForecastFigureResult) -> None:
    """Show mean MAE by model with the range across origins."""
    summaries = {row.model_name: row for row in result.model_stability}
    rows = [summaries[name] for name in _MODEL_ORDER]
    means = np.asarray([row.mean_mae_yen_per_kwh for row in rows])
    lower = means - np.asarray([row.minimum_mae_yen_per_kwh for row in rows])
    upper = np.asarray([row.maximum_mae_yen_per_kwh for row in rows]) - means
    positions = np.arange(len(rows))
    for index, (name, value) in enumerate(zip(_MODEL_ORDER, means, strict=True)):
        learned = name in _LEARNED_MODELS
        ax.errorbar(
            value,
            index,
            xerr=[[lower[index]], [upper[index]]],
            fmt="o" if learned else "s",
            color=PRIMARY if learned else REFERENCE,
            markersize=MARKER_SIZE,
            capsize=3,
            linewidth=1.2,
            zorder=2,
        )
        ax.annotate(
            f"{value:.3f}",
            (value, index),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            fontsize=8,
        )
    ax.set_yticks(positions, [_MODEL_LABELS[name] for name in _MODEL_ORDER])
    ax.invert_yaxis()
    ax.set_xlabel("4起点の平均MAE（円/kWh）")
    set_panel_title(ax, "a", "平均MAEと起点間の範囲")
    style_axes(ax, grid_axis="x", hide_left_spine=True)
    ax.tick_params(axis="y", length=0)


def _draw_loss_difference(ax: Axes, result: RollingForecastFigureResult) -> None:
    """Plot daily MAE differences from the prior-day slot with 95% confidence intervals."""
    comparisons = {row.candidate_model: row for row in result.paired_loss_comparisons}
    order: tuple[RollingModelName, ...] = (
        "ridge",
        "lightgbm",
        "mlp",
        "naive_previous_week",
        "naive_seasonal_median",
    )
    rows = [comparisons[name] for name in order]
    values = np.asarray([row.mean_candidate_minus_reference for row in rows])
    lower = values - np.asarray([row.confidence_lower for row in rows])
    upper = np.asarray([row.confidence_upper for row in rows]) - values
    positions = np.arange(len(rows))
    add_reference_line(ax, 0, linestyle="-")
    for index, value in enumerate(values):
        reduced_error = value < 0
        ax.errorbar(
            value,
            index,
            xerr=[[lower[index]], [upper[index]]],
            fmt="o" if reduced_error else "D",
            color=PRIMARY if reduced_error else ADVERSE,
            markersize=MARKER_SIZE,
            capsize=3,
            linewidth=1.2,
            zorder=2,
        )
    ax.set_yticks(positions, [_MODEL_LABELS[name] for name in order])
    ax.invert_yaxis()
    ax.set_xlabel("候補 − 前日同コマの日次MAE差（円/kWh）")
    set_panel_title(ax, "b", "対標本平均差と95%区間")
    style_axes(ax, grid_axis="x", hide_left_spine=True)
    ax.tick_params(axis="y", length=0)


def build_rolling_forecast_figure(result_path: Path, output_path: Path) -> Path:
    """Plot multi-origin model ranks and paired loss differences in SVG."""
    result = RollingForecastFigureResult.model_validate_json(
        result_path.read_text(encoding="utf-8")
    )
    with publication_style():
        # Use a two-column figure width to accommodate the right panel's Japanese axis labels and
        # five series.
        fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.8))
        _draw_mae(axes[0], result)
        _draw_loss_difference(axes[1], result)
        set_figure_title(
            fig,
            "翌日価格予測の複数起点比較",
            subtitle="非重複の90日評価期間4回。右パネルの負値は前日同コマより小さい誤差",
        )
        legend_handles = (
            Line2D([], [], color=PRIMARY, marker="o", linestyle="none", label="学習モデル"),
            Line2D([], [], color=REFERENCE, marker="s", linestyle="none", label="単純基準"),
        )
        add_figure_legend(
            fig,
            legend_handles,
            ("学習モデル", "単純基準"),
            columns=2,
        )
        add_figure_note(fig, "対標本7日移動ブロック・ブートストラップ、2,000回再標本化")
        fig.subplots_adjust(left=0.14, right=0.98, top=0.80, bottom=0.20, wspace=0.42)
        return save_svg(
            fig,
            output_path,
            title="翌日価格予測の複数起点比較",
            description=(
                "Ridge、LightGBM、全結合NNと3つの単純基準を4つの非重複評価期間で比較し、"
                "平均MAEの範囲と前日同コマ基準に対する日次損失差の信頼区間を示す。"
            ),
        )
