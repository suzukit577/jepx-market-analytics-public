"""Plot interval estimates of the incremental predictive value of public fundamentals."""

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
from jepx_market_analytics.presentation.fundamental_value_models import (
    FundamentalModelName,
    FundamentalPairedComparison,
    FundamentalRecipeName,
    FundamentalValueFigureResult,
)

_MODEL_ORDER: tuple[FundamentalModelName, ...] = ("ridge", "lightgbm", "mlp")
_MODEL_LABELS = {"ridge": "Ridge", "lightgbm": "LightGBM", "mlp": "全結合NN"}
_RECIPE_ORDER: tuple[FundamentalRecipeName, ...] = (
    "weekly_proxy",
    "demand",
    "weather",
    "generation",
    "all_raw",
    "all_derived",
    "oracle_all",
)
_RECIPE_LABELS = {
    "weekly_proxy": "前週実績proxy",
    "demand": "需要",
    "weather": "気象",
    "generation": "発電",
    "all_raw": "全遅行実績",
    "all_derived": "全遅行実績＋派生",
    "oracle_all": "同日実績（非運用）",
}


def _comparison_color(row: FundamentalPairedComparison) -> str:
    """Color intervals by improvement, deterioration or inconclusive evidence."""
    if row.inference_result == "improvement_supported":
        return PRIMARY
    if row.inference_result == "degradation_supported":
        return ADVERSE
    return REFERENCE


def _draw_model_panel(
    ax: Axes,
    result: FundamentalValueFigureResult,
    model_name: FundamentalModelName,
    panel_label: str,
) -> None:
    """Show one model's differences from the market history baseline with 95% intervals."""
    indexed = {
        row.candidate_recipe: row
        for row in result.paired_feature_comparisons
        if row.model_name == model_name
    }
    rows = [indexed[name] for name in _RECIPE_ORDER]
    positions = np.arange(len(rows))
    add_reference_line(ax, 0, linestyle="-")
    for position, row in zip(positions, rows, strict=True):
        lower = row.mean_candidate_minus_reference - row.confidence_lower
        upper = row.confidence_upper - row.mean_candidate_minus_reference
        is_oracle = row.candidate_recipe == "oracle_all"
        ax.errorbar(
            row.mean_candidate_minus_reference,
            position,
            xerr=[[lower], [upper]],
            fmt="D" if is_oracle else "o",
            color=_comparison_color(row),
            markerfacecolor="white" if is_oracle else _comparison_color(row),
            markersize=MARKER_SIZE,
            capsize=3,
            linewidth=1.2,
            zorder=2,
        )
    ax.set_yticks(positions, [_RECIPE_LABELS[name] for name in _RECIPE_ORDER])
    ax.invert_yaxis()
    ax.set_xlabel("追加特徴 − 市場履歴の日次MAE差（円/kWh）")
    set_panel_title(ax, panel_label, _MODEL_LABELS[model_name])
    style_axes(ax, grid_axis="x", hide_left_spine=True)
    ax.tick_params(axis="y", length=0)


def build_fundamental_value_figure(result_path: Path, output_path: Path) -> Path:
    """Plot incremental predictive value across feature groups and models in SVG."""
    result = FundamentalValueFigureResult.model_validate_json(
        result_path.read_text(encoding="utf-8")
    )
    with publication_style():
        fig, axes = plt.subplots(1, 3, figsize=(13.2, 5.3), sharex=True)
        for label, model_name, ax in zip("abc", _MODEL_ORDER, axes, strict=True):
            _draw_model_panel(ax, result, model_name, label)
        set_figure_title(
            fig,
            "公開ファンダメンタルズの増分予測価値",
            subtitle=("東京、非重複90日評価期間4回。負値は市場履歴モデルからの改善、正値は悪化"),
        )
        legend_handles = (
            Line2D([], [], color=PRIMARY, marker="o", linestyle="none"),
            Line2D([], [], color=ADVERSE, marker="o", linestyle="none"),
            Line2D([], [], color=REFERENCE, marker="o", linestyle="none"),
            Line2D(
                [],
                [],
                color=REFERENCE,
                marker="D",
                markerfacecolor="white",
                linestyle="none",
            ),
        )
        add_figure_legend(
            fig,
            legend_handles,
            ("改善を支持", "悪化を支持", "区別できず", "同日実績・非運用"),
            columns=4,
        )
        add_figure_note(
            fig,
            "各モデルは外側学習期間内の3起点で条件を選択。日次MAE差の7日移動ブロック・ブートストラップ、2,000回再標本化",
        )
        fig.subplots_adjust(left=0.09, right=0.985, top=0.80, bottom=0.22, wspace=0.36)
        return save_svg(
            fig,
            output_path,
            title="公開ファンダメンタルズの増分予測価値",
            description=(
                "Ridge、LightGBM、全結合ニューラルネットワークについて、7つの特徴条件を"
                "市場履歴基準と比較した日次MAE差と95パーセント区間を示す。"
            ),
            source=(
                "日本卸電力取引所（JEPX）、電力広域的運営推進機関（OCCTO）、気象庁の公表データ"
            ),
        )
