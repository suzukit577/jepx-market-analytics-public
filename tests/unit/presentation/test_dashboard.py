"""Validate public dashboard inputs and generated files."""

import csv
import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from jepx_market_analytics.presentation.analysis_models import ForecastMetric
from jepx_market_analytics.presentation.area_models import (
    AreaComparisonResult,
    AreaForecastMetric,
)
from jepx_market_analytics.presentation.builder import build_dashboard
from jepx_market_analytics.presentation.eligibility import load_eligibility
from jepx_market_analytics.presentation.models import DashboardResult
from jepx_market_analytics.presentation.rolling_forecast_models import RollingModelSummary

ROOT = Path(__file__).resolve().parents[3]
RESULT = ROOT / "docs" / "results" / "dashboard-public-analysis-v2.json"
ELIGIBILITY = ROOT / "docs" / "sources" / "data-sources.md"
STATE = ROOT / "docs" / "results" / "interconnector-market-state-v1.json"
BOUNDARIES = ROOT / "docs" / "results" / "interconnector-boundary-summary-v1.csv"
MAPPING = ROOT / "configs" / "interconnector-boundaries.toml"
BACKTEST = ROOT / "docs" / "results" / "risk-backtest-v1.json"
BACKTEST_CONFIG = ROOT / "configs" / "risk-backtest.toml"
FORECAST = ROOT / "docs" / "results" / "price-forecast-fundamentals-v1.json"
FUNDAMENTALS = ROOT / "docs" / "results" / "fundamentals-eda-v1.json"
PATH_RISK = ROOT / "docs" / "results" / "path-risk-v2.json"
ROLLING_FORECAST = ROOT / "docs" / "results" / "price-forecast-rolling-v1.json"
ROLLING_FORECAST_CONFIG = ROOT / "configs" / "forecast-rolling.toml"
AREA_COMPARISON = ROOT / "docs" / "results" / "area-comparison-v1.json"
FUNDAMENTAL_VALUE = ROOT / "docs" / "results" / "fundamental-predictive-value-v1.json"
AREA_CONFIG = ROOT / "configs" / "area-comparison.toml"
FORECAST_CONFIG = ROOT / "configs" / "forecast.toml"


@pytest.mark.parametrize("model_name", ["catboost", "gru", "tcn", "transformer"])
def test_presentation_contract_rejects_retired_forecast_models(model_name: str) -> None:
    """Prevent removed candidate models from reappearing on the dashboard."""
    common = {
        "model_name": model_name,
        "mae_yen_per_kwh": 1.0,
        "rmse_yen_per_kwh": 1.0,
        "spike_mae_yen_per_kwh": 1.0,
        "mean_pinball_loss": 1.0,
        "central_interval_coverage": 0.8,
        "fit_seconds": 1.0,
    }
    with pytest.raises(ValidationError):
        ForecastMetric.model_validate(
            {
                **common,
                "uses_topology": False,
                "central_interval_mean_width_yen_per_kwh": 1.0,
                "quantile_crossing_rate": 0.0,
            }
        )
    with pytest.raises(ValidationError):
        AreaForecastMetric.model_validate({"area": "tokyo", **common})
    with pytest.raises(ValidationError):
        RollingModelSummary.model_validate(
            {
                "model_name": model_name,
                "origin_count": 4,
                "mean_mae_yen_per_kwh": 1.0,
                "standard_deviation_mae_yen_per_kwh": 0.1,
                "minimum_mae_yen_per_kwh": 0.9,
                "maximum_mae_yen_per_kwh": 1.1,
                "mean_rank": 1.0,
                "minimum_rank": 1,
                "maximum_rank": 1,
                "best_origin_count": 4,
            }
        )


def test_dashboard_result_satisfies_public_contract() -> None:
    result = DashboardResult.model_validate_json(RESULT.read_text(encoding="utf-8"))

    assert result.providers == ("JEPX", "OCCTO", "JMA", "MOF-e-Stat")
    assert result.market.intervals == 61_536
    assert len(result.market.areas) == 9
    assert len(result.risk.estimates) == 6
    assert len(result.interconnector.boundaries) == 13
    assert result.interconnector.congestion_classified_rows == 255_436
    assert result.interconnector.capacity_unavailable_rows == 7_148
    assert result.interconnector.capacity_unavailable_and_price_separated_rows == 3_861
    assert len(result.backtest.methods) == 10
    assert len(result.forecast.metrics) == 11
    assert {row.model_name for row in result.forecast.metrics} >= {
        "ridge",
        "lightgbm",
        "mlp",
    }
    assert len(result.fundamentals.correlations) == 28
    assert len(result.path_risk.estimates) == 10
    assert len(result.path_risk.rolling_backtest) == 10
    assert len(result.rolling_forecast.model_stability) == 6
    assert len(result.rolling_forecast.paired_loss_comparisons) == 5
    assert result.rolling_forecast.evaluation_days == 360
    assert result.backtest.window.estimation_window_days == 365
    assert result.forecast.training_start.isoformat() == "2024-05-01"
    assert result.forecast.validation_end.isoformat() == "2025-09-30"
    historical_99 = next(
        row
        for row in result.backtest.methods
        if row.method == "historical" and row.confidence_level == 0.99
    )
    filtered_95 = next(
        row
        for row in result.backtest.methods
        if row.method == "ewma_filtered_historical" and row.confidence_level == 0.95
    )
    filtered_99 = next(
        row
        for row in result.backtest.methods
        if row.method == "ewma_filtered_historical" and row.confidence_level == 0.99
    )
    assert historical_99.exceedance_episode_count == 224
    assert historical_99.max_exceedance_episode_length_intervals == 20
    assert historical_99.multi_interval_exceedance_share == 0.8546762589928057
    assert filtered_95.kupiec.exceedances == 2_248
    assert filtered_95.kupiec.p_value == 0.2794695371849839
    assert filtered_99.kupiec.exceedances == 524
    assert filtered_99.christoffersen.exceedance_to_exceedance == 355


def test_eligibility_table_is_read_from_canonical_document() -> None:
    rows = load_eligibility(ELIGIBILITY)

    assert len(rows) == 22
    assert any(
        row["dataset"] == "OCCTO需給見通し・広域予備率" and row["decision"] == "採用"
        for row in rows
    )
    assert any(row["dataset"] == "気象庁府県天気予報" and row["decision"] == "採用" for row in rows)
    assert {row["decision"] for row in rows} == {
        "採用",
        "条件付き",
        "保留",
        "個別審査",
        "対象外",
    }


def test_dashboard_uses_v3_for_estimates_and_daily_backtests(tmp_path: Path) -> None:
    raw = RESULT.with_name("path-risk-v3.json").read_bytes()
    source = json.loads(raw)
    output = build_dashboard(RESULT, ELIGIBILITY, tmp_path / "site", AREA_COMPARISON)
    html = (output / "index.html").read_text(encoding="utf-8")
    data, _ = json.JSONDecoder().raw_decode(html.split("window.__DASHBOARD_DATA__ = ", 1)[1])
    assert data["provenance"]["path_risk_result_sha256"] == hashlib.sha256(raw).hexdigest()
    assert "公開済みv2" not in "".join(data["limitations"])
    risk = data["path_risk"]
    assert risk["estimates"] == source["estimates"]
    backtest = source["rolling_backtest"]
    assert (
        risk["evaluation_period"] == backtest["evaluation_period"] == ["2025-10-01", "2026-10-03"]
    )
    assert risk["simulations_per_origin"] == backtest["simulations_per_origin"] == 2000
    assert len(risk["rolling_backtest"]) == 10
    for row, original in zip(risk["rolling_backtest"], backtest["summaries"], strict=True):
        assert row["observations"] == original["observations"] == 368
        assert (
            row["pointwise_interval_coverage_rate"]
            == original["mean_pointwise_interval_coverage_rate"]
        )
        assert row["kupiec_p_value"] == original["kupiec"]["p_value"]
        assert (
            row["conditional_coverage_p_value"]
            == original["christoffersen"]["conditional_coverage_p_value"]
        )
        for field in (
            "model",
            "confidence_level",
            "exceedances",
            "exceedance_rate",
            "mean_pointwise_crps_yen_per_kwh",
            "mean_energy_score_yen_per_kwh",
        ):
            assert row[field] == original[field]
        if row["model"] == "daily_ou":
            assert row["exceedances"] == {0.95: 74, 0.99: 30}[row["confidence_level"]]


def test_incorrect_path_risk_snapshot_preserves_existing_site(tmp_path: Path) -> None:
    output = build_dashboard(RESULT, ELIGIBILITY, tmp_path / "site", AREA_COMPARISON)
    previous = (output / "index.html").read_bytes()
    copied = tmp_path / RESULT.name
    copied.write_bytes(RESULT.read_bytes())
    copied.with_name("path-risk-v3.json").write_bytes(PATH_RISK.read_bytes())
    with pytest.raises(ValueError, match="path-risk-v3"):
        build_dashboard(copied, ELIGIBILITY, output, AREA_COMPARISON)
    assert (output / "index.html").read_bytes() == previous


def test_dashboard_build_is_self_contained_and_public_safe(tmp_path: Path) -> None:
    output = build_dashboard(RESULT, ELIGIBILITY, tmp_path / "site", AREA_COMPARISON)

    assert {path.name for path in output.iterdir()} == {
        ".jepx-market-dashboard",
        "index.html",
        "styles.css",
        "finding-rules.js",
        "language.js",
        "app.js",
        "area-comparison.js",
        "plotly.min.js",
    }
    html = (output / "index.html").read_text(encoding="utf-8")
    styles = (output / "styles.css").read_text(encoding="utf-8")
    app_js = (output / "app.js").read_text(encoding="utf-8")
    area_js = (output / "area-comparison.js").read_text(encoding="utf-8")
    plotly_js = output / "plotly.min.js"
    assert "__DASHBOARD_PAYLOAD__" not in html
    assert '"result_id":"dashboard-public-analysis-v3"' in html
    assert 'id="daily-risk-rows"' in html
    assert 'aria-labelledby="daily-risk" tabindex="0"' in html
    assert "no trading or hedging advice" in html
    assert '"analysis_id":"area-comparison-v1"' in html
    assert '"analysis_id":"fundamental-predictive-value-v1"' in html
    assert "/Users/" not in html
    assert "tepco.co.jp" not in html
    assert "jepx.jp/electricpower" not in html
    assert "https://cdn.plot.ly" not in html
    assert html.index('src="plotly.min.js"') < html.index('src="app.js"')
    assert html.index('src="finding-rules.js"') < html.index('src="app.js"')
    assert '<html lang="en">' in html
    assert 'id="language-switch" lang="ja"' in html
    assert html.index('src="language.js"') < html.index('src="app.js"')
    language = (output / "language.js").read_text(encoding="utf-8")
    assert "日本の前日市場の電力価格とリスク" in language
    assert "Share of exceedances in runs of two or more intervals" in html
    assert "全超過コマのうち2コマ以上連続したものの割合" in language
    assert "Historical study of public market data" in html
    assert "PUBLIC MARKET DATA" not in html
    assert "Monthly averages of half-hour prices" in html
    assert "Daily MAE averages absolute errors across 48 intervals" in html
    assert "Lₜ = 1,000 × (Tokyo priceₜ − Tokyo priceₜ₋₄₈)" in html
    assert "p-values assume independent trials and serve as references only" in html
    assert "Do not use them to accept or reject a model" in html
    for statement_id in (
        "market-statement",
        "structure-statement",
        "area-statement",
        "forecast-statement",
        "rolling-forecast-statement",
        "risk-finding",
        "backtest-finding",
        "path-risk-finding",
        "fundamentals-finding",
    ):
        assert f'id="{statement_id}"' in html
    for label in ("Market", "Forecasts", "Risk", "Other analyses", "Data sources"):
        assert f">{label}</a>" in html
    ordered_sections = (
        "market",
        "structure",
        "regional",
        "forecast",
        "risk",
        "fundamentals",
        "data",
    )
    positions = [html.index(f'id="{section_id}"') for section_id in ordered_sections]
    assert positions == sorted(positions)
    for chart_id, caption_id in (
        ("monthly-chart", "monthly-chart-caption"),
        ("area-bars", "area-bars-caption"),
        ("area-comparison-chart", "area-comparison-caption"),
        ("risk-bars", "risk-bars-caption"),
        ("fundamental-value-chart", "fundamental-value-caption"),
    ):
        assert f'id="{caption_id}"' in html
        assert f'id="{chart_id}"' in html
        assert f'aria-describedby="{caption_id}"' in html
    assert 'data-level="0.99" type="button" aria-pressed="true"' in html
    assert 'item.setAttribute("aria-pressed", String(selected))' in app_js
    assert 'displayModeBar: "hover"' in app_js
    assert "showSendToCloud: false" in app_js
    assert '"sendDataToCloud"' in app_js
    assert 'yaxis: plotAxis("JPY/kWh")' in app_js
    monthly_chart_source = app_js.split("function renderMonthlyChart", 1)[1].split(
        "function renderAreas", 1
    )[0]
    assert 'rangemode: "tozero"' not in monthly_chart_source
    assert "gridwidth: plotLineWidths.grid" in app_js
    assert "width: plotLineWidths.data" in app_js
    assert "<strong>${value}</strong>" not in app_js
    assert 'class="summary-value"' in app_js
    assert "All comparisons support improvement" not in app_js
    assert "were overly conservative" not in app_js
    assert "these p-values cannot settle model selection" in app_js
    for implication in (
        "The system price alone misses this regional variation",
        "More complex models and extra public data did not consistently improve",
        "It cannot rank the fitted models against each other",
        "included cross-interval correlations",
        "None of the five methods should be treated as calibrated",
        "Correlation alone establishes neither causality nor next-day predictive value",
    ):
        assert implication in app_js
    assert "No method won nationwide" in area_js
    assert "--paper: #fff" in styles
    assert "font-weight: 400" in styles
    assert 'font-family: "Hiragino Sans"' in styles
    assert "Hiragino Kaku Gothic ProN" in app_js
    assert "Noto Sans CJK JP" in app_js
    assert app_js.count("plotly.react") == 4
    assert area_js.count("plotly.react") == 1
    assert 'type: "heatmap"' in area_js
    assert 'type: "heatmap"' in app_js
    assert "zmid: 0" in area_js
    assert "+ lower / − higher" in area_js
    assert "plotColors.divergingLow" in area_js
    assert "Lagged + derived" in app_js
    assert "supported an improvement" in app_js
    assert "Permission is hereby granted, free of charge" in html
    assert plotly_js.stat().st_size > 1_000_000


def test_dashboard_refuses_to_replace_unowned_directory(tmp_path: Path) -> None:
    """Protect an unrelated existing directory mistakenly chosen for dashboard output."""
    output = tmp_path / "documents"
    output.mkdir()
    protected = output / "report.md"
    protected.write_text("keep\n", encoding="utf-8")

    with pytest.raises(ValueError, match="not owned"):
        build_dashboard(RESULT, ELIGIBILITY, output, AREA_COMPARISON)

    assert protected.read_text(encoding="utf-8") == "keep\n"


def test_dashboard_interconnector_values_match_fixed_results() -> None:
    """Match display boundaries and input hashes to pinned results."""
    result = DashboardResult.model_validate_json(RESULT.read_text(encoding="utf-8"))
    provenance = result.provenance
    assert (
        provenance.interconnector_market_state_summary_sha256
        == hashlib.sha256(STATE.read_bytes()).hexdigest()
    )
    assert (
        provenance.interconnector_boundary_summary_sha256
        == hashlib.sha256(BOUNDARIES.read_bytes()).hexdigest()
    )
    assert (
        provenance.interconnector_mapping_config_sha256
        == hashlib.sha256(MAPPING.read_bytes()).hexdigest()
    )

    assert (
        provenance.risk_backtest_result_sha256 == hashlib.sha256(BACKTEST.read_bytes()).hexdigest()
    )
    assert (
        provenance.risk_backtest_config_sha256
        == hashlib.sha256(BACKTEST_CONFIG.read_bytes()).hexdigest()
    )
    assert provenance.forecast_result_sha256 == hashlib.sha256(FORECAST.read_bytes()).hexdigest()
    assert (
        provenance.fundamentals_result_sha256
        == hashlib.sha256(FUNDAMENTALS.read_bytes()).hexdigest()
    )
    assert provenance.path_risk_result_sha256 == hashlib.sha256(PATH_RISK.read_bytes()).hexdigest()
    assert (
        provenance.rolling_forecast_result_sha256
        == hashlib.sha256(ROLLING_FORECAST.read_bytes()).hexdigest()
    )
    assert (
        provenance.rolling_forecast_config_sha256
        == hashlib.sha256(ROLLING_FORECAST_CONFIG.read_bytes()).hexdigest()
    )

    with BOUNDARIES.open(encoding="utf-8", newline="") as source:
        rows = {row["interconnector_code"]: row for row in csv.DictReader(source)}
    for point in result.interconnector.boundaries:
        row = rows[point.interconnector_code]
        assert point.congestion_rate == float(row["congestion_rate"])
        assert point.congestion_classified_rows == int(row["congestion_classified_rows"])
        assert point.capacity_unavailable_rows == int(row["capacity_unavailable_rows"])
        assert point.price_separation_rate == float(row["price_separation_rate"])
        assert point.mean_planned_utilization == float(row["mean_planned_utilization"])


def test_area_comparison_result_covers_nine_areas_and_pinned_configs() -> None:
    """Match the national comparison to required combinations and reference settings."""
    result = AreaComparisonResult.model_validate_json(AREA_COMPARISON.read_text(encoding="utf-8"))

    assert len(result.descriptions) == 9
    assert len(result.forecast_metrics) == 54
    assert len(result.risk_metrics) == 90
    assert result.provenance.config_sha256 == hashlib.sha256(AREA_CONFIG.read_bytes()).hexdigest()
    assert (
        result.provenance.forecast_config_sha256
        == hashlib.sha256(FORECAST_CONFIG.read_bytes()).hexdigest()
    )
    assert (
        result.provenance.risk_backtest_config_sha256
        == hashlib.sha256(BACKTEST_CONFIG.read_bytes()).hexdigest()
    )


def test_cost_comparison_matches_archived_study(tmp_path: Path) -> None:
    """Compare price and purchase costs on shared dates against saved aggregates."""
    methods = json.loads(RESULT.with_name("forecast-risk-v1.json").read_text())["methods"]
    site = build_dashboard(RESULT, ELIGIBILITY, tmp_path / "site", AREA_COMPARISON)
    html = (site / "index.html").read_text()
    assert 'href="#forecast-cost"' in html
    for key, label in (("previous_day", "Previous day"), ("ridge", "Ridge")):
        row = methods[key]
        expected = (
            f'<th scope="row">{label}</th><td>{row["mae"]:.3f}</td>'
            f"<td>{row['pinball95_yen']:,.0f}</td>"
            f"<td>{row['exceedances95']} / {row['days']}</td>"
        )
        assert expected in html
