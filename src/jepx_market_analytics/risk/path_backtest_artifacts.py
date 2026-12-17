"""価格曲線シナリオのローリング検証を表形式の成果物へ変換する"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date

from jepx_market_analytics.risk.path_backtest_models import (
    PathModelBacktestSummary,
    RollingPathBacktest,
)


@dataclass(frozen=True)
class PathBacktestRow:
    """1つの評価日、モデル、信頼水準に対する損失検証結果を表す"""

    delivery_date: date
    model: str
    confidence_level: float
    calibration_start: date
    calibration_end: date
    calibration_days: int
    simulations: int
    random_seed: int
    reference_cost_yen: float
    realized_cost_yen: float
    realized_loss_yen: float
    forecast_var_yen: float
    forecast_expected_shortfall_yen: float
    is_var_exceedance: bool
    pointwise_interval_coverage_rate: float
    mean_pointwise_crps_yen_per_kwh: float
    energy_score_yen_per_kwh: float
    variogram_score_yen_per_kwh: float
    mean_offdiagonal_correlation: float | None
    valid_correlation_pairs: int
    spike_threshold_yen_per_kwh: float
    forecast_spike_probability: float
    is_realized_spike: bool


@dataclass(frozen=True)
class PathIntervalRow:
    """1つの評価日、モデル、信頼水準、コマに対する予測区間を表す"""

    delivery_date: date
    model: str
    confidence_level: float
    slot: int
    lower_yen_per_kwh: float
    upper_yen_per_kwh: float
    realized_yen_per_kwh: float
    is_covered: bool


def flatten_path_backtest(
    backtest: RollingPathBacktest,
    realized_prices: dict[date, tuple[float, ...]],
) -> tuple[tuple[PathBacktestRow, ...], tuple[PathIntervalRow, ...]]:
    """型付き結果を日次損失行と48コマの区間行へ展開する"""
    backtest_rows: list[PathBacktestRow] = []
    interval_rows: list[PathIntervalRow] = []
    for origin in backtest.origins:
        realized_path = realized_prices[origin.delivery_date]
        if len(realized_path) != 48:
            raise ValueError("Realized path must contain exactly 48 intervals.")
        for estimate in origin.estimates:
            backtest_rows.append(
                PathBacktestRow(
                    delivery_date=origin.delivery_date,
                    model=origin.model,
                    confidence_level=estimate.confidence_level,
                    calibration_start=origin.calibration_start,
                    calibration_end=origin.calibration_end,
                    calibration_days=origin.calibration_days,
                    simulations=origin.simulations,
                    random_seed=origin.random_seed,
                    reference_cost_yen=origin.reference_cost_yen,
                    realized_cost_yen=origin.realized_cost_yen,
                    realized_loss_yen=origin.realized_loss_yen,
                    forecast_var_yen=estimate.var_yen,
                    forecast_expected_shortfall_yen=estimate.expected_shortfall_yen,
                    is_var_exceedance=estimate.is_var_exceedance,
                    pointwise_interval_coverage_rate=(estimate.pointwise_interval_coverage_rate),
                    mean_pointwise_crps_yen_per_kwh=(origin.mean_pointwise_crps_yen_per_kwh),
                    energy_score_yen_per_kwh=origin.energy_score_yen_per_kwh,
                    variogram_score_yen_per_kwh=origin.variogram_score_yen_per_kwh,
                    mean_offdiagonal_correlation=origin.mean_offdiagonal_correlation,
                    valid_correlation_pairs=origin.valid_correlation_pairs,
                    spike_threshold_yen_per_kwh=origin.spike_threshold_yen_per_kwh,
                    forecast_spike_probability=origin.forecast_spike_probability,
                    is_realized_spike=origin.is_realized_spike,
                )
            )
            for index, (lower, upper, realized) in enumerate(
                zip(
                    estimate.pointwise_interval_lower_yen_per_kwh,
                    estimate.pointwise_interval_upper_yen_per_kwh,
                    realized_path,
                    strict=True,
                ),
                start=1,
            ):
                interval_rows.append(
                    PathIntervalRow(
                        delivery_date=origin.delivery_date,
                        model=origin.model,
                        confidence_level=estimate.confidence_level,
                        slot=index,
                        lower_yen_per_kwh=lower,
                        upper_yen_per_kwh=upper,
                        realized_yen_per_kwh=realized,
                        is_covered=lower <= realized <= upper,
                    )
                )
    return tuple(backtest_rows), tuple(interval_rows)


def path_backtest_summary(
    summaries: tuple[PathModelBacktestSummary, ...],
) -> list[dict[str, object]]:
    """入れ子の検定結果を含むモデル別集計をJSON互換の辞書へ変換する"""
    return [asdict(summary) for summary in summaries]
