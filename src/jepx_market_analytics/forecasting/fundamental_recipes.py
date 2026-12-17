"""ファンダメンタルズの情報集合と表現を比較する特徴レシピを作る"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.forecasting.features import ForecastDataset
from jepx_market_analytics.forecasting.fundamental_study_config import FeatureRecipeName
from jepx_market_analytics.forecasting.fundamentals import DailyFundamentalsData

_DEMAND_PREFIXES = ("demand_",)
_WEATHER_PREFIXES = ("temperature_", "wind_speed_", "solar_radiation_")
_GENERATION_MARKER = "_generation_"


@dataclass(frozen=True)
class FundamentalFeatureRecipe:
    """1つの情報集合に属する日次48コマ特徴と公開可否を保持する"""

    name: FeatureRecipeName
    features: NDArray[np.float64]
    feature_names: tuple[str, ...]
    groups: tuple[str, ...]
    deployable: bool


def _indices_with_prefixes(names: tuple[str, ...], prefixes: tuple[str, ...]) -> list[int]:
    """命名契約から同じ意味の特徴列位置を選ぶ"""
    return [index for index, name in enumerate(names) if name.startswith(prefixes)]


def _generation_indices(names: tuple[str, ...]) -> list[int]:
    """燃種別の公開発電実績lagだけを選ぶ"""
    return [index for index, name in enumerate(names) if _GENERATION_MARKER in name]


def _subset(
    values: NDArray[np.float64],
    names: tuple[str, ...],
    indices: list[int],
) -> tuple[NDArray[np.float64], tuple[str, ...]]:
    """列位置と名前を同じ順序で切り出す"""
    return values[:, :, indices], tuple(names[index] for index in indices)


def _weekly_proxy_indices(names: tuple[str, ...]) -> list[int]:
    """予測時点で利用できる前週同曜日の実績列を選ぶ"""
    return [index for index, name in enumerate(names) if name.endswith("_lag_7d")]


def _lag_index(names: tuple[str, ...]) -> dict[tuple[str, int], int]:
    """末尾のlag日数を外した系列名と列位置を対応付ける"""
    result: dict[tuple[str, int], int] = {}
    for index, name in enumerate(names):
        stem, marker, lag_text = name.rpartition("_lag_")
        if not marker or not lag_text.endswith("d"):
            continue
        try:
            lag = int(lag_text[:-1])
        except ValueError:
            continue
        result[(stem, lag)] = index
    return result


def _derived_features(
    values: NDArray[np.float64],
    names: tuple[str, ...],
) -> tuple[NDArray[np.float64], tuple[str, ...]]:
    """水準だけでは表しにくい変化、気温非線形、報告発電構成を作る"""
    lookup = _lag_index(names)
    columns: list[NDArray[np.float64]] = []
    derived_names: list[str] = []
    stems = sorted({stem for stem, _ in lookup})
    for stem in stems:
        available_lags = sorted(lag for current_stem, lag in lookup if current_stem == stem)
        for short, long in zip(available_lags, available_lags[1:], strict=False):
            columns.append(values[:, :, lookup[(stem, short)]] - values[:, :, lookup[(stem, long)]])
            derived_names.append(f"{stem}_change_{short}d_to_{long}d")

    for lag in (2, 7, 14):
        key = ("temperature_c", lag)
        if key not in lookup:
            continue
        temperature = values[:, :, lookup[key]]
        columns.extend(
            (
                np.square(temperature),
                np.maximum(18.0 - temperature, 0.0),
                np.maximum(temperature - 22.0, 0.0),
            )
        )
        derived_names.extend(
            (
                f"temperature_squared_lag_{lag}d",
                f"heating_degree_lag_{lag}d",
                f"cooling_degree_lag_{lag}d",
            )
        )

    for lag in (3, 7, 14):
        generation_indices = [
            index
            for (stem, current_lag), index in lookup.items()
            if current_lag == lag and stem.endswith("_generation_mwh")
        ]
        if not generation_indices:
            continue
        generation = values[:, :, generation_indices]
        reported = np.any(np.isfinite(generation), axis=2)
        total = np.nansum(generation, axis=2)
        total[~reported] = np.nan
        columns.append(total)
        derived_names.append(f"reported_generation_total_lag_{lag}d")

    if not columns:
        return np.empty((*values.shape[:2], 0), dtype=np.float64), ()
    return np.stack(columns, axis=2), tuple(derived_names)


def _oracle_features(
    dataset: ForecastDataset,
    fundamentals: DailyFundamentalsData,
) -> tuple[NDArray[np.float64], tuple[str, ...]]:
    """運用できない同日実績の診断入力を市場日付へ整列する"""
    index_by_date = {current_date: index for index, current_date in enumerate(fundamentals.dates)}
    try:
        indices = [index_by_date[current_date] for current_date in dataset.dates]
    except KeyError as exc:
        raise ValueError(f"Oracle fundamentals are missing a market date: {exc}") from exc
    values = fundamentals.values[np.asarray(indices)]
    names = tuple(f"{name}_current_day_oracle" for name in fundamentals.series_names)
    return values, names


def build_fundamental_recipes(
    dataset: ForecastDataset,
    fundamentals: DailyFundamentalsData,
    requested: list[FeatureRecipeName],
) -> tuple[FundamentalFeatureRecipe, ...]:
    """市場基準、外生群、派生表現、oracleを共通の日付軸で構成する"""
    raw = dataset.fundamental_features
    raw_names = dataset.fundamental_feature_names
    demand = _subset(raw, raw_names, _indices_with_prefixes(raw_names, _DEMAND_PREFIXES))
    weather = _subset(raw, raw_names, _indices_with_prefixes(raw_names, _WEATHER_PREFIXES))
    generation = _subset(raw, raw_names, _generation_indices(raw_names))
    weekly_proxy = _subset(raw, raw_names, _weekly_proxy_indices(raw_names))
    derived = _derived_features(raw, raw_names)
    oracle = _oracle_features(dataset, fundamentals)
    blocks: dict[FeatureRecipeName, tuple[NDArray[np.float64], tuple[str, ...]]] = {
        "market": (np.empty((*dataset.base_features.shape[:2], 0)), ()),
        "weekly_proxy": weekly_proxy,
        "demand": demand,
        "weather": weather,
        "generation": generation,
        "all_raw": (raw, raw_names),
        "all_derived": (
            np.concatenate((raw, derived[0]), axis=2),
            (*raw_names, *derived[1]),
        ),
        "oracle_all": oracle,
    }
    group_names: dict[FeatureRecipeName, tuple[str, ...]] = {
        "market": ("market",),
        "weekly_proxy": ("market", "weekly_proxy"),
        "demand": ("market", "demand"),
        "weather": ("market", "weather"),
        "generation": ("market", "generation"),
        "all_raw": ("market", "demand", "weather", "generation"),
        "all_derived": ("market", "demand", "weather", "generation", "derived"),
        "oracle_all": ("market", "oracle"),
    }
    recipes: list[FundamentalFeatureRecipe] = []
    for name in requested:
        extra, extra_names = blocks[name]
        features = np.concatenate((dataset.base_features, extra), axis=2)
        recipes.append(
            FundamentalFeatureRecipe(
                name=name,
                features=features,
                feature_names=(*dataset.base_feature_names, *extra_names),
                groups=group_names[name],
                deployable=name != "oracle_all",
            )
        )
    return tuple(recipes)
