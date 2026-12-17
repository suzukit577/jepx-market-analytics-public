"""日次最大価格とスパイク分類で、日次曲線PH特徴の上積みを検証する"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.core.calendar import CALENDAR_FEATURE_NAMES, calendar_feature_values
from jepx_market_analytics.topology.curve_statistics import CURVE_STATISTIC_NAMES
from jepx_market_analytics.topology.daily_curve import DAILY_TOPOLOGY_FEATURE_NAMES


@dataclass(frozen=True)
class DailyForecastDataset:
    """翌日最大価格の基本特徴、曲線統計、位相特徴、目的値を保持する"""

    dates: tuple[date, ...]
    base_features: NDArray[np.float64]
    curve_statistic_features: NDArray[np.float64]
    topology_features: NDArray[np.float64]
    target_daily_max: NDArray[np.float64]
    base_feature_names: tuple[str, ...]
    curve_statistic_feature_names: tuple[str, ...]
    topology_feature_names: tuple[str, ...]


def _calendar(current_date: date) -> tuple[float, ...]:
    """予測対象日の共通市場カレンダー特徴を返す"""
    return calendar_feature_values(current_date)


def build_daily_forecast_dataset(
    dates: tuple[date, ...],
    prices: NDArray[np.float64],
    curve_statistics: NDArray[np.float64],
    topology_summaries: NDArray[np.float64],
) -> DailyForecastDataset:
    """予測日より前の価格とdiagram要約だけから、日次予測標本を構築する。

    欠損日をまたぐ履歴窓は除外し、基本特徴とPH追加条件で同じ予測日だけを使う
    """
    values = np.asarray(prices, dtype=np.float64)
    statistics = np.asarray(curve_statistics, dtype=np.float64)
    summaries = np.asarray(topology_summaries, dtype=np.float64)
    if values.shape != (len(dates), 48):
        raise ValueError("Daily forecast prices must have one 48-slot row per date.")
    if statistics.shape != (len(dates), len(CURVE_STATISTIC_NAMES)):
        raise ValueError("Daily curve statistics have an invalid shape.")
    if summaries.shape != (len(dates), len(DAILY_TOPOLOGY_FEATURE_NAMES)):
        raise ValueError("Daily topology summaries have an invalid shape.")
    if (
        not np.isfinite(values).all()
        or not np.isfinite(statistics).all()
        or not np.isfinite(summaries).all()
    ):
        raise ValueError("Daily forecast inputs contain a non-finite value.")

    daily_max = np.max(values, axis=1)
    # 基本特徴の最長lagを起点に固定し、PH追加条件だけ評価期間が長くならないようにする
    history_days = 28
    base_rows: list[tuple[float, ...]] = []
    statistic_rows: list[NDArray[np.float64]] = []
    topology_rows: list[NDArray[np.float64]] = []
    selected_indices: list[int] = []
    for index in range(history_days, len(dates)):
        history_dates = dates[index - history_days : index + 1]
        if any(
            (current - previous).days != 1
            for previous, current in zip(history_dates, history_dates[1:], strict=False)
        ):
            # 欠損日を1日前や28日前の観測として扱わず、影響する予測日を除外する
            continue
        selected_indices.append(index)
        previous = values[index - 1]
        lagged_max = tuple(float(daily_max[index - lag]) for lag in (1, 2, 7, 14, 28))
        rolling: list[float] = []
        for window in (7, 28):
            history = daily_max[index - window : index]
            rolling.extend((float(np.mean(history)), float(np.std(history))))
        base_rows.append(
            (
                *_calendar(dates[index]),
                float(np.mean(previous)),
                float(np.std(previous)),
                float(np.min(previous)),
                float(np.max(previous)),
                *lagged_max,
                *rolling,
            )
        )
        # PHと同じ利用可能時点を使い、比較へ情報量の差を混ぜない
        statistic_rows.append(
            np.concatenate(
                (
                    statistics[index - 1],
                    np.mean(statistics[index - 7 : index], axis=0),
                )
            )
        )
        # 当日diagramは終値確定後にしか得られないため、前日と直前7日だけを使う
        topology_rows.append(
            np.concatenate(
                (
                    summaries[index - 1],
                    np.mean(summaries[index - 7 : index], axis=0),
                )
            )
        )
    base_names = (
        *CALENDAR_FEATURE_NAMES,
        "previous_price_mean",
        "previous_price_std",
        "previous_price_min",
        "previous_price_max",
        "daily_max_lag_1d",
        "daily_max_lag_2d",
        "daily_max_lag_7d",
        "daily_max_lag_14d",
        "daily_max_lag_28d",
        "daily_max_mean_7d",
        "daily_max_std_7d",
        "daily_max_mean_28d",
        "daily_max_std_28d",
    )
    topology_names = tuple(
        [f"previous_{name}" for name in DAILY_TOPOLOGY_FEATURE_NAMES]
        + [f"mean_7d_{name}" for name in DAILY_TOPOLOGY_FEATURE_NAMES]
    )
    statistic_names = tuple(
        [f"previous_{name}" for name in CURVE_STATISTIC_NAMES]
        + [f"mean_7d_{name}" for name in CURVE_STATISTIC_NAMES]
    )
    if not selected_indices:
        raise ValueError("No consecutive forecast window remains after missing-day removal.")
    return DailyForecastDataset(
        dates=tuple(dates[index] for index in selected_indices),
        base_features=np.asarray(base_rows, dtype=np.float64),
        curve_statistic_features=np.asarray(statistic_rows, dtype=np.float64),
        topology_features=np.asarray(topology_rows, dtype=np.float64),
        target_daily_max=daily_max[selected_indices],
        base_feature_names=base_names,
        curve_statistic_feature_names=statistic_names,
        topology_feature_names=topology_names,
    )
