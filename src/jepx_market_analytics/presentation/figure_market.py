"""Plot unaggregated half-hour prices and long-term trends for publication."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt

from jepx_market_analytics.presentation.figure_output import save_svg
from jepx_market_analytics.presentation.figure_style import (
    DATA_LINE_WIDTH,
    PRIMARY,
    SECONDARY,
    add_figure_legend,
    add_figure_note,
    publication_style,
    set_figure_title,
    set_panel_title,
    style_axes,
)
from jepx_market_analytics.presentation.market_eda_models import (
    load_market_eda_observed_result,
)
from jepx_market_analytics.presentation.models import DashboardResult


def build_market_eda_figure(
    dashboard_result_path: Path,
    market_eda_path: Path,
    output_path: Path,
) -> Path:
    """Combine the last complete day of 48 slots and monthly means in two SVG panels."""
    dashboard = DashboardResult.model_validate_json(
        dashboard_result_path.read_text(encoding="utf-8")
    )
    observed = load_market_eda_observed_result(market_eda_path)
    dashboard_period = (dashboard.period.start, dashboard.period.end)
    # Check target and delivery period alignment before combining two snapshots.
    if observed.target_area != "tokyo" or observed.delivery_period != dashboard_period:
        raise ValueError("Market figure inputs must cover Tokyo and the same delivery period.")
    rows = observed.observed_day_price.rows
    # Place observations at slot midpoints to mark midnight at both day boundaries.
    hours = np.asarray([(row.slot - 0.5) / 2 for row in rows], dtype=np.float64)
    target_prices = np.asarray([row.target_price_yen_per_kwh for row in rows], dtype=np.float64)
    system_prices = np.asarray([row.system_price_yen_per_kwh for row in rows], dtype=np.float64)
    months = [point.month for point in dashboard.market.monthly]
    monthly_prices = [point.mean_system_price_yen_per_kwh for point in dashboard.market.monthly]
    month_positions = np.arange(len(months))
    delivery_date = rows[0].delivery_date

    with publication_style():
        fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.4))
        intraday, monthly = axes

        target_line = intraday.plot(
            hours,
            target_prices,
            color=PRIMARY,
            linewidth=DATA_LINE_WIDTH,
            label="東京エリア価格",
        )[0]
        system_line = intraday.plot(
            hours,
            system_prices,
            color=SECONDARY,
            linewidth=DATA_LINE_WIDTH,
            linestyle=(0, (4, 2)),
            label="システムプライス",
        )[0]
        set_panel_title(
            intraday,
            "a",
            f"{delivery_date.isoformat()}の30分値（集約なし）",
        )
        intraday.set_xlim(0, 24)
        intraday.set_xticks((0, 6, 12, 18, 24))
        intraday.set_xlabel("受渡時刻（時）")
        intraday.set_ylabel("価格（円/kWh）")
        style_axes(intraday, grid_axis="both")

        monthly.plot(
            month_positions,
            monthly_prices,
            color=SECONDARY,
            linewidth=DATA_LINE_WIDTH,
        )
        set_panel_title(monthly, "b", "30分値から算出した月平均")
        monthly.set_xlabel("受渡月")
        monthly.set_ylabel("システムプライス（円/kWh）")
        # Use yearly ticks to avoid overlapping dates in the narrow right panel.
        tick_positions = [*month_positions[::12]]
        monthly.set_xticks(
            tick_positions,
            [months[index].strftime("%Y-%m") for index in tick_positions],
        )
        style_axes(monthly, grid_axis="both")

        set_figure_title(
            fig,
            "JEPX一日前市場価格の30分値と月次推移",
            subtitle=(
                f"東京エリア、{observed.delivery_period[0].isoformat()} – "
                f"{observed.delivery_period[1].isoformat()}"
            ),
        )
        add_figure_legend(
            fig,
            (target_line, system_line),
            ("東京エリア価格", "システムプライス"),
            columns=2,
        )
        add_figure_note(
            fig,
            "(a) 分析期間の最終完全日を固定規則で選択、(b) 30分値を暦月ごとに平均",
        )
        fig.subplots_adjust(left=0.08, right=0.98, top=0.83, bottom=0.20, wspace=0.28)
        return save_svg(
            fig,
            output_path,
            title="JEPX一日前市場価格の30分値と月次推移",
            description=(
                f"{delivery_date.isoformat()}の東京エリア価格とシステムプライスを"
                "集約せず48コマで示し、分析期間の月平均システムプライスと並べた図。"
            ),
        )
