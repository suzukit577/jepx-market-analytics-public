"""Generate selected documentation figures from pinned public results."""

from __future__ import annotations

from pathlib import Path

from jepx_market_analytics.presentation.figure_area import build_area_comparison_figure
from jepx_market_analytics.presentation.figure_forecast import build_forecast_feature_figure
from jepx_market_analytics.presentation.figure_fundamental_value import (
    build_fundamental_value_figure,
)
from jepx_market_analytics.presentation.figure_fundamentals import build_fundamentals_figure
from jepx_market_analytics.presentation.figure_market import build_market_eda_figure
from jepx_market_analytics.presentation.figure_market_state import (
    build_interconnector_state_figure,
    build_price_sensitivity_figure,
)
from jepx_market_analytics.presentation.figure_overview import build_analysis_overview_figure
from jepx_market_analytics.presentation.figure_path_backtest import (
    build_path_risk_backtest_figure,
)
from jepx_market_analytics.presentation.figure_path_behavior import build_path_behavior_figure
from jepx_market_analytics.presentation.figure_path_risk import build_path_risk_figure
from jepx_market_analytics.presentation.figure_risk import build_risk_backtest_figure
from jepx_market_analytics.presentation.figure_rolling_forecast import (
    build_rolling_forecast_figure,
)
from jepx_market_analytics.presentation.figure_topology import build_topology_ablation_figure


def build_publication_figures(
    dashboard_result_path: Path,
    market_eda_path: Path,
    price_sensitivity_path: Path,
    area_comparison_path: Path,
    risk_backtest_path: Path,
    topology_path: Path,
    rolling_forecast_path: Path,
    fundamental_value_path: Path,
    path_risk_path: Path,
    output_dir: Path,
) -> tuple[Path, ...]:
    """Generate documentation SVGs from the workflow and pinned results in one batch."""
    return (
        build_analysis_overview_figure(output_dir / "analysis-overview-v1.svg"),
        build_market_eda_figure(
            dashboard_result_path,
            market_eda_path,
            output_dir / "market-eda-v1.svg",
        ),
        build_price_sensitivity_figure(
            price_sensitivity_path,
            output_dir / "price-sensitivity-v1.svg",
        ),
        build_interconnector_state_figure(
            dashboard_result_path,
            output_dir / "interconnector-market-state-v1.svg",
        ),
        build_area_comparison_figure(
            area_comparison_path,
            output_dir / "area-comparison-v1.svg",
        ),
        build_forecast_feature_figure(
            dashboard_result_path,
            output_dir / "forecast-feature-comparison-v1.svg",
        ),
        build_fundamentals_figure(
            dashboard_result_path,
            output_dir / "fundamentals-eda-v1.svg",
        ),
        build_risk_backtest_figure(
            risk_backtest_path,
            output_dir / "risk-backtest-v1.svg",
        ),
        build_topology_ablation_figure(
            topology_path,
            output_dir / "topology-ablation-v1.svg",
        ),
        build_rolling_forecast_figure(
            rolling_forecast_path,
            output_dir / "forecast-rolling-v1.svg",
        ),
        build_fundamental_value_figure(
            fundamental_value_path,
            output_dir / "fundamental-predictive-value-v1.svg",
        ),
        build_path_risk_figure(
            dashboard_result_path,
            output_dir / "path-risk-v2.svg",
        ),
        build_path_behavior_figure(
            path_risk_path,
            output_dir / "path-behavior-v2.svg",
        ),
        build_path_risk_backtest_figure(
            path_risk_path,
            output_dir / "path-risk-backtest-v2.svg",
        ),
    )
