"""市場EDAの30分実観測を図へ渡す契約を検査する"""

from datetime import date

import pytest
from pydantic import ValidationError

from jepx_market_analytics.presentation.market_eda_models import ObservedDayPriceSeries


def _rows(count: int = 48) -> list[dict[str, object]]:
    """契約検査用の連続した30分コマを作る"""
    return [
        {
            "delivery_date": date(2026, 10, 3),
            "slot": slot,
            "target_price_yen_per_kwh": float(slot),
            "system_price_yen_per_kwh": float(slot) + 0.5,
        }
        for slot in range(1, count + 1)
    ]


def test_observed_day_series_requires_ordered_48_slots() -> None:
    """欠落や並べ替えを行った系列を実観測の1日曲線として受け入れない"""
    with pytest.raises(ValidationError, match="ordered slots 1 through 48"):
        ObservedDayPriceSeries.model_validate(
            {
                "selection_rule": "analysis_period_last_complete_day",
                "rows": _rows(47),
            }
        )


def test_observed_day_series_accepts_one_complete_day() -> None:
    """同じ受渡日の48コマだけで構成された系列を受け入れる"""
    result = ObservedDayPriceSeries.model_validate(
        {
            "selection_rule": "analysis_period_last_complete_day",
            "rows": _rows(),
        }
    )

    assert result.rows[0].slot == 1
    assert result.rows[-1].slot == 48
