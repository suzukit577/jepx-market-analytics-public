"""価格曲線シナリオの点別分位帯と公開用集約契約を検査する"""

from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest

from jepx_market_analytics.risk.path_behavior import (
    SAMPLE_PATH_COUNT,
    PathBehaviorRow,
    PathBehaviorSamplePath,
    PathBehaviorSummary,
    PathSampleSelection,
    equally_spaced_path_indices,
    summarize_price_path_behavior,
)
from jepx_market_analytics.risk.path_processes import PATH_PROCESS_NAMES


def _paths() -> np.ndarray:
    """固定抽出500曲線と境界率を同時に検査できる入力を作る"""
    levels = np.linspace(0.01, 1_000.0, 500)
    return np.vstack(tuple(np.full(48, level) for level in levels))


def _model_rows() -> tuple[PathBehaviorRow, ...]:
    """5方式48コマを持つ最小の完全な分位帯を作る"""
    paths = _paths()
    return tuple(
        row
        for model in PATH_PROCESS_NAMES
        for row in summarize_price_path_behavior(
            paths,
            model,
            price_floor_yen_per_kwh=0.01,
            price_cap_yen_per_kwh=1_000.0,
        ).rows
    )


def _model_sample_paths() -> tuple[PathBehaviorSamplePath, ...]:
    """5方式それぞれに生成順序から固定抽出した500曲線を作る"""
    paths = _paths()
    return tuple(
        sample
        for model in PATH_PROCESS_NAMES
        for sample in summarize_price_path_behavior(
            paths,
            model,
            price_floor_yen_per_kwh=0.01,
            price_cap_yen_per_kwh=1_000.0,
        ).sample_paths
    )


def _summary() -> PathBehaviorSummary:
    """モデル順、日付、価格境界がそろった成果物を返す"""
    conditioning_date = date(2026, 10, 3)
    return PathBehaviorSummary(
        conditioning_date=conditioning_date,
        delivery_date=conditioning_date + timedelta(days=1),
        initial_price_yen_per_kwh=24.28,
        simulations=500,
        price_floor_yen_per_kwh=0.01,
        price_cap_yen_per_kwh=1_000.0,
        model_seeds={model: 577 + index for index, model in enumerate(PATH_PROCESS_NAMES)},
        sample_selection=PathSampleSelection(
            method="equally_spaced_indices",
            sample_count=500,
            path_indices=tuple(range(500)),
        ),
        rows=_model_rows(),
        sample_paths=_model_sample_paths(),
    )


def test_summarizes_quantiles_and_boundary_hit_rates_without_raw_paths() -> None:
    """48コマの分位点と上下限到達率だけを順序付き行へ縮約する"""
    rows = _model_rows()

    assert len(rows) == len(PATH_PROCESS_NAMES) * 48
    first = rows[0]
    assert first.model == PATH_PROCESS_NAMES[0]
    assert first.slot == 1
    assert (
        first.q05_yen_per_kwh
        <= first.q25_yen_per_kwh
        <= first.q50_yen_per_kwh
        <= first.q75_yen_per_kwh
        <= first.q95_yen_per_kwh
    )
    assert first.q50_yen_per_kwh == pytest.approx(500.005)
    assert first.floor_hit_rate == pytest.approx(1 / 500)
    assert first.cap_hit_rate == pytest.approx(1 / 500)


def test_summary_records_common_condition_and_model_seeds() -> None:
    """5方式を比較する共通起点と方式別seedをJSON互換辞書へ残す"""
    summary = _summary()
    result = summary.to_dict()

    assert result["conditioning_date"] == date(2026, 10, 3)
    assert result["delivery_date"] == date(2026, 10, 4)
    assert result["initial_price_yen_per_kwh"] == 24.28
    assert result["model_seeds"] == {
        model: 577 + index for index, model in enumerate(PATH_PROCESS_NAMES)
    }
    assert result["sample_selection"] == {
        "method": "equally_spaced_indices",
        "sample_count": 500,
        "path_indices": tuple(range(500)),
    }
    assert result["sample_path_rounding_decimals"] == 3
    rows = result["rows"]
    sample_paths = result["sample_paths"]
    assert isinstance(rows, tuple)
    assert isinstance(sample_paths, tuple)
    assert len(rows) == len(PATH_PROCESS_NAMES) * 48
    assert len(sample_paths) == len(PATH_PROCESS_NAMES) * SAMPLE_PATH_COUNT
    first_path = sample_paths[0]
    assert max(len(str(value).partition(".")[2]) for value in first_path["prices_yen_per_kwh"]) <= 3


def test_selects_500_paths_by_result_independent_equal_spacing() -> None:
    """10万経路から両端を含む固定等間隔の生成番号だけを選ぶ"""
    selected = equally_spaced_path_indices(100_000)

    assert len(selected) == 500
    assert selected[:5] == (0, 200, 400, 601, 801)
    assert selected[-5:] == (99_197, 99_397, 99_598, 99_798, 99_999)
    assert selected == tuple(sorted(set(selected)))


def test_sample_paths_retain_selected_generator_rows() -> None:
    """経路の価格順位ではなく固定した生成番号の48コマを保持する"""
    paths = np.linspace(0.01, 1_000.0, 727 * 48).reshape(727, 48)

    summary = summarize_price_path_behavior(
        paths,
        "factor_gaussian",
        price_floor_yen_per_kwh=0.01,
        price_cap_yen_per_kwh=1_000.0,
    )

    assert tuple(path.path_index for path in summary.sample_paths) == equally_spaced_path_indices(
        727
    )
    for sample in summary.sample_paths:
        assert sample.prices_yen_per_kwh == tuple(
            float(value) for value in paths[sample.path_index]
        )


def test_summary_rejects_missing_model_slots() -> None:
    """欠落したコマを完全な5方式比較として保存しない"""
    summary = _summary()
    with pytest.raises(ValueError, match="five models and 48 unique slots"):
        replace(summary, rows=summary.rows[1:])


def test_summary_rejects_missing_fixed_sample_path() -> None:
    """1本でも欠けた固定抽出経路を完全な5方式比較として保存しない"""
    summary = _summary()
    with pytest.raises(ValueError, match="every process and selected path index"):
        replace(summary, sample_paths=summary.sample_paths[1:])


@pytest.mark.parametrize(
    "paths",
    [
        np.ones((10, 47)),
        np.full((10, 48), np.nan),
        np.zeros((10, 48)),
        np.full((10, 48), 1_000.01),
    ],
)
def test_rejects_unusable_or_out_of_bounds_paths(paths: np.ndarray) -> None:
    """不完全、非有限、設定境界外の経路を分位帯へ混入させない"""
    with pytest.raises(ValueError):
        summarize_price_path_behavior(
            paths,
            "factor_gaussian",
            price_floor_yen_per_kwh=0.01,
            price_cap_yen_per_kwh=1_000.0,
        )
