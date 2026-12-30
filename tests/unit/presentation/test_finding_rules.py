"""Verify that dashboard conclusions respond to results."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import cast

import pytest

pytestmark = pytest.mark.skipif(
    shutil.which("node") is None,
    reason="Node.js is required to execute the dashboard finding rules.",
)

ROOT = Path(__file__).resolve().parents[3]
RULES = ROOT / "src/jepx_market_analytics/presentation/templates/finding-rules.js"


def _evaluate(expression: str) -> dict[str, object]:
    """Run a pure decision function in Node.js and return JSON."""
    script = """
        const rules = require(process.argv[1]);
        const result = __EXPRESSION__;
        process.stdout.write(JSON.stringify(result));
    """.replace("__EXPRESSION__", expression)
    completed = subprocess.run(  # nosec B603 -- Run only fixed Node.js and repository tests. # noqa: S603
        ["node", "-e", script, str(RULES)],
        check=True,
        capture_output=True,
        text=True,
    )
    return cast(dict[str, object], json.loads(completed.stdout))


def test_path_risk_direction_changes_with_observed_rates() -> None:
    """Reverse the wide or narrow classification across the nominal exceedance rate."""
    broad = _evaluate(
        "rules.classifyPathRisk([{confidence_level:0.95,exceedance_rate:0.01,"
        "kupiec_p_value:0.001}], 0.95)"
    )
    narrow = _evaluate(
        "rules.classifyPathRisk([{confidence_level:0.95,exceedance_rate:0.10,"
        "kupiec_p_value:0.001}], 0.95)"
    )

    assert broad == {
        "direction": "broad",
        "nominalRate": 0.05,
        "allKupiecRejected": True,
        "maximumRate": 0.01,
    }
    assert narrow["direction"] == "narrow"


def test_rolling_winner_requires_one_model_to_win_every_origin() -> None:
    """Return no unique winner when different methods win at different origins."""
    split = _evaluate(
        "rules.classifyRollingForecast(["
        "{model_name:'ridge',best_origin_count:2,origin_count:4},"
        "{model_name:'mlp',best_origin_count:2,origin_count:4}],"
        "[{candidate_model:'ridge',confidence_upper:-0.1}])"
    )
    unique = _evaluate(
        "rules.classifyRollingForecast(["
        "{model_name:'ridge',best_origin_count:4,origin_count:4}],"
        "[{candidate_model:'ridge',confidence_upper:-0.1}])"
    )

    assert split["uniqueBestModel"] is None
    assert unique["uniqueBestModel"] == "ridge"


def test_backtest_selects_method_closest_to_nominal_rate() -> None:
    """Select the method closest to the nominal exceedance rate from the inputs."""
    result = _evaluate(
        "rules.classifyBacktest(["
        "{method:'historical',confidence_level:0.99,kupiec:{observed_rate:0.03,p_value:0.01},"
        "christoffersen:{independence_p_value:0.01}},"
        "{method:'ewma_filtered_historical',confidence_level:0.99,"
        "kupiec:{observed_rate:0.011,p_value:0.20},"
        "christoffersen:{independence_p_value:0.01}}],0.99)"
    )

    assert result["closestMethod"] == "ewma_filtered_historical"
    assert result["allFrequencyRejected"] is False
