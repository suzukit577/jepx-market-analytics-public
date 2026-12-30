"""Combine public market data and fundamentals into analytical Gold views."""

from __future__ import annotations

from pathlib import Path

import duckdb


def create_fundamentals_views(database: Path) -> None:
    """Create a reusable half-hourly view of generation by fuel, markets, demand and weather."""
    query_generation = """
        CREATE VIEW gold.area_generation_mix_interval AS
        SELECT
            generation.delivery_start
            , CASE generation.area_name
                WHEN '北海道' THEN 'hokkaido'
                WHEN '東北' THEN 'tohoku'
                WHEN '東京' THEN 'tokyo'
                WHEN '中部' THEN 'chubu'
                WHEN '北陸' THEN 'hokuriku'
                WHEN '関西' THEN 'kansai'
                WHEN '中国' THEN 'chugoku'
                WHEN '四国' THEN 'shikoku'
                WHEN '九州' THEN 'kyushu'
                WHEN '沖縄' THEN 'okinawa'
            END AS area_id
            , sum(generation.generation_mwh) FILTER (
                WHERE generation.fuel_type LIKE '%原子力%'
            ) AS nuclear_mwh
            , sum(generation.generation_mwh) FILTER (
                WHERE generation.fuel_type LIKE '%水力%'
            ) AS hydro_mwh
            , sum(generation.generation_mwh) FILTER (
                WHERE generation.fuel_type LIKE '%石炭%'
            ) AS coal_mwh
            , sum(generation.generation_mwh) FILTER (
                WHERE generation.fuel_type LIKE '%ガス%'
            ) AS gas_mwh
            , sum(generation.generation_mwh) FILTER (
                WHERE generation.fuel_type LIKE '%石油%'
            ) AS oil_mwh
            , sum(generation.generation_mwh) FILTER (
                WHERE generation.fuel_type LIKE '%地熱%'
            ) AS geothermal_mwh
            , sum(generation.generation_mwh) FILTER (
                WHERE generation.fuel_type LIKE '%風力%'
            ) AS wind_mwh
            , sum(generation.generation_mwh) FILTER (
                WHERE generation.fuel_type LIKE '%太陽光%'
            ) AS solar_mwh
            , sum(generation.generation_mwh) FILTER (
                WHERE generation.fuel_type LIKE '%その他%'
            ) AS other_mwh
            , count(*) FILTER (WHERE generation.generation_mwh IS NOT NULL) AS reported_units
            , count(*) FILTER (WHERE generation.generation_mwh IS NULL) AS missing_units
            , max(generation.source_updated_at) AS latest_source_update
        FROM
            silver.unit_generation_interval AS generation
        GROUP BY
            generation.delivery_start
            , area_id
        ;
    """
    query_interval = """
        CREATE VIEW gold.area_fundamentals_interval AS
        SELECT
            area.delivery_start
            , market.delivery_date
            , market.slot
            , area.area_id
            , area.area_price_yen_per_kwh
            , demand.demand_mwh AS demand_mwh_per_hour
            , weather.temperature_c
            , weather.wind_speed_mps
            , weather.sunshine_hours
            , weather.solar_radiation_mj_m2
            , generation.nuclear_mwh
            , generation.hydro_mwh
            , generation.coal_mwh
            , generation.gas_mwh
            , generation.oil_mwh
            , generation.geothermal_mwh
            , generation.wind_mwh
            , generation.solar_mwh
            , generation.other_mwh
            , generation.reported_units
            , generation.missing_units
        FROM
            gold.area_price AS area
        INNER JOIN silver.market_interval AS market
            ON area.delivery_start = market.delivery_start
        LEFT JOIN silver.area_demand_hour AS demand
            ON date_trunc('hour', area.delivery_start) = demand.delivery_start
            AND area.area_id = demand.area_id
        LEFT JOIN silver.weather_observation_hour AS weather
            ON date_trunc('hour', area.delivery_start) + INTERVAL 1 HOUR = weather.observed_at
            AND area.area_id = weather.area_id
        LEFT JOIN gold.area_generation_mix_interval AS generation
            ON area.delivery_start = generation.delivery_start
            AND area.area_id = generation.area_id
        ;
    """
    query_monthly_fuel = """
        CREATE VIEW gold.monthly_fuel_market AS
        WITH monthly_market AS (
            SELECT
                date_trunc('month', market.delivery_date)::DATE AS month_start
                , avg(area.area_price_yen_per_kwh) AS mean_tokyo_price_yen_per_kwh
                , max(area.area_price_yen_per_kwh) AS max_tokyo_price_yen_per_kwh
            FROM
                silver.market_interval AS market
            INNER JOIN gold.area_price AS area
                ON market.delivery_start = area.delivery_start
                AND area.area_id = 'tokyo'
            GROUP BY
                month_start
        )
        , fuel AS (
            SELECT
                month_start
                , max(unit_value_jpy_per_unit) FILTER (WHERE fuel_id = 'coal')
                    AS coal_import_value_yen_per_mt
                , max(unit_value_jpy_per_unit) FILTER (WHERE fuel_id = 'crude_oil')
                    AS crude_oil_import_value_yen_per_kl
                , max(unit_value_jpy_per_unit) FILTER (WHERE fuel_id = 'lng')
                    AS lng_import_value_yen_per_mt
            FROM
                silver.fuel_import_month
            GROUP BY
                month_start
        )
        SELECT
            market.month_start
            , market.mean_tokyo_price_yen_per_kwh
            , market.max_tokyo_price_yen_per_kwh
            , fuel.coal_import_value_yen_per_mt
            , fuel.crude_oil_import_value_yen_per_kl
            , fuel.lng_import_value_yen_per_mt
        FROM
            monthly_market AS market
        LEFT JOIN fuel
            ON market.month_start = fuel.month_start
        ORDER BY
            market.month_start ASC
        ;
    """
    query_daily = """
        CREATE VIEW gold.daily_area_fundamentals AS
        SELECT
            delivery_date
            , area_id
            , avg(area_price_yen_per_kwh) AS mean_price_yen_per_kwh
            , max(area_price_yen_per_kwh) AS max_price_yen_per_kwh
            , avg(demand_mwh_per_hour) AS mean_demand_mwh_per_hour
            , avg(temperature_c) AS mean_temperature_c
            , max(temperature_c) AS max_temperature_c
            , avg(wind_speed_mps) AS mean_wind_speed_mps
            , sum(solar_radiation_mj_m2) / 2.0 AS daily_solar_radiation_mj_m2
            , sum(gas_mwh) AS gas_generation_mwh
            , sum(coal_mwh) AS coal_generation_mwh
            , sum(oil_mwh) AS oil_generation_mwh
            , sum(nuclear_mwh) AS nuclear_generation_mwh
            , sum(hydro_mwh) AS hydro_generation_mwh
            , sum(wind_mwh) AS wind_generation_mwh
            , sum(solar_mwh) AS solar_generation_mwh
            , max(missing_units) AS maximum_missing_units
        FROM
            gold.area_fundamentals_interval
        GROUP BY
            delivery_date
            , area_id
        ;
    """
    with duckdb.connect(str(database)) as connection:
        connection.execute(query_generation)
        connection.execute(query_interval)
        connection.execute(query_daily)
        connection.execute(query_monthly_fuel)
