"""Describe price distributions, seasonality, serial dependence and regional correlations."""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.analytics.eda_config import load_market_eda_config
from jepx_market_analytics.analytics.market_frame import load_daily_market_data
from jepx_market_analytics.analytics.statistics import pearson_autocorrelation
from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    write_json,
    write_rows,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DistributionRow:
    """Summarize location, dispersion and tails with common quantiles."""

    series: str
    observation_count: int
    mean: float
    standard_deviation: float
    minimum: float
    q01: float
    q05: float
    median: float
    q95: float
    q99: float
    maximum: float
    skewness: float


@dataclass(frozen=True)
class SeasonalRow:
    """Describe prices for one month, weekday or time band."""

    dimension: str
    bucket: str
    observation_count: int
    mean_price_yen_per_kwh: float
    median_price_yen_per_kwh: float
    q95_price_yen_per_kwh: float
    spike_rate: float


@dataclass(frozen=True)
class AreaCorrelationRow:
    """Represent the contemporaneous Pearson correlation between two area prices."""

    area_left: str
    area_right: str
    correlation: float


@dataclass(frozen=True)
class ObservedDayPriceRow:
    """Pair area and system prices across the 48 slots of a day before aggregation."""

    delivery_date: date
    slot: int
    target_price_yen_per_kwh: float
    system_price_yen_per_kwh: float


def _distribution(name: str, values: NDArray[np.float64]) -> DistributionRow:
    """Summarize the distribution of a finite univariate series."""
    centered = values - np.mean(values)
    scale = float(np.std(values))
    # Report undefined skewness for a constant series as zero to keep NaN out of public JSON.
    skewness = float(np.mean(np.power(centered / scale, 3))) if scale > 0.0 else 0.0
    quantiles = np.quantile(values, (0.01, 0.05, 0.5, 0.95, 0.99))
    return DistributionRow(
        series=name,
        observation_count=len(values),
        mean=float(np.mean(values)),
        standard_deviation=scale,
        minimum=float(np.min(values)),
        q01=float(quantiles[0]),
        q05=float(quantiles[1]),
        median=float(quantiles[2]),
        q95=float(quantiles[3]),
        q99=float(quantiles[4]),
        maximum=float(np.max(values)),
        skewness=skewness,
    )


def _seasonal_row(
    dimension: str,
    bucket: str,
    values: NDArray[np.float64],
    spike_threshold: float,
) -> SeasonalRow:
    """Compute central tendency, the upper tail and the spike rate within a group."""
    flattened = values.reshape(-1)
    return SeasonalRow(
        dimension=dimension,
        bucket=bucket,
        observation_count=len(flattened),
        mean_price_yen_per_kwh=float(np.mean(flattened)),
        median_price_yen_per_kwh=float(np.median(flattened)),
        q95_price_yen_per_kwh=float(np.quantile(flattened, 0.95)),
        spike_rate=float(np.mean(flattened >= spike_threshold)),
    )


def _seasonal_rows(
    dates: tuple[date, ...],
    prices: NDArray[np.float64],
    spike_threshold: float,
) -> list[SeasonalRow]:
    """Compare the same metrics by month, ISO weekday and six-hour band."""
    rows: list[SeasonalRow] = []
    months = np.asarray([current.month for current in dates])
    weekdays = np.asarray([current.isoweekday() for current in dates])
    for month in range(1, 13):
        rows.append(
            _seasonal_row("month", f"{month:02d}", prices[months == month], spike_threshold)
        )
    for weekday in range(1, 8):
        rows.append(
            _seasonal_row(
                "iso_weekday",
                str(weekday),
                prices[weekdays == weekday],
                spike_threshold,
            )
        )
    for block_start in range(0, 24, 6):
        start_slot = block_start * 2
        block = prices[:, start_slot : start_slot + 12]
        rows.append(
            _seasonal_row(
                "time_block_jst",
                f"{block_start:02d}-{block_start + 6:02d}",
                block.reshape(-1),
                spike_threshold,
            )
        )
    return rows


def _seasonal_residual(prices: NDArray[np.float64]) -> NDArray[np.float64]:
    """Subtract each slot's full-period mean for a simple seasonal adjustment."""
    return (prices - np.mean(prices, axis=0, keepdims=True)).reshape(-1)


def _episode_lengths(mask: NDArray[np.bool_]) -> list[int]:
    """Return the length of each contiguous run of true spike indicators."""
    lengths: list[int] = []
    current = 0
    for selected in mask:
        if selected:
            current += 1
        elif current:
            lengths.append(current)
            current = 0
    if current:
        lengths.append(current)
    return lengths


def _area_correlations(area_prices: dict[str, NDArray[np.float64]]) -> list[AreaCorrelationRow]:
    """Return the upper triangle of the nine-area correlation matrix without duplicates."""
    rows: list[AreaCorrelationRow] = []
    for left_index, left in enumerate(AREA_IDS):
        for right in AREA_IDS[left_index + 1 :]:
            rows.append(
                AreaCorrelationRow(
                    area_left=left,
                    area_right=right,
                    correlation=float(
                        np.corrcoef(area_prices[left].reshape(-1), area_prices[right].reshape(-1))[
                            0, 1
                        ]
                    ),
                )
            )
    return rows


def _observed_day_rows(
    delivery_date: date,
    target_prices: NDArray[np.float64],
    system_prices: NDArray[np.float64],
) -> list[ObservedDayPriceRow]:
    """Format both series for the same delivery day with all 48 slots present."""
    if target_prices.shape != (48,) or system_prices.shape != (48,):
        raise ValueError("Observed-day prices must contain exactly 48 intervals.")
    if not np.isfinite(target_prices).all() or not np.isfinite(system_prices).all():
        raise ValueError("Observed-day prices must be finite.")
    return [
        ObservedDayPriceRow(
            delivery_date=delivery_date,
            slot=slot,
            target_price_yen_per_kwh=float(target_prices[slot - 1]),
            system_price_yen_per_kwh=float(system_prices[slot - 1]),
        )
        for slot in range(1, 49)
    ]


def run_market_eda(config_path: Path) -> Path:
    """
    Save distribution, seasonality and dependence results from the pinned public DuckDB in one run.
    """
    started_at = datetime.now(UTC)
    config = load_market_eda_config(config_path)
    markets = {
        area: load_daily_market_data(
            config.database,
            area,
            config.delivery_start,
            config.delivery_end,
        )
        for area in AREA_IDS
    }
    target = markets[config.target_area]
    prices = target.target_price
    flat_prices = prices.reshape(-1)
    flat_system = target.system_price.reshape(-1)
    flat_basis = target.area_basis.reshape(-1)
    flat_volume = target.matched_mwh.reshape(-1)
    # Use the top 1% over the period so changes in pricing rules do not distort a fixed monetary
    # threshold.
    spike_threshold = float(np.quantile(flat_prices, 0.99))
    spike_lengths = _episode_lengths(flat_prices >= spike_threshold)
    residual = _seasonal_residual(prices)

    distribution_rows = [
        _distribution("target_price_yen_per_kwh", flat_prices),
        _distribution("system_price_yen_per_kwh", flat_system),
        _distribution("area_basis_yen_per_kwh", flat_basis),
        _distribution("matched_mwh", flat_volume),
    ]
    seasonal_rows = _seasonal_rows(target.dates, prices, spike_threshold)
    correlation_rows = _area_correlations(
        {area: market.target_price for area, market in markets.items()}
    )
    # Show actual half-hour observations on the cutoff date alongside monthly aggregates.
    observed_day_rows = _observed_day_rows(
        target.dates[-1],
        target.target_price[-1],
        target.system_price[-1],
    )

    # Start the run after computation so invalid inputs leave no incomplete runs.
    run = begin_artifact_run(
        config.output.run_dir,
        config.analysis_id,
        started_at=started_at,
    )
    run_id = run.run_id
    output = run.output
    provenance = run.capture_provenance(config_path)
    write_rows(output / "distribution.csv", distribution_rows)
    write_rows(output / "seasonality.csv", seasonal_rows)
    write_rows(output / "area_correlation.csv", correlation_rows)
    write_rows(output / "observed_day_price.csv", observed_day_rows)
    write_json(
        output / "eda_summary.json",
        {
            "analysis_id": config.analysis_id,
            "database_fingerprint": config.database_fingerprint,
            "target_area": config.target_area,
            "delivery_period": [target.dates[0], target.dates[-1]],
            "day_count": len(target.dates),
            "interval_count": int(flat_prices.size),
            "spike_threshold_yen_per_kwh": spike_threshold,
            "spike_interval_count": int(np.sum(flat_prices >= spike_threshold)),
            "spike_episode_count": len(spike_lengths),
            "maximum_spike_episode_intervals": max(spike_lengths),
            "autocorrelation": {
                "raw_lag_1_interval": pearson_autocorrelation(flat_prices, 1),
                "raw_lag_1_day": pearson_autocorrelation(flat_prices, 48),
                "raw_lag_1_week": pearson_autocorrelation(flat_prices, 336),
                "slot_adjusted_lag_1_interval": pearson_autocorrelation(residual, 1),
                "slot_adjusted_lag_1_day": pearson_autocorrelation(residual, 48),
                "slot_adjusted_lag_1_week": pearson_autocorrelation(residual, 336),
            },
            "distribution": [asdict(row) for row in distribution_rows],
            "observed_day_price": {
                "selection_rule": "analysis_period_last_complete_day",
                "rows": [asdict(row) for row in observed_day_rows],
            },
        },
    )
    run.complete({"analysis_id": config.analysis_id, **provenance})
    logger.info("Saved market EDA results: run_id=%s", run_id)
    return output
