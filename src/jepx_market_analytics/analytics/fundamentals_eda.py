"""Describe how Tokyo prices relate to demand, weather, generation and fuel imports."""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb
import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.analytics.fundamentals_eda_config import (
    load_fundamentals_eda_config,
)
from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    write_json,
    write_rows,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CorrelationRow:
    """Represent contemporaneous Pearson correlation between price and one explanatory variable."""

    frequency: str
    price_measure: str
    factor: str
    observation_count: int
    pearson_correlation: float | None
    status: str


@dataclass(frozen=True)
class MonthlyFuelRow:
    """Pair monthly Tokyo prices with national fuel import unit cost proxies."""

    month_start: date
    mean_tokyo_price_yen_per_kwh: float
    max_tokyo_price_yen_per_kwh: float
    coal_import_value_yen_per_mt: float | None
    crude_oil_import_value_yen_per_kl: float | None
    lng_import_value_yen_per_mt: float | None


def _correlation(
    values: NDArray[np.float64], target_index: int, factor_index: int
) -> tuple[int, float | None, str]:
    """Use pairs of finite observations and record series with insufficient data."""
    selected = values[:, (target_index, factor_index)]
    finite = np.all(np.isfinite(selected), axis=1)
    paired_observations = selected[finite]
    # Count complete pairs only. Imputing zero would conflate missing values with observed zeros.
    if len(paired_observations) < 3:
        return len(paired_observations), None, "insufficient_observations"
    if np.std(paired_observations[:, 0]) == 0.0 or np.std(paired_observations[:, 1]) == 0.0:
        return len(paired_observations), None, "constant_series"
    correlation = np.corrcoef(paired_observations[:, 0], paired_observations[:, 1])[0, 1]
    return len(paired_observations), float(correlation), "ok"


def _daily_rows(
    connection: duckdb.DuckDBPyConnection, area: str, start: date, end: date
) -> tuple[list[CorrelationRow], int]:
    """
    Calculate contemporaneous correlations between prices and market drivers from the daily Gold
    view.
    """
    query = """
        SELECT
            mean_price_yen_per_kwh
            , max_price_yen_per_kwh
            , mean_demand_mwh_per_hour
            , mean_temperature_c
            , mean_wind_speed_mps
            , daily_solar_radiation_mj_m2
            , gas_generation_mwh
            , coal_generation_mwh
            , oil_generation_mwh
            , nuclear_generation_mwh
            , hydro_generation_mwh
            , wind_generation_mwh
            , solar_generation_mwh
        FROM
            gold.daily_area_fundamentals
        WHERE
            area_id = ?
            AND delivery_date BETWEEN ? AND ?
        ORDER BY
            delivery_date ASC
        ;
    """
    query_rows = connection.execute(query, (area, start, end)).fetchall()
    values = np.asarray(
        [[np.nan if value is None else value for value in row] for row in query_rows]
    )
    factors = (
        "demand",
        "temperature",
        "wind_speed",
        "solar_radiation",
        "gas_generation",
        "coal_generation",
        "oil_generation",
        "nuclear_generation",
        "hydro_generation",
        "wind_generation",
        "solar_generation",
    )
    rows: list[CorrelationRow] = []
    for target_index, price_measure in ((0, "daily_mean"), (1, "daily_max")):
        for factor_index, factor in enumerate(factors, start=2):
            count, correlation, status = _correlation(values, target_index, factor_index)
            rows.append(CorrelationRow("daily", price_measure, factor, count, correlation, status))
    return rows, len(query_rows)


def _fuel_rows(
    connection: duckdb.DuckDBPyConnection, start: date, end: date
) -> tuple[list[MonthlyFuelRow], list[CorrelationRow]]:
    """Save monthly fuel proxies and correlate them with prices only in available months."""
    query = """
        SELECT
            month_start
            , mean_tokyo_price_yen_per_kwh
            , max_tokyo_price_yen_per_kwh
            , coal_import_value_yen_per_mt
            , crude_oil_import_value_yen_per_kl
            , lng_import_value_yen_per_mt
        FROM
            gold.monthly_fuel_market
        WHERE
            month_start BETWEEN date_trunc('month', ?::DATE) AND date_trunc('month', ?::DATE)
        ORDER BY
            month_start ASC
        ;
    """
    rows = [MonthlyFuelRow(*row) for row in connection.execute(query, (start, end)).fetchall()]
    values = np.asarray(
        [[np.nan if value is None else value for value in asdict(row).values()][1:] for row in rows]
    )
    correlations = []
    for target_index, price_measure in ((0, "monthly_mean"), (1, "monthly_max")):
        for factor_index, factor in enumerate(("coal_import", "crude_oil_import", "lng_import"), 2):
            count, correlation, status = _correlation(values, target_index, factor_index)
            correlations.append(
                CorrelationRow("monthly", price_measure, factor, count, correlation, status)
            )
    return rows, correlations


def run_fundamentals_eda(config_path: Path) -> Path:
    """Use the pinned DuckDB to examine contemporaneous correlations among market drivers."""
    started_at = datetime.now(UTC)
    config = load_fundamentals_eda_config(config_path)
    with duckdb.connect(str(config.database), read_only=True) as connection:
        daily, daily_count = _daily_rows(
            connection, config.target_area, config.delivery_start, config.delivery_end
        )
        monthly, fuel = _fuel_rows(connection, config.delivery_start, config.delivery_end)

    run = begin_artifact_run(
        config.output.run_dir,
        config.analysis_id,
        started_at=started_at,
    )
    run_id = run.run_id
    output = run.output
    provenance = run.capture_provenance(config_path)
    write_rows(output / "daily_correlations.csv", daily)
    write_rows(output / "monthly_fuel.csv", monthly)
    write_rows(output / "fuel_correlations.csv", fuel)
    write_json(
        output / "fundamentals_summary.json",
        {
            "analysis_id": config.analysis_id,
            "database_fingerprint": config.database_fingerprint,
            "target_area": config.target_area,
            "delivery_period": [config.delivery_start, config.delivery_end],
            "daily_observation_count": daily_count,
            "monthly_observation_count": len(monthly),
            "fuel_complete_month_count": min(row.observation_count for row in fuel),
            "interpretation": "descriptive_same_period_association_not_causality",
        },
    )
    run.complete({"analysis_id": config.analysis_id, **provenance})
    logger.info("Saved fundamentals EDA results: run_id=%s", run_id)
    return output
