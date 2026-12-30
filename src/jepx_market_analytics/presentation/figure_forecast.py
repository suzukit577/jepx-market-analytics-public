"""Plot the effect of adding fundamentals to day-ahead forecasts."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes

from jepx_market_analytics.presentation.figure_style import (
    ADVERSE,
    LIGHT_REFERENCE,
    MARKER_SIZE,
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

_MODEL_NAMES = {
    "ridge": "Ridge",
    "lightgbm": "LightGBM",
    "mlp": "全結合NN",
}


def _model_ratios(
    result: DashboardResult,
    models: tuple[str, ...],
) -> tuple[list[str], list[float], list[float]]:
    """Align MAE ratios for additional fundamentals relative to base features."""
    metrics: dict[str, float] = {
        row.model_name: row.mae_yen_per_kwh for row in result.forecast.metrics
    }
    labels = [_MODEL_NAMES[model] for model in models]
    ratios = [metrics[f"{model}_fundamentals"] / metrics[model] for model in models]
    changes = [(ratio - 1) * 100 for ratio in ratios]
    return labels, ratios, changes


def _draw_ratios(
    ax: Axes,
    labels: list[str],
    ratios: list[float],
    changes: list[float],
    *,
    panel_label: str,
    title: str,
) -> None:
    """Show MAE ratios on a common scale within each model."""
    positions = np.arange(len(labels))
    ax.hlines(positions, 1, ratios, color=LIGHT_REFERENCE, linewidth=1.5, zorder=1)
    ax.scatter(
        np.ones(len(labels)),
        positions,
        facecolors="white",
        edgecolors=REFERENCE,
        linewidths=1.2,
        s=MARKER_SIZE**2,
        label="市場履歴のみ（1倍）",
        zorder=2,
    )
    ax.scatter(
        ratios,
        positions,
        color=ADVERSE,
        marker="D",
        s=(MARKER_SIZE - 0.5) ** 2,
        label="+ ファンダメンタルズ",
        zorder=3,
    )
    add_reference_line(ax, 1)
    ax.set_yticks(positions, labels)
    ax.invert_yaxis()
    ax.set_xscale("log", base=2)
    ax.set_xlim(0.9, 4.4)
    ax.set_xticks((1, 2, 4), ("1倍", "2倍", "4倍"))
    ax.set_xlabel("MAE比（追加後 / 市場履歴のみ）")
    set_panel_title(ax, panel_label, title)
    style_axes(ax, grid_axis="x", hide_left_spine=True)
    ax.tick_params(axis="y", length=0)
    for position, (ratio, change) in enumerate(zip(ratios, changes, strict=True)):
        ax.annotate(
            f"{change:+.1f}%",
            (ratio, position),
            xytext=(7, 0),
            textcoords="offset points",
            va="center",
            fontsize=8,
        )


def build_forecast_feature_figure(result_path: Path, output_path: Path) -> Path:
    """Plot MAE with fundamentals relative to market history in SVG."""
    result = DashboardResult.model_validate_json(result_path.read_text(encoding="utf-8"))
    linear_and_tree = _model_ratios(result, ("ridge", "lightgbm"))
    neural_network = _model_ratios(result, ("mlp",))

    with publication_style():
        fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.4), sharex=True)
        _draw_ratios(
            axes[0],
            *linear_and_tree,
            panel_label="a",
            title="線形・勾配ブースティング",
        )
        _draw_ratios(
            axes[1],
            *neural_network,
            panel_label="b",
            title="全結合NN",
        )
        set_figure_title(
            fig,
            "公開ファンダメンタルズ追加前後の予測誤差",
            subtitle="同じ時間順分割とモデルで、市場履歴のみのMAEを1として比較",
        )
        handles, legend_labels = axes[0].get_legend_handles_labels()
        add_figure_legend(fig, handles, legend_labels, columns=2)
        add_figure_note(
            fig,
            (
                f"評価期間 {result.forecast.evaluation_start.isoformat()} – "
                f"{result.forecast.evaluation_end.isoformat()}。"
                "前日同コマとの絶対誤差比較は結果表を参照"
            ),
        )
        fig.subplots_adjust(left=0.12, right=0.96, top=0.80, bottom=0.22, wspace=0.34)
        return save_svg(
            fig,
            output_path,
            title="公開ファンダメンタルズ追加前後の予測誤差",
            description=(
                "Ridge、LightGBM、全結合NNについて、市場履歴だけの平均絶対誤差を1とし、"
                "遅行した需要、気象、公開発電実績を追加した平均絶対誤差の比を共通軸で示す。"
            ),
            source=(
                "日本卸電力取引所（JEPX）・電力広域的運営推進機関（OCCTO）の公表データと"
                "気象庁ホームページの観測データ"
            ),
        )
