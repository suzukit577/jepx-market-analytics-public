"""Check half-hour observation inputs for the market EDA figure."""

from datetime import date

import pytest
from pydantic import ValidationError

from jepx_market_analytics.presentation.market_eda_models import ObservedDayPriceSeries


def _rows(count: int = 48) -> list[dict[str, object]]:
    """Generate consecutive half-hour slots for validation."""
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
    """Reject incomplete or reordered daily observation curves."""
    with pytest.raises(ValidationError, match="ordered slots 1 through 48"):
        ObservedDayPriceSeries.model_validate(
            {
                "selection_rule": "analysis_period_last_complete_day",
                "rows": _rows(47),
            }
        )


def test_observed_day_series_accepts_one_complete_day() -> None:
    """Accept a series of exactly 48 slots for one delivery day."""
    result = ObservedDayPriceSeries.model_validate(
        {
            "selection_rule": "analysis_period_last_complete_day",
            "rows": _rows(),
        }
    )

    assert result.rows[0].slot == 1
    assert result.rows[-1].slot == 48
