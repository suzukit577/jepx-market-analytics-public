"""日次状態による価格曲線シナリオの校正、形状、再現性を検査する"""

from collections.abc import Callable
from typing import TypedDict

import numpy as np
import pytest
from numpy.typing import NDArray

from jepx_market_analytics.risk.path_processes import (
    PATH_PROCESS_NAMES,
    ProcessName,
    calibrate_process,
    simulate_price_paths,
)


class SimulationArguments(TypedDict):
    """全価格曲線モデルへ共通に渡すシミュレーション条件を表す"""

    simulations: int
    random_seed: int
    price_floor: float
    price_cap: float


def _prices() -> np.ndarray:
    """日内季節性と小さい日方向の残差を持つ正のテスト価格を作る"""
    slots = np.arange(48, dtype=np.float64)
    seasonal = 12.0 + 2.0 * np.sin(2.0 * np.pi * slots / 48.0)
    days = [seasonal + 0.3 * np.sin(day / 5.0 + slots / 8.0) for day in range(90)]
    return np.asarray(days, dtype=np.float64)


@pytest.mark.parametrize("model", PATH_PROCESS_NAMES)
def test_each_process_returns_reproducible_bounded_daily_paths(model: ProcessName) -> None:
    """5方式が同じseedで同じ価格境界内の48コマ曲線を返す"""
    prices = _prices()
    calibration = calibrate_process(prices, model)
    arguments: SimulationArguments = dict(
        simulations=1000,
        random_seed=577,
        price_floor=0.01,
        price_cap=1000.0,
    )
    first = simulate_price_paths(prices, calibration, **arguments)
    second = simulate_price_paths(prices, calibration, **arguments)
    assert first.shape == (1000, 48)
    assert np.array_equal(first, second)
    assert np.all((0.01 <= first) & (first <= 1000.0))


@pytest.mark.parametrize(
    ("model", "transform"),
    [
        ("day_vector_bootstrap", np.log),
        ("day_vector_bootstrap_additive", lambda values: values),
    ],
)
def test_daily_bootstrap_preserves_observed_cross_slot_change(
    model: ProcessName,
    transform: Callable[[np.ndarray], np.ndarray],
) -> None:
    """乗法版と加法版が48コマを分解せず観測済み日次変化を再標本化する"""
    prices = _prices()
    calibration = calibrate_process(prices, model)
    paths = simulate_price_paths(
        prices,
        calibration,
        simulations=1000,
        random_seed=577,
        price_floor=0.01,
        price_cap=1000.0,
    )
    observed_changes = np.diff(transform(prices), axis=0)
    simulated_changes = transform(paths) - transform(prices[-1])[np.newaxis, :]
    for change in simulated_changes:
        assert np.any(np.all(np.isclose(observed_changes, change), axis=1))


def test_daily_ou_calibration_recovers_known_day_direction_coefficient() -> None:
    """各コマの日方向AR(1)から既知の平均回帰係数を回復する"""
    generator = np.random.default_rng(577)
    phi = 0.82
    residuals = np.zeros((800, 48), dtype=np.float64)
    innovations = generator.normal(0.0, 0.04, size=(799, 48))
    for day in range(1, len(residuals)):
        residuals[day] = phi * residuals[day - 1] + innovations[day - 1]
    slots = np.arange(48, dtype=np.float64)
    seasonal = 12.0 + 2.0 * np.sin(2.0 * np.pi * slots / 48.0)
    prices = seasonal[np.newaxis, :] + residuals

    calibration = calibrate_process(prices, "daily_ou")
    fitted = np.asarray(calibration.parameters["phi_per_day"])

    assert fitted.shape == (48,)
    assert float(np.mean(fitted)) == pytest.approx(phi, abs=0.02)


def test_daily_ou_does_not_accumulate_variance_across_delivery_slots() -> None:
    """受渡コマを時系列stepとみなさず、後半コマだけ分散を累積させない"""
    generator = np.random.default_rng(17)
    common = generator.normal(0.0, 0.2, size=(120, 1))
    prices = 12.0 + np.repeat(common, 48, axis=1)
    calibration = calibrate_process(prices, "daily_ou")

    paths = simulate_price_paths(
        prices,
        calibration,
        simulations=4000,
        random_seed=577,
        price_floor=0.01,
        price_cap=1000.0,
    )
    slot_volatility = np.std(paths, axis=0)

    assert np.max(slot_volatility) / np.min(slot_volatility) < 1.15


def test_daily_ou_preserves_cross_slot_innovation_dependence() -> None:
    """共通する日次shockを48個の独立shockへ分解しない"""
    generator = np.random.default_rng(29)
    common = generator.normal(0.0, 0.2, size=(180, 1))
    idiosyncratic = generator.normal(0.0, 0.01, size=(180, 48))
    prices = 12.0 + common + idiosyncratic
    calibration = calibrate_process(prices, "daily_ou")

    paths = simulate_price_paths(
        prices,
        calibration,
        simulations=4000,
        random_seed=577,
        price_floor=0.01,
        price_cap=1000.0,
    )
    correlation: NDArray[np.float64] = np.asarray(
        np.corrcoef(paths, rowvar=False), dtype=np.float64
    )
    off_diagonal = []
    for row in range(48):
        for column in range(row + 1, 48):
            off_diagonal.append(correlation[row, column])

    assert calibration.parameters.get("innovation_covariance") is not None
    assert float(np.mean(off_diagonal)) > 0.9


def test_factor_gaussian_uses_requested_daily_factor_count() -> None:
    """因子正規モデルが48次元変化の指定rankと対角残差を保持する"""
    calibration = calibrate_process(_prices(), "factor_gaussian", factor_count=4)

    assert calibration.parameters["factor_count"] == 4.0
    assert np.asarray(calibration.parameters["factor_components"]).shape == (4, 48)
    assert len(calibration.parameters["residual_scales"]) == 48  # type: ignore[arg-type]
