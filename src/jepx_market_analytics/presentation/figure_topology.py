"""Plot forecasts with additional TDA features for publication."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.axes import Axes

from jepx_market_analytics.presentation.figure_style import (
    ADVERSE,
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
from jepx_market_analytics.presentation.topology_models import (
    ForecastLossComparison,
    TopologyFigureResult,
)


def _draw_loss_difference(
    ax: Axes,
    comparison: ForecastLossComparison,
    *,
    panel_label: str,
    title: str,
    x_label: str,
    decimals: int,
) -> None:
    """Show loss differences and intervals for adding PH to conventional statistics."""
    value = comparison.mean_candidate_minus_reference
    lower = value - comparison.confidence_lower
    upper = comparison.confidence_upper - value
    reduced_loss = value < 0
    add_reference_line(ax, 0, linestyle="-")
    ax.errorbar(
        value,
        0,
        xerr=[[lower], [upper]],
        fmt="o" if reduced_loss else "D",
        color=PRIMARY if reduced_loss else ADVERSE,
        markersize=MARKER_SIZE + 0.5,
        capsize=4,
        linewidth=1.3,
        zorder=2,
    )
    ax.annotate(
        (
            f"{value:+.{decimals}f} "
            f"[{comparison.confidence_lower:+.{decimals}f}, "
            f"{comparison.confidence_upper:+.{decimals}f}]"
        ),
        (value, 0),
        xytext=(0, 12),
        textcoords="offset points",
        ha="center",
        fontsize=8,
    )
    minimum = min(0, comparison.confidence_lower)
    maximum = max(0, comparison.confidence_upper)
    span = maximum - minimum
    ax.set_xlim(minimum - span * 0.18, maximum + span * 0.18)
    ax.set_ylim(-0.65, 0.65)
    ax.set_yticks((0,), ("PH追加 − 通常統計",))
    ax.set_xlabel(x_label)
    set_panel_title(ax, panel_label, title)
    style_axes(ax, grid_axis="x", hide_left_spine=True)
    ax.tick_params(axis="y", length=0)


def build_topology_ablation_figure(result_path: Path, output_path: Path) -> Path:
    """Plot primary loss differences from daily curve PH features in SVG."""
    result = TopologyFigureResult.model_validate_json(result_path.read_text(encoding="utf-8"))
    inference = {row.task: row for row in result.forecast_incremental_ph_test}
    regression = inference["daily_max_regression"]
    classification = inference["spike_classification"]

    with publication_style():
        fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.2))
        _draw_loss_difference(
            axes[0],
            regression,
            panel_label="a",
            title="翌日最大価格回帰",
            x_label="絶対誤差差（円/kWh）",
            decimals=3,
        )
        _draw_loss_difference(
            axes[1],
            classification,
            panel_label="b",
            title="翌日スパイク分類",
            x_label="Brier損失差",
            decimals=4,
        )
        set_figure_title(
            fig,
            "PH特徴追加による対標本損失差",
            subtitle="通常の曲線統計へPH要約を追加。正は損失増加、負は損失減少",
        )
        add_figure_note(
            fig,
            (
                f"{regression.evaluation_days:,}評価日、"
                f"{regression.block_length_days}日移動ブロック、"
                f"{regression.bootstrap_resamples:,}回再標本化"
            ),
        )
        fig.subplots_adjust(left=0.17, right=0.96, top=0.78, bottom=0.22, wspace=0.38)
        return save_svg(
            fig,
            output_path,
            title="PH特徴追加による対標本損失差",
            description=(
                "通常の曲線統計へ日次価格曲線のPersistent Homology特徴を追加した際の、"
                "翌日最大価格の絶対誤差差とスパイク分類のBrier損失差を"
                "95パーセント移動ブロック・ブートストラップ区間とともに示す。"
            ),
        )
