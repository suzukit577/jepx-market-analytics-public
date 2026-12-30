"""Check pinned publication figures and input contracts."""

from pathlib import Path
from unittest.mock import patch

from jepx_market_analytics.presentation.figures import build_publication_figures

ROOT = Path(__file__).resolve().parents[3]
AREA_COMPARISON = ROOT / "docs" / "results" / "area-comparison-v1.json"
RISK_BACKTEST = ROOT / "docs" / "results" / "risk-backtest-v1.json"
TOPOLOGY = ROOT / "docs" / "results" / "market-topology-v1.json"
ROLLING_FORECAST = ROOT / "docs" / "results" / "price-forecast-rolling-v1.json"
PATH_RISK = ROOT / "docs" / "results" / "path-risk-v2.json"
FUNDAMENTAL_VALUE = ROOT / "docs" / "results" / "fundamental-predictive-value-v1.json"
DASHBOARD = ROOT / "docs" / "results" / "dashboard-public-analysis-v2.json"
MARKET_EDA = ROOT / "docs" / "results" / "market-eda-v1.json"
PRICE_SENSITIVITY = ROOT / "docs" / "results" / "price-sensitivity-v1.json"


def test_publication_figures_are_generated_from_fixed_results(tmp_path: Path) -> None:
    """Generate 14 self-contained SVGs from pinned results."""
    # Avoid ImageMath binary operations associated with CVE-2026-137940 in published figures.
    with patch("PIL._imagingmath.binop", side_effect=AssertionError) as binary:
        outputs = build_publication_figures(
            DASHBOARD,
            MARKET_EDA,
            PRICE_SENSITIVITY,
            AREA_COMPARISON,
            RISK_BACKTEST,
            TOPOLOGY,
            ROLLING_FORECAST,
            FUNDAMENTAL_VALUE,
            PATH_RISK,
            tmp_path,
        )
        binary.assert_not_called()

    assert {path.name for path in outputs} == {
        "analysis-overview-v1.svg",
        "area-comparison-v1.svg",
        "forecast-feature-comparison-v1.svg",
        "forecast-rolling-v1.svg",
        "fundamentals-eda-v1.svg",
        "fundamental-predictive-value-v1.svg",
        "interconnector-market-state-v1.svg",
        "market-eda-v1.svg",
        "path-behavior-v2.svg",
        "path-risk-v2.svg",
        "path-risk-backtest-v2.svg",
        "price-sensitivity-v1.svg",
        "risk-backtest-v1.svg",
        "topology-ablation-v1.svg",
    }
    svgs = {path.name: path.read_text(encoding="utf-8") for path in outputs}
    assert all("/Users/" not in svg for svg in svgs.values())
    assert all("<script" not in svg for svg in svgs.values())

    overview_svg = svgs["analysis-overview-v1.svg"]
    assert all(name in overview_svg for name in ("公開元データ", "Silver・Gold", "リスク計測"))

    market_svg = svgs["market-eda-v1.svg"]
    assert all(
        value in market_svg
        for value in (
            "2026-10-03",
            "30分値（集約なし）",
            "東京エリア価格",
            "システムプライス",
        )
    )
    assert "30分値から算出した月平均" in market_svg

    area_svg = svgs["area-comparison-v1.svg"]
    assert all(name in area_svg for name in ("北海道", "東京", "九州"))
    assert all(
        model in area_svg
        for model in ("前週同コマ", "曜日・コマ中央値", "Ridge", "LightGBM", "全結合NN")
    )
    assert "正は誤差減少、負は誤差増加" in area_svg
    assert all(value in area_svg for value in ("+16.0%", "-71.5%", "+8.3%"))
    assert "最良モデル" not in area_svg

    risk_svg = svgs["risk-backtest-v1.svg"]
    assert all(
        name in risk_svg for name in ("ヒストリカル", "EWMAフィルタード", "正規モンテカルロ")
    )
    assert "期待超過率" in risk_svg
    assert all(value in risk_svg for value in ("5.11%", "1.19%", "3.26%"))

    topology_svg = svgs["topology-ablation-v1.svg"]
    assert all(
        metric in topology_svg for metric in ("翌日最大価格回帰", "翌日スパイク分類", "Brier損失差")
    )
    assert "PH特徴追加による対標本損失差" in topology_svg
    assert all(value in topology_svg for value in ("+0.306", "+0.0358", "正は損失増加"))

    sensitivity_svg = svgs["price-sensitivity-v1.svg"]
    assert all(value in sensitivity_svg for value in ("500 MW", "1,000 MW", "5,000 MW"))
    assert all(value in sensitivity_svg for value in ("-2.93", "+2.54", "3.96%"))

    interconnector_svg = svgs["interconnector-market-state-v1.svg"]
    assert all(value in interconnector_svg for value in ("68.5%", "6.0%", "3.39", "0.17"))
    # Check both meaningful title components separately because narrow panels wrap.
    assert all(value in interconnector_svg for value in ("1,000", "MW価格応答"))

    fundamentals_svg = svgs["fundamentals-eda-v1.svg"]
    assert all(value in fundamentals_svg for value in ("需要", "原子力公表発電量", "原油輸入単価"))
    assert all(value in fundamentals_svg for value in ("916日", "29か月", "0.81"))

    forecast_svg = svgs["forecast-feature-comparison-v1.svg"]
    assert all(value in forecast_svg for value in ("Ridge", "LightGBM", "全結合NN"))
    assert all(
        value in forecast_svg for value in ("市場履歴のみ", "+ ファンダメンタルズ", "前日同コマ")
    )
    assert "共通軸" in forecast_svg
    assert all(panel in forecast_svg for panel in ("線形・勾配ブースティング", "全結合NN"))
    assert all(value in forecast_svg for value in ("+1.8%", "+11.0%", "+16.9%"))

    fundamental_value_svg = svgs["fundamental-predictive-value-v1.svg"]
    assert all(
        value in fundamental_value_svg
        for value in ("前週実績proxy", "全遅行実績＋派生", "同日実績（非運用）")
    )
    assert all(value in fundamental_value_svg for value in ("Ridge", "LightGBM", "全結合NN"))
    assert all(value in fundamental_value_svg for value in ("悪化を支持", "区別できず"))

    path_risk_svg = svgs["path-risk-v2.svg"]
    assert all(
        value in path_risk_svg
        for value in ("乗法再標本化", "加法再標本化", "EWMA再標本化", "因子正規", "日次OU")
    )

    path_behavior_svg = svgs["path-behavior-v2.svg"]
    assert all(
        value in path_behavior_svg
        for value in (
            "乗法日次再標本化",
            "加法日次再標本化",
            "EWMAフィルタ付き再標本化",
            "因子正規",
            "コマ別日次OU",
        )
    )
    assert all(value in path_behavior_svg for value in ("5–95%", "25–75%", "中央値"))
    assert all(value in path_behavior_svg for value in ("(a)", "(b)", "(c)", "(d)", "(e)"))
    assert "同時予測区間ではない" in path_behavior_svg

    rolling_svg = svgs["forecast-rolling-v1.svg"]
    assert all(value in rolling_svg for value in ("Ridge", "LightGBM", "全結合NN", "前日同コマ"))
    assert all(value in rolling_svg for value in ("MAE差", "95%区間"))

    path_backtest_svg = svgs["path-risk-backtest-v2.svg"]
    assert all(
        value in path_backtest_svg
        for value in ("乗法再標本化", "加法再標本化", "EWMA再標本化", "因子正規", "日次OU")
    )
    assert all(
        value in path_backtest_svg for value in ("VaRの超過率", "区間の被覆率", "観測率 − 名目率")
    )
