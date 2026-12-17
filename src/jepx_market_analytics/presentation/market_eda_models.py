"""市場EDA図へ渡す集約前1日曲線の入力契約を定義する"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.presentation.models import StrictModel


class ObservedDayPricePoint(StrictModel):
    """1つの30分コマにおける対象エリア価格とシステム価格を表す"""

    delivery_date: date
    slot: int = Field(ge=1, le=48)
    target_price_yen_per_kwh: float = Field(ge=0)
    system_price_yen_per_kwh: float = Field(ge=0)


class ObservedDayPriceSeries(StrictModel):
    """分析締切日の欠落のない48コマ実観測を保持する"""

    selection_rule: Literal["analysis_period_last_complete_day"]
    rows: tuple[ObservedDayPricePoint, ...]

    @model_validator(mode="after")
    def validate_complete_day(self) -> Self:
        """同じ受渡日の48コマが昇順で1度ずつ現れることを保証する"""
        if len(self.rows) != 48 or [row.slot for row in self.rows] != list(range(1, 49)):
            raise ValueError("Observed-day series must contain ordered slots 1 through 48.")
        if len({row.delivery_date for row in self.rows}) != 1:
            raise ValueError("Observed-day series must contain one delivery date.")
        return self


class MarketEdaObservedResult(StrictModel):
    """市場EDA結果から公開図に必要な1日曲線と来歴だけを取り出す"""

    analysis_id: Literal["market-eda-v1"]
    database_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    target_area: str
    delivery_period: tuple[date, date]
    observed_day_price: ObservedDayPriceSeries


def load_market_eda_observed_result(path: Path) -> MarketEdaObservedResult:
    """市場EDA JSONから表示に必要な項目だけを厳格な型へ射影する"""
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
