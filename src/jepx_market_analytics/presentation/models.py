"""公開ダッシュボードへ渡す固定結果のデータ契約を定義する"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from jepx_market_analytics.presentation.analysis_models import (
    ForecastDashboardOverview,
    FundamentalsDashboardOverview,
    PathRiskDashboardOverview,
    RollingForecastDashboardOverview,
)


class StrictModel(BaseModel):
    """入力に定義外の項目が混ざった場合に生成を停止する"""

    model_config = ConfigDict(extra="forbid")


RiskMethod = Literal[
    "historical",
    "season_time_historical",
    "ewma_filtered_historical",
    "variance_covariance",
    "gaussian_monte_carlo",
]


class BacktestWindow(StrictModel):
    """因子構築期間、固定長推定窓、評価期間を表す"""

    delivery_start: date
    delivery_end: date
    lag_intervals: int = Field(gt=0)
    estimation_window_days: int = Field(gt=0)
    evaluation_start: date
    evaluation_end: date


class BacktestExposure(StrictModel):
    """バックテストした線形エクスポージャー係数を表す"""

    name: str
    factor_ids: tuple[str, ...]
    weights_mwh: tuple[float, ...]


class KupiecResult(StrictModel):
    """無条件カバレッジ検定の固定結果を表す"""

    observations: int = Field(gt=0)
    exceedances: int = Field(ge=0)
    expected_rate: float = Field(ge=0, le=1)
    observed_rate: float = Field(ge=0, le=1)
    likelihood_ratio: float = Field(ge=0)
    p_value: float = Field(ge=0, le=1)


class ChristoffersenResult(StrictModel):
    """独立性と条件付きカバレッジ検定の固定結果を表す"""

    no_exceedance_to_no_exceedance: int = Field(ge=0)
    no_exceedance_to_exceedance: int = Field(ge=0)
    exceedance_to_no_exceedance: int = Field(ge=0)
    exceedance_to_exceedance: int = Field(ge=0)
    independence_likelihood_ratio: float = Field(ge=0)
    independence_p_value: float = Field(ge=0, le=1)
    conditional_coverage_likelihood_ratio: float = Field(ge=0)
    conditional_coverage_p_value: float = Field(ge=0, le=1)


class BacktestMethodResult(StrictModel):
    """1つの方式と信頼水準に対するローリング検証結果を表す"""

    method: RiskMethod
    confidence_level: float = Field(gt=0.5, lt=1)
    forecast_days: int = Field(gt=0)
    observations: int = Field(gt=0)
    exceedance_episode_count: int = Field(ge=0)
    mean_exceedance_episode_length_intervals: float | None = Field(ge=1)
    max_exceedance_episode_length_intervals: int | None = Field(ge=1)
    multi_interval_exceedance_share: float | None = Field(ge=0, le=1)
    mean_var_yen: float
    mean_expected_shortfall_yen: float
    mean_exceedance_loss_yen: float | None
    mean_expected_shortfall_on_exceedance_yen: float | None
    mean_es_residual_yen: float | None
    mean_excess_over_var_yen: float | None = Field(gt=0)
    max_excess_over_var_yen: float | None = Field(gt=0)
    kupiec: KupiecResult
    christoffersen: ChristoffersenResult

    @model_validator(mode="after")
    def validate_episode_diagnostics(self) -> BacktestMethodResult:
        """超過episodeの件数と、付随する診断値の有無を整合させる"""
        diagnostics = (
            self.mean_exceedance_episode_length_intervals,
            self.max_exceedance_episode_length_intervals,
            self.multi_interval_exceedance_share,
            self.mean_excess_over_var_yen,
            self.max_excess_over_var_yen,
        )
        if self.exceedance_episode_count == 0:
            if self.kupiec.exceedances or any(value is not None for value in diagnostics):
                raise ValueError("Episode diagnostics must be absent when there is no exceedance.")
        elif self.kupiec.exceedances < self.exceedance_episode_count or any(
            value is None for value in diagnostics
        ):
            raise ValueError("Episode diagnostics must cover all VaR exceedances.")
        return self


class BacktestConditionResult(StrictModel):
    """1つの市場区分におけるVaR超過率を表す"""

    method: RiskMethod
    confidence_level: float = Field(gt=0.5, lt=1)
    dimension: str
    group: str
    observations: int = Field(gt=0)
    exceedances: int = Field(ge=0)
    observed_rate: float = Field(ge=0, le=1)


class RiskBacktestOverview(StrictModel):
    """固定したローリングVaR結果と条件別診断をまとめる"""

    analysis_id: Literal["risk-backtest-v1"]
    run_id: str
    window: BacktestWindow
    exposure: BacktestExposure
    methods: tuple[BacktestMethodResult, ...]
    conditions: tuple[BacktestConditionResult, ...]

    @model_validator(mode="after")
    def validate_methods(self) -> RiskBacktestOverview:
        """5方式・2水準の結果を重複なく要求する"""
        keys = {(row.method, row.confidence_level) for row in self.methods}
        levels = {0.95, 0.99}
        required = {
            (method, level)
            for method in (
                "historical",
                "season_time_historical",
                "ewma_filtered_historical",
                "variance_covariance",
                "gaussian_monte_carlo",
            )
            for level in levels
        }
        if len(keys) != len(self.methods) or keys != required:
            raise ValueError("Risk backtest must contain the required method-level results.")
        if not self.conditions:
            raise ValueError("Risk backtest condition results must not be empty.")
        return self


class AnalysisPeriod(StrictModel):
    """集計対象となる受渡期間を表す"""

    start: date
    end: date

    @model_validator(mode="after")
    def validate_order(self) -> AnalysisPeriod:
        """受渡期間が逆転した固定結果を拒否する"""
        if self.start > self.end:
            raise ValueError("Analysis period start must not exceed end.")
        return self


class SourceSnapshot(StrictModel):
    """公開値の計算に使ったJEPX入力版を識別する"""

    fiscal_year: int
    filename: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rows: int = Field(gt=0)


class MonthlyMarketPoint(StrictModel):
    """月次の市場概況を描画するための集計値を表す"""

    month: date
    mean_system_price_yen_per_kwh: float = Field(ge=0)
    mean_matched_mwh: float = Field(ge=0)
    any_area_basis_rate: float = Field(ge=0, le=1)


class AreaMarketPoint(StrictModel):
    """エリア別の価格水準とシステム価格差を表す"""

    area: str
    mean_area_price_yen_per_kwh: float = Field(ge=0)
    mean_basis_yen_per_kwh: float
    mean_absolute_basis_yen_per_kwh: float = Field(ge=0)


class MarketOverview(StrictModel):
    """JEPX一日前市場から計算した市場概況を表す"""

    intervals: int = Field(gt=0)
    mean_system_price_yen_per_kwh: float = Field(ge=0)
    min_system_price_yen_per_kwh: float = Field(ge=0)
    max_system_price_yen_per_kwh: float = Field(ge=0)
    mean_matched_mwh: float = Field(ge=0)
    any_area_basis_rate: float = Field(ge=0, le=1)
    monthly: tuple[MonthlyMarketPoint, ...]
    areas: tuple[AreaMarketPoint, ...]

    @model_validator(mode="after")
    def validate_series(self) -> MarketOverview:
        """時系列の順序と9エリアの一意性を固定する"""
        # 月の重複や逆順を許すと、折れ線が実際にはない時間移動を描いてしまう
        months = [point.month for point in self.monthly]
        if not months or months != sorted(months) or len(months) != len(set(months)):
            raise ValueError("Monthly market points must be non-empty, unique, and sorted.")
        # 9エリアの欠落を早期に止め、空欄をゼロとして見せない
        areas = [point.area for point in self.areas]
        if len(areas) != 9 or len(areas) != len(set(areas)):
            raise ValueError("Area market points must contain nine unique areas.")
        return self


class InterconnectorBoundaryPoint(StrictModel):
    """1つの境界における混雑と価格分離の期間集計を表す"""

    interconnector_code: str = Field(pattern=r"^[0-9]{2}$")
    boundary_label: str
    boundary_kind: Literal["interconnector", "fence"]
    analysis_eligible_rows: int = Field(gt=0)
    congestion_classified_rows: int = Field(gt=0)
    capacity_unavailable_rows: int = Field(ge=0)
    congestion_rate: float = Field(ge=0, le=1)
    price_separation_rate: float = Field(ge=0, le=1)
    mean_planned_utilization: float = Field(ge=0, le=1)
    mean_abs_directional_spread_yen_per_kwh: float = Field(ge=0)


class InterconnectorOverview(StrictModel):
    """連系線混雑と境界価格差を比較する固定結果を表す"""

    period: AnalysisPeriod
    market_state_rows: int = Field(gt=0)
    analysis_eligible_rows: int = Field(gt=0)
    ambiguous_boundary_price_rows: int = Field(ge=0)
    congestion_classified_rows: int = Field(gt=0)
    capacity_unavailable_rows: int = Field(ge=0)
    capacity_unavailable_and_price_separated_rows: int = Field(ge=0)
    congestion_threshold: float = Field(gt=0, le=1)
    congested_price_separation_rate: float = Field(ge=0, le=1)
    uncongested_price_separation_rate: float = Field(ge=0, le=1)
    mean_abs_spread_when_congested_yen_per_kwh: float = Field(ge=0)
    mean_abs_spread_when_uncongested_yen_per_kwh: float = Field(ge=0)
    mean_sensitivity_when_congested_yen_per_kwh: float = Field(ge=0)
    mean_sensitivity_when_uncongested_yen_per_kwh: float = Field(ge=0)
    boundaries: tuple[InterconnectorBoundaryPoint, ...]

    @model_validator(mode="after")
    def validate_boundaries(self) -> InterconnectorOverview:
        """13境界の欠落とコード重複を公開前に拒否する"""
        codes = [point.interconnector_code for point in self.boundaries]
        if len(codes) != 13 or len(codes) != len(set(codes)):
            raise ValueError("Interconnector overview must contain 13 unique boundaries.")
        if self.congestion_classified_rows + self.capacity_unavailable_rows > (
            self.analysis_eligible_rows
        ):
            raise ValueError("Interconnector congestion states exceed eligible rows.")
        if self.capacity_unavailable_and_price_separated_rows > self.capacity_unavailable_rows:
            raise ValueError("Separated unavailable rows exceed unavailable rows.")
        if any(
            point.congestion_classified_rows + point.capacity_unavailable_rows
            > point.analysis_eligible_rows
            for point in self.boundaries
        ):
            raise ValueError("Boundary congestion states exceed eligible rows.")
        return self


class RiskEstimate(StrictModel):
    """1つの計測方法と信頼水準に対応する裾リスクを表す"""

    method: Literal["historical", "variance_covariance", "gaussian_monte_carlo"]
    confidence_level: float = Field(gt=0, lt=1)
    var_yen: float
    expected_shortfall_yen: float


class RiskOverview(StrictModel):
    """単位エクスポージャーのリスク計測条件と結果を表す"""

    factor_observations: int = Field(gt=0)
    exposure_name: str
    estimates: tuple[RiskEstimate, ...]

    @model_validator(mode="after")
    def validate_estimates(self) -> RiskOverview:
        """方法と水準の組み合わせが重複しないことを確認する"""
        keys = [(item.method, item.confidence_level) for item in self.estimates]
        if len(keys) != len(set(keys)):
            raise ValueError("Risk estimates must have unique method and level pairs.")
        return self


class Provenance(StrictModel):
    """公開用スナップショットの入力と設定を検証するハッシュを表す"""

    source_snapshots: tuple[SourceSnapshot, ...]
    market_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    monthly_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    area_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    risk_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    risk_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    interconnector_market_state_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    interconnector_boundary_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    interconnector_mapping_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    risk_backtest_result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    risk_backtest_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    forecast_result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    fundamentals_result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    path_risk_result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rolling_forecast_result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rolling_forecast_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class DashboardResult(StrictModel):
    """静的ダッシュボードが表示できる公開済みの固定結果をまとめる"""

    schema_version: Literal[6]
    result_id: str
    executed_on: date
    providers: tuple[Literal["JEPX", "OCCTO", "JMA", "MOF-e-Stat"], ...]
    attribution: str
    period: AnalysisPeriod
    market: MarketOverview
    interconnector: InterconnectorOverview
    risk: RiskOverview
    backtest: RiskBacktestOverview
    forecast: ForecastDashboardOverview
    rolling_forecast: RollingForecastDashboardOverview
    fundamentals: FundamentalsDashboardOverview
    path_risk: PathRiskDashboardOverview
    provenance: Provenance
    limitations: tuple[str, ...]
