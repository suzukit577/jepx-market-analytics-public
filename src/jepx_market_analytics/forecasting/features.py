"""翌日48コマ価格を予測するためのカレンダー・遅行・位相特徴を作る"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.analytics.market_frame import DailyMarketData
from jepx_market_analytics.core.calendar import CALENDAR_FEATURE_NAMES, calendar_feature_values
from jepx_market_analytics.forecasting.config import ForecastFeatures
from jepx_market_analytics.forecasting.fundamentals import DailyFundamentalsData
from jepx_market_analytics.forecasting.topology import (
    TOPOLOGY_FEATURE_NAMES,
    build_daily_market_states,
    build_rolling_topology_features,
)


@dataclass(frozen=True)
class ForecastDataset:
    """モデル間で共有する日次48コマの特徴量、目的値、日付を保持する"""

    dates: tuple[date, ...]
    base_features: NDArray[np.float64]
    topology_features: NDArray[np.float64]
    fundamental_features: NDArray[np.float64]
    targets: NDArray[np.float64]
    base_feature_names: tuple[str, ...]
    topology_feature_names: tuple[str, ...]
    fundamental_feature_names: tuple[str, ...]


def _calendar_features(current_date: date) -> tuple[NDArray[np.float64], tuple[str, ...]]:
    """予測対象日前に確定している暦とコマだけから周期特徴を作る"""
    slots = np.arange(48, dtype=np.float64)
    daily_values = calendar_feature_values(current_date)
    # 周期の端点を連続に表し、12月末や23:30を数値上の不連続点にしない
    values = np.column_stack(
        (
            np.sin(2.0 * np.pi * slots / 48.0),
            np.cos(2.0 * np.pi * slots / 48.0),
            *(np.full(48, value) for value in daily_values),
        )
    )
    names = ("slot_sin", "slot_cos", *CALENDAR_FEATURE_NAMES)
    return values, names


def _lag_features(
    market: DailyMarketData,
    index: int,
    lag_days: list[int],
) -> tuple[list[NDArray[np.float64]], list[str]]:
    """公表済みの過去日だけから、同じコマの価格・量・価格差を取り出す"""
    values: list[NDArray[np.float64]] = []
    names: list[str] = []
    basis = market.area_basis
    series = (
        ("target_price", market.target_price),
        ("system_price", market.system_price),
        ("matched_mwh", market.matched_mwh),
        ("area_basis", basis),
    )
    for lag in lag_days:
        for name, observations in series:
            values.append(observations[index - lag][:, np.newaxis])
            names.append(f"{name}_lag_{lag}d")
    return values, names


def _rolling_features(
    market: DailyMarketData,
    index: int,
    windows: list[int],
) -> tuple[list[NDArray[np.float64]], list[str]]:
    """各コマの過去窓を集約し、直近水準と変動の情報を全標本のまま残す"""
    values: list[NDArray[np.float64]] = []
    names: list[str] = []
    series = (
        ("target_price", market.target_price),
        ("system_price", market.system_price),
        ("matched_mwh", market.matched_mwh),
        ("area_basis", market.area_basis),
    )
    for window in windows:
        for name, observations in series:
            history = observations[index - window : index]
            values.extend(
                (
                    np.mean(history, axis=0)[:, np.newaxis],
                    np.std(history, axis=0)[:, np.newaxis],
                )
            )
            names.extend((f"{name}_mean_{window}d", f"{name}_std_{window}d"))
    return values, names


def _previous_day_summary(
    market: DailyMarketData,
    index: int,
) -> tuple[list[NDArray[np.float64]], list[str]]:
    """表形式モデルにも前日48コマ全体の水準と振れ幅を伝える"""
    previous_price = market.target_price[index - 1]
    previous_basis = market.area_basis[index - 1]
    summaries = (
        ("previous_day_price_mean", float(np.mean(previous_price))),
        ("previous_day_price_std", float(np.std(previous_price))),
        ("previous_day_price_max", float(np.max(previous_price))),
        ("previous_day_price_min", float(np.min(previous_price))),
        ("previous_day_abs_basis_max", float(np.max(np.abs(previous_basis)))),
    )
    return [np.full((48, 1), value) for _, value in summaries], [name for name, _ in summaries]


def _fundamental_features(
    fundamentals: DailyFundamentalsData,
    index: int,
    settings: ForecastFeatures,
) -> tuple[list[NDArray[np.float64]], list[str]]:
    """公表遅延に応じた需要・気象と発電量の過去同コマだけを取り出す"""
    values: list[NDArray[np.float64]] = []
    names: list[str] = []
    demand_weather_indices = range(4)
    generation_indices = range(4, len(fundamentals.series_names))
    # 系列の公表遅延が異なるため、需要・気象と発電を同じlagで一括処理しない
    for lag in settings.demand_weather_lag_days:
        for feature in demand_weather_indices:
            values.append(fundamentals.values[index - lag, :, feature][:, np.newaxis])
            names.append(f"{fundamentals.series_names[feature]}_lag_{lag}d")
    for lag in settings.generation_lag_days:
        for feature in generation_indices:
            values.append(fundamentals.values[index - lag, :, feature][:, np.newaxis])
            names.append(f"{fundamentals.series_names[feature]}_lag_{lag}d")
    return values, names


def build_forecast_dataset(
    market: DailyMarketData,
    settings: ForecastFeatures,
    fundamentals: DailyFundamentalsData | None = None,
    *,
    include_topology: bool = True,
) -> ForecastDataset:
    """全モデルで共有する特徴量を、各予測日の直前までの情報だけから構築する。

    最長履歴を満たす日から全条件を同時に開始し、特徴量追加前後で評価標本を変えない
    """
    if settings.include_fundamentals:
        if fundamentals is None or fundamentals.dates != market.dates:
            raise ValueError("Forecast fundamentals must align with all market dates.")
    fundamental_lags = (
        [*settings.demand_weather_lag_days, *settings.generation_lag_days]
        if settings.include_fundamentals
        else [1]
    )
    # 条件別に開始日を変えると追加特徴の効果と標本期間の差を分離できない
    history_days = max(
        max(settings.lag_days),
        max(settings.rolling_window_days),
        settings.topology_lookback_days,
        max(fundamental_lags),
    )
    if len(market.dates) <= history_days:
        raise ValueError("Market history is too short for the configured forecast features.")

    if include_topology:
        states = build_daily_market_states(
            market.target_price,
            market.system_price,
            market.matched_mwh,
        )
        topology = build_rolling_topology_features(states, settings.topology_lookback_days)
    else:
        # 全国比較では位相特徴を使わないため、入力へ入らない計算で実行時間を増やさない
        topology = np.empty((len(market.dates), 0), dtype=np.float64)
    daily_features: list[NDArray[np.float64]] = []
    daily_fundamentals: list[NDArray[np.float64]] = []
    feature_names: tuple[str, ...] | None = None
    fundamental_names: tuple[str, ...] = ()
    for index in range(history_days, len(market.dates)):
        calendar, calendar_names = _calendar_features(market.dates[index])
        lag_values, lag_names = _lag_features(market, index, settings.lag_days)
        rolling_values, rolling_names = _rolling_features(
            market,
            index,
            settings.rolling_window_days,
        )
        summary_values, summary_names = _previous_day_summary(market, index)
        values = np.column_stack((calendar, *lag_values, *rolling_values, *summary_values))
        names = (*calendar_names, *lag_names, *rolling_names, *summary_names)
        if feature_names is None:
            feature_names = names
        elif feature_names != names:
            # 列順は学習済み係数の意味そのものなので、日付ごとの偶発的な変化を停止させる
            raise AssertionError("Forecast feature order changed between dates.")
        daily_features.append(values)
        if fundamentals is not None and settings.include_fundamentals:
            fundamental_values, current_names = _fundamental_features(fundamentals, index, settings)
            current_fundamental_names = tuple(current_names)
            if fundamental_names and fundamental_names != current_fundamental_names:
                raise AssertionError("Fundamentals feature order changed between dates.")
            fundamental_names = current_fundamental_names
            daily_fundamentals.append(np.column_stack(fundamental_values))

    base = np.stack(daily_features)
    selected_topology = topology[history_days:]
    targets = market.target_price[history_days:]
    fundamental_array = (
        np.stack(daily_fundamentals)
        if daily_fundamentals
        else np.empty((len(targets), 48, 0), dtype=np.float64)
    )
    # 外生系列の欠測は時間分割後に学習期間だけで採否を決めるため、ここでは保持する
    if not np.isfinite(base).all() or not np.isfinite(selected_topology).all():
        raise ValueError("Forecast features contain a non-finite value.")
    if feature_names is None:
        raise AssertionError("Forecast features were not constructed.")
    return ForecastDataset(
        dates=market.dates[history_days:],
        base_features=base,
        topology_features=selected_topology,
        fundamental_features=fundamental_array,
        targets=targets,
        base_feature_names=feature_names,
        topology_feature_names=TOPOLOGY_FEATURE_NAMES if include_topology else (),
        fundamental_feature_names=fundamental_names,
    )
