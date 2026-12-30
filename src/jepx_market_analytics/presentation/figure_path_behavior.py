"""
Show fixed sample paths and pointwise quantile bands for day-ahead scenarios on a common scale.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from jepx_market_analytics.presentation.analysis_models import PathRiskModel
from jepx_market_analytics.presentation.figure_style import (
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
from jepx_market_analytics.presentation.path_risk_models import (
    PathBehaviorPoint,
    PathBehaviorSamplePath,
    PathRiskFigureResult,
)

_MODEL_PANELS: tuple[tuple[PathRiskModel, str, str], ...] = (
    ("day_vector_bootstrap", "a", "乗法日次再標本化"),
    ("day_vector_bootstrap_additive", "b", "加法日次再標本化"),
    ("filtered_day_vector_bootstrap", "c", "EWMAフィルタ付き再標本化"),
    ("factor_gaussian", "d", "因子正規"),
    ("daily_ou", "e", "コマ別日次OU"),
)
_OUTER_BAND_COLOR = "#dbe6ef"
_INNER_BAND_COLOR = "#9fb7ca"
_SAMPLE_PATH_COLOR = "#5f5f5f"


def _model_rows(
    result: PathRiskFigureResult,
    model: PathRiskModel,
) -> tuple[PathBehaviorPoint, ...]:
    """Order the requested process's 48 slots for plotting."""
    selected = (row for row in result.path_behavior.rows if row.model == model)
    return tuple(sorted(selected, key=lambda row: row.slot))


def _with_initial(initial: float, values: Iterable[float]) -> np.ndarray:
    """Combine the shared initial price and 48 delivery slots into 49 points."""
    return np.asarray((initial, *values), dtype=float)


def _model_sample_paths(
    result: PathRiskFigureResult,
    model: PathRiskModel,
) -> tuple[PathBehaviorSamplePath, ...]:
    """Order the sampled scenarios for one process by generation sequence."""
    selected = (path for path in result.path_behavior.sample_paths if path.model == model)
    return tuple(sorted(selected, key=lambda path: path.path_index))


def _draw_process(
    ax: Axes,
    result: PathRiskFigureResult,
    *,
    model: PathRiskModel,
    panel_label: str,
    title: str,
) -> None:
    """Draw a median and two pointwise quantile bands from the common starting price."""
    rows = _model_rows(result, model)
    initial = result.path_behavior.initial_price_yen_per_kwh
    slots = np.arange(49)
    q05 = _with_initial(initial, (row.q05_yen_per_kwh for row in rows))
    q25 = _with_initial(initial, (row.q25_yen_per_kwh for row in rows))
    q50 = _with_initial(initial, (row.q50_yen_per_kwh for row in rows))
    q75 = _with_initial(initial, (row.q75_yen_per_kwh for row in rows))
    q95 = _with_initial(initial, (row.q95_yen_per_kwh for row in rows))

    ax.fill_between(
        slots,
        q05,
        q95,
        color=_OUTER_BAND_COLOR,
        alpha=0.82,
        linewidth=0,
        zorder=0.5,
    )
    ax.fill_between(
        slots,
        q25,
        q75,
        color=_INNER_BAND_COLOR,
        alpha=0.70,
        linewidth=0,
        zorder=0.7,
    )
    # Rasterize only the 500 paths. Keep quantile bands, medians and labels as scalable vectors.
    sample_segments = tuple(
        np.column_stack((slots, _with_initial(initial, sample.prices_yen_per_kwh)))
        for sample in _model_sample_paths(result, model)
    )
    ax.add_collection(
        LineCollection(
            sample_segments,
            colors=_SAMPLE_PATH_COLOR,
            alpha=0.08,
            linewidths=0.40,
            rasterized=True,
            zorder=1.2,
        )
    )
    ax.plot(
        slots,
        q50,
        color=PRIMARY,
        linewidth=1.35,
        zorder=3,
    )
    add_reference_line(
        ax,
        initial,
        orientation="horizontal",
    )
    ax.set_yscale("log")
    ax.set_xticks((0, 12, 24, 36, 48))
    ax.set_xlim(0, 48)
    set_panel_title(ax, panel_label, title)
    style_axes(ax, grid_axis="both")


def _legend_entries() -> tuple[tuple[object, ...], tuple[str, ...]]:
    """Provide legible legend proxies for faint curves."""
    handles: tuple[object, ...] = (
        Line2D((0, 1), (0, 0), color=_SAMPLE_PATH_COLOR, alpha=0.70, linewidth=0.8),
        Patch(facecolor=_OUTER_BAND_COLOR, edgecolor="none", alpha=0.82),
        Patch(facecolor=_INNER_BAND_COLOR, edgecolor="none", alpha=0.70),
        Line2D((0, 1), (0, 0), color=PRIMARY, linewidth=1.35),
        Line2D((0, 1), (0, 0), color=REFERENCE, linewidth=0.8, linestyle=(0, (4, 3))),
    )
    labels = (
        "固定抽出500曲線",
        "点別5–95%分位帯",
        "点別25–75%分位帯",
        "点別中央値",
        "共通初期価格",
    )
    return handles, labels


def build_path_behavior_figure(result_path: Path, output_path: Path) -> Path:
    """Plot sample paths and pointwise bands from a shared initial price for five methods in SVG."""
    result = PathRiskFigureResult.model_validate_json(result_path.read_text(encoding="utf-8"))
    behavior = result.path_behavior
    lower = min(
        min(row.q05_yen_per_kwh for row in behavior.rows),
        min(min(path.prices_yen_per_kwh) for path in behavior.sample_paths),
    )
    upper = max(
        max(row.q95_yen_per_kwh for row in behavior.rows),
        max(max(path.prices_yen_per_kwh) for path in behavior.sample_paths),
    )

    with publication_style():
        fig, axes = plt.subplots(3, 2, figsize=(9.6, 9.2), sharex=True, sharey=True)
        for ax, (model, panel_label, title) in zip(axes.flat[:5], _MODEL_PANELS, strict=True):
            _draw_process(
                ax,
                result,
                model=model,
                panel_label=panel_label,
                title=title,
            )
        axes[2, 1].set_visible(False)
        for row in range(3):
            axes[row, 0].set_ylabel("価格（円/kWh、対数軸）")
        axes[2, 0].set_xlabel("受渡コマ")
        axes[0, 0].set_ylim(
            max(behavior.price_floor_yen_per_kwh, lower / 1.2),
            upper * 1.2,
        )
        set_figure_title(
            fig,
            "翌日価格曲線シナリオの分布",
            subtitle=(
                f"条件日 {behavior.conditioning_date.isoformat()}、"
                f"受渡日 {behavior.delivery_date.isoformat()}、"
                f"各方式 {behavior.simulations:,} 本"
            ),
        )
        handles, labels = _legend_entries()
        add_figure_legend(fig, handles, labels, columns=5, y=0.105)
        add_figure_note(
            fig,
            (
                "0は共通初期価格。帯はコマ別で同時予測区間ではない。"
                "500曲線は生成順序から等間隔抽出。コマ順は観測時刻ではなく受渡順。\n"
                f"価格範囲 {behavior.price_floor_yen_per_kwh:g}–"
                f"{behavior.price_cap_yen_per_kwh:g} 円/kWh"
            ),
            y=0.034,
        )
        fig.subplots_adjust(left=0.10, right=0.98, top=0.84, bottom=0.25, hspace=0.38, wspace=0.24)
        return save_svg(
            fig,
            output_path,
            title="翌日価格曲線シナリオの分布",
            description=(
                "同じ観測履歴から生成した乗法・加法・EWMA再標本化、因子正規、"
                "日次OUの翌日48コマについて、結果を見ず等間隔に"
                "固定抽出した500曲線、"
                "中央値、25–75パーセント点別分位帯、5–95パーセント点別分位帯を"
                "共通の対数価格軸で示す。コマ順は受渡順であり観測時刻ではない。"
            ),
        )
