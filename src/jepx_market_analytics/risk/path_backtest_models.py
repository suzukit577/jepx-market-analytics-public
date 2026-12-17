"""翌日価格曲線シナリオのローリング検証で共有する型付き契約を定義する"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from jepx_market_analytics.risk.backtesting import (
    ChristoffersenTestResult,
    KupiecTestResult,
)
from jepx_market_analytics.risk.path_processes import (
    PATH_PROCESS_NAMES,
    ProcessCalibration,
    ProcessName,
)


@dataclass(frozen=True)
class PathBacktestSettings:
    """5過程を同じ条件で検証するための推定窓、乱数、購入条件を表す"""

    calibration_window_days: int
    confidence_levels: tuple[float, ...]
    simulations: int
    random_seed: int
    ewma_half_life_days: float
    ewma_initialization_days: int
    factor_count: int
    price_floor_yen_per_kwh: float
    price_cap_yen_per_kwh: float
    mwh_per_interval: float
    processes: tuple[ProcessName, ...] = PATH_PROCESS_NAMES

    def __post_init__(self) -> None:
        """推定可能性と方式間の比較可能性を損なう設定を拒否する"""
        if self.calibration_window_days < 30:
            raise ValueError("calibration_window_days must be at least 30.")
        if self.processes != PATH_PROCESS_NAMES:
            raise ValueError("processes must use the canonical five-model order.")
        if (
            not self.confidence_levels
            or self.confidence_levels != tuple(sorted(set(self.confidence_levels)))
            or any(not 0.5 < level < 1.0 for level in self.confidence_levels)
        ):
            raise ValueError("confidence_levels must be unique, sorted, and between 0.5 and 1.")
        if self.simulations < 1_000:
            raise ValueError("simulations must be at least 1000.")
        if self.random_seed < 0:
            raise ValueError("random_seed must be non-negative.")
        finite_positive = (
            self.ewma_half_life_days,
            self.price_floor_yen_per_kwh,
            self.price_cap_yen_per_kwh,
            self.mwh_per_interval,
        )
        if any(not math.isfinite(value) or value <= 0.0 for value in finite_positive):
            raise ValueError(
                "Path backtest scale and purchase settings must be finite and positive."
            )
        if not 2 <= self.ewma_initialization_days < self.calibration_window_days - 1:
            raise ValueError("EWMA initialization must fit inside each calibration window.")
        if not 1 <= self.factor_count <= min(48, self.calibration_window_days - 2):
            raise ValueError("Factor count exceeds the daily-change rank.")
        if self.price_floor_yen_per_kwh >= self.price_cap_yen_per_kwh:
            raise ValueError("price floor must be below price cap.")


@dataclass(frozen=True)
class PathTailBacktestEstimate:
    """1つのモデル、評価起点、信頼水準に対する裾損失と経路被覆を表す"""

    confidence_level: float
    mean_loss_yen: float
    volatility_yen: float
    var_yen: float
    expected_shortfall_yen: float
    is_var_exceedance: bool
    pointwise_interval_lower_yen_per_kwh: tuple[float, ...]
    pointwise_interval_upper_yen_per_kwh: tuple[float, ...]
    pointwise_interval_coverage_rate: float


@dataclass(frozen=True)
class PathOriginBacktest:
    """1つのモデルと評価日について、校正条件と実現損失を対応付ける"""

    delivery_date: date
    model: ProcessName
    calibration_start: date
    calibration_end: date
    calibration_days: int
    simulations: int
    random_seed: int
    reference_cost_yen: float
    realized_cost_yen: float
    realized_loss_yen: float
    mean_pointwise_crps_yen_per_kwh: float
    energy_score_yen_per_kwh: float
    variogram_score_yen_per_kwh: float
    mean_offdiagonal_correlation: float | None
    valid_correlation_pairs: int
    spike_threshold_yen_per_kwh: float
    forecast_spike_probability: float
    is_realized_spike: bool
    calibration: ProcessCalibration
    estimates: tuple[PathTailBacktestEstimate, ...]


@dataclass(frozen=True)
class RollingPathBacktest:
    """全評価日と5過程の結果を日付、モデルの順で保持する"""

    origins: tuple[PathOriginBacktest, ...]


@dataclass(frozen=True)
class PathModelBacktestSummary:
    """モデルと信頼水準ごとに日次累積損失の検証結果を要約する"""

    model: ProcessName
    confidence_level: float
    observations: int
    exceedances: int
    exceedance_rate: float
    mean_var_yen: float
    mean_expected_shortfall_yen: float
    mean_pointwise_interval_coverage_rate: float
    mean_pointwise_crps_yen_per_kwh: float
    mean_energy_score_yen_per_kwh: float
    mean_es_residual_on_exceedance_yen: float | None
    kupiec: KupiecTestResult
    christoffersen: ChristoffersenTestResult


@dataclass(frozen=True)
class PathPeriodDiagnostic:
    """全期間・四半期・季節の記述的診断を、検定や方式選択と分けて保持する"""

    period_kind: str
    period: str
    model: ProcessName
    confidence_level: float
    observations: int
    exceedances: int
    exceedance_rate: float
    mean_pointwise_interval_coverage_rate: float
    mean_pointwise_crps_yen_per_kwh: float
    mean_energy_score_yen_per_kwh: float
    mean_variogram_score_yen_per_kwh: float
    mean_offdiagonal_correlation: float | None
    correlation_origins: int
    min_valid_correlation_pairs: int
    mean_forecast_spike_probability: float
    realized_spike_rate: float
