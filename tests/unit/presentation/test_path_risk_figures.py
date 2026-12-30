"""Check figure conventions specific to day-ahead price curve scenarios."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from jepx_market_analytics.presentation.figure_path_backtest import (
    build_path_risk_backtest_figure,
)
from jepx_market_analytics.presentation.figure_path_behavior import (
    build_path_behavior_figure,
)
from jepx_market_analytics.presentation.figure_path_risk import build_path_risk_figure
from jepx_market_analytics.presentation.path_risk_models import PathRiskFigureResult

ROOT = Path(__file__).resolve().parents[3]
PATH_RISK = ROOT / "docs" / "results" / "path-risk-v2.json"
DASHBOARD = ROOT / "docs" / "results" / "dashboard-public-analysis-v2.json"


def _path_result_with_behavior(tmp_path: Path) -> Path:
    """Copy pinned results to a temporary file for mutation tests."""
    payload = json.loads(PATH_RISK.read_text(encoding="utf-8"))
    result_path = tmp_path / "path-risk-with-behavior.json"
    result_path.write_text(json.dumps(payload), encoding="utf-8")
    return result_path


def test_path_behavior_figure_has_common_scale_and_pointwise_band_note(tmp_path: Path) -> None:
    """Require a shared log scale and a pointwise coverage note for all five methods."""
    output_path = tmp_path / "path-behavior.svg"

    build_path_behavior_figure(_path_result_with_behavior(tmp_path), output_path)

    svg = output_path.read_text(encoding="utf-8")
    assert 'role="img"' in svg
    assert all(value in svg for value in ("(a)", "(b)", "(c)", "(d)", "(e)"))
    assert all(
        value in svg
        for value in (
            "乗法日次再標本化",
            "加法日次再標本化",
            "EWMAフィルタ付き再標本化",
            "因子正規",
            "コマ別日次OU",
        )
    )
    assert all(
        value in svg
        for value in (
            "固定抽出500曲線",
            "点別5–95%分位帯",
            "点別25–75%分位帯",
            "共通初期価格",
        )
    )
    assert all(value in svg for value in ("対数軸", "同時予測区間ではない", "等間隔抽出"))
    assert "<image" in svg
    assert output_path.stat().st_size < 1_000_000


def test_path_behavior_contract_rejects_non_fixed_sample_indices(tmp_path: Path) -> None:
    """Reject sample indices that could have been selected after inspecting prices."""
    result_path = _path_result_with_behavior(tmp_path)
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    payload["path_behavior"]["sample_selection"]["path_indices"][1] += 1

    with pytest.raises(ValidationError, match="fixed equally spaced rule"):
        PathRiskFigureResult.model_validate(payload)


def test_path_risk_figure_uses_common_axis_dumbbells(tmp_path: Path) -> None:
    """Plot VaR and expected shortfall as endpoints on the same monetary axis."""
    output_path = tmp_path / "path-risk.svg"

    build_path_risk_figure(DASHBOARD, output_path)

    svg = output_path.read_text(encoding="utf-8")
    assert 'role="img"' in svg
    assert "翌日価格曲線シナリオのVaRとExpected Shortfall" in svg
    assert all(
        value in svg for value in ("(a) 95%水準", "(b) 99%水準", "VaR", "Expected Shortfall")
    )
    assert "同じ購入条件でも" not in svg


def test_path_backtest_figure_centers_observed_minus_nominal_rate(tmp_path: Path) -> None:
    """Center deviations from nominal exceedance and coverage rates on zero."""
    output_path = tmp_path / "path-backtest.svg"

    build_path_risk_backtest_figure(_path_result_with_behavior(tmp_path), output_path)

    svg = output_path.read_text(encoding="utf-8")
    assert 'role="img"' in svg
    assert "翌日価格曲線シナリオの観測率 − 名目率" in svg
    assert all(value in svg for value in ("(a) 累積損失VaRの超過率", "(b) 点別価格区間の被覆率"))
    assert all(value in svg for value in ("観測率 − 名目率", "pp", "負は名目率未満"))
    assert "名目水準を上回る" not in svg
