"""Define the unaggregated daily curve input for the market EDA figure."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.presentation.models import StrictModel


class ObservedDayPricePoint(StrictModel):
    """Pair target area and system prices for one half-hour."""

    delivery_date: date
    slot: int = Field(ge=1, le=48)
    target_price_yen_per_kwh: float = Field(ge=0)
    system_price_yen_per_kwh: float = Field(ge=0)


class ObservedDayPriceSeries(StrictModel):
    """Keep all 48 observed slots on the cutoff date."""

    selection_rule: Literal["analysis_period_last_complete_day"]
    rows: tuple[ObservedDayPricePoint, ...]

    @model_validator(mode="after")
    def validate_complete_day(self) -> Self:
        """Require slots 1 through 48 once each in order for one delivery day."""
        if len(self.rows) != 48 or [row.slot for row in self.rows] != list(range(1, 49)):
            raise ValueError("Observed-day series must contain ordered slots 1 through 48.")
        if len({row.delivery_date for row in self.rows}) != 1:
            raise ValueError("Observed-day series must contain one delivery date.")
        return self


class MarketEdaObservedResult(StrictModel):
    """Extract only the daily curve and provenance needed for the public figure."""

    analysis_id: Literal["market-eda-v1"]
    database_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    target_area: str
    delivery_period: tuple[date, date]
    observed_day_price: ObservedDayPriceSeries


def load_market_eda_observed_result(path: Path) -> MarketEdaObservedResult:
    """Project required market EDA JSON fields into strictly typed records."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Market EDA result must be a JSON object.")
    required = (
        "analysis_id",
        "database_fingerprint",
        "target_area",
        "delivery_period",
        "observed_day_price",
    )
    return MarketEdaObservedResult.model_validate({key: payload[key] for key in required})
