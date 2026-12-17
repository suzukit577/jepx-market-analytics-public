"""公開DuckDBから市場分析に共通する日次48コマを読み込む"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True)
class DailyMarketData:
    """日付を第1軸、48コマを第2軸にそろえた市場観測値を保持する"""

    dates: tuple[date, ...]
    target_price: NDArray[np.float64]
    system_price: NDArray[np.float64]
    matched_mwh: NDArray[np.float64]

    @property
    def area_basis(self) -> NDArray[np.float64]:
        """対象エリア価格からシステムプライスを引いた価格差を返す"""
        return self.target_price - self.system_price


def load_daily_market_data(
    database: Path,
    area_id: str,
    delivery_start: date,
    delivery_end: date,
) -> DailyMarketData:
    """対象エリアの連続した日次48コマを読み取り専用DuckDBから返す"""
    query = """
        SELECT
            market.delivery_date
            , market.slot
            , area.area_price_yen_per_kwh
            , market.system_price_yen_per_kwh
            , market.matched_mwh
        FROM
            silver.market_interval AS market
        INNER JOIN gold.area_price AS area
            ON market.delivery_start = area.delivery_start
        WHERE
            area.area_id = ?
            AND market.delivery_date BETWEEN ? AND ?
        ORDER BY
            market.delivery_date ASC
            , market.slot ASC
        ;
    """
    try:
        # 予測実行がウェアハウスを変更しないことを接続モードでも保証する
        with duckdb.connect(str(database), read_only=True) as connection:
            rows = connection.execute(
                query,
                (area_id, delivery_start, delivery_end),
            ).fetchall()
    except duckdb.Error as exc:
        raise ValueError(f"Cannot load forecast market data: {exc}") from exc
    if not rows:
        raise ValueError("Forecast market data is empty.")

    dates = tuple(sorted({row[0] for row in rows}))
    if len(rows) != len(dates) * 48:
        raise ValueError("Forecast market data must contain exactly 48 intervals per day.")
    expected_slots = list(range(1, 49))
    for index, current_date in enumerate(dates):
        daily_rows = rows[index * 48 : (index + 1) * 48]
        if [int(row[1]) for row in daily_rows] != expected_slots:
            raise ValueError(f"Forecast market data has invalid slots on {current_date}.")
        if index and (current_date - dates[index - 1]).days != 1:
            raise ValueError("Forecast market dates must be consecutive.")

    values = np.asarray([[float(value) for value in row[2:]] for row in rows], dtype=np.float64)
    shaped = values.reshape(len(dates), 48, 3)
    if not np.isfinite(shaped).all():
        raise ValueError("Forecast market data contains a non-finite value.")
    return DailyMarketData(
        dates=dates,
        target_price=shaped[:, :, 0],
        system_price=shaped[:, :, 1],
        matched_mwh=shaped[:, :, 2],
    )
