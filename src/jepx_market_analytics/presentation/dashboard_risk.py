"""Combine market aggregates with pinned day-ahead curves corrected for dependence between slots."""

import hashlib
import json
from pathlib import Path

from jepx_market_analytics.presentation.models import DashboardResult

# Select published snapshots to avoid mixing old figure inputs with served results.
_PATH_RISK_V3_SHA256 = "aa21f4a9a1b425ce0a55ecab430a5d6c2a16dd98c61bf1d196dc3cc250906c64"


def apply_path_risk_v3(base: DashboardResult, path: Path) -> DashboardResult:
    """Validate inputs before aligning fixed and rolling evaluations to v3."""
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != _PATH_RISK_V3_SHA256:
        raise ValueError("Expected the published path-risk-v3 snapshot.")
    source = json.loads(raw)
    if (
        base.result_id != "dashboard-public-analysis-v2"
        or source["analysis_id"] != "path-risk-v3"
        or source["target_area"] != "tokyo"
        or source["calibration_period"]
        != [base.period.start.isoformat(), base.period.end.isoformat()]
    ):
        raise ValueError("Incompatible dashboard and path-risk snapshots.")

    methods = source["settings"]["methods"]
    backtest = source["rolling_backtest"]
    dashboard = base.model_dump(mode="json")
    dashboard["result_id"] = "dashboard-public-analysis-v3"
    dashboard["provenance"]["path_risk_result_sha256"] = digest
    dashboard["path_risk"] = {
        "calibration_start": source["calibration_period"][0],
        "calibration_end": source["calibration_period"][1],
        "reference_cost_yen": source["reference"]["cost_yen"],
        "change_scale": "additive_yen_per_kwh",
        "ewma_half_life_days": methods["ewma_half_life_days"],
        "ewma_initialization_days": methods["ewma_initialization_days"],
        "factor_count": methods["factor_count"],
        "estimates": source["estimates"],
        "evaluation_period": backtest["evaluation_period"],
        "simulations_per_origin": backtest["simulations_per_origin"],
        "rolling_backtest": [
            {
                "model": row["model"],
                "confidence_level": row["confidence_level"],
                "observations": row["observations"],
                "exceedances": row["exceedances"],
                "exceedance_rate": row["exceedance_rate"],
                "pointwise_interval_coverage_rate": row["mean_pointwise_interval_coverage_rate"],
                "mean_pointwise_crps_yen_per_kwh": row["mean_pointwise_crps_yen_per_kwh"],
                "mean_energy_score_yen_per_kwh": row["mean_energy_score_yen_per_kwh"],
                "kupiec_p_value": row["kupiec"]["p_value"],
                "conditional_coverage_p_value": row["christoffersen"][
                    "conditional_coverage_p_value"
                ],
            }
            for row in backtest["summaries"]
        ],
    }
    # Keep slot risk and market structure notes consistent with the original aggregates.
    other_notes = [
        note
        for note in base.limitations
        if not note.startswith("翌日48コマを日次状態として表す公開済みv2")
    ]
    if len(other_notes) != len(base.limitations) - 1:
        raise ValueError("Expected one path-risk-v2 limitation.")
    dashboard["limitations"] = other_notes + [
        "翌日価格曲線のv3は、日次OUでコマ間の変動の相関を反映し、同じ368日を再評価した。"
        "将来の予測精度は未検証であり、全期間の検定で棄却されなかった方式にも季節別の偏りがある。"
    ]
    return DashboardResult.model_validate(dashboard)
