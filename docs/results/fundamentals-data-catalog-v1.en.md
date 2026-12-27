# Public fundamentals data catalog

[日本語](fundamentals-data-catalog-v1.md) · [Documentation](../README.md)

This local DuckDB database extends the public JEPX market database with OCCTO demand and unit generation, JMA observations and Ministry of Finance trade statistics. Git excludes the database and raw records.

- DuckDB SHA-256 `a1a0304e8b449aed471e402c68c423129db83f5201c055c081ac637d074b4e14`
- Logical database fingerprint `d09c18c3b39242c9da725bbdc4a565f14338a4c35e1de5a600bc16919f9a5cfe`
- Derived from public JEPX and OCCTO data, observations from the Japan Meteorological Agency (https://www.data.jma.go.jp/risk/obsdl/) and Ministry of Finance Trade Statistics retrieved through the government statistics portal e-Stat (https://www.e-stat.go.jp/).

## Relations

| Relation | Type | Row granularity | Rows | Period | Purpose |
| --- | --- | --- | ---: | --- | --- |
| `silver.area_demand_hour` | table | Area and hour | 21,984 | 2024-04-01 00:00:00+09 to 2026-10-03 23:00:00+09 | OCCTO observed demand |
| `silver.unit_generation_interval` | table | Unit and 30-minute slot | 5,918,304 | 2024-04-01 00:00:00+09 to 2026-10-03 23:30:00+09 | OCCTO observed generation |
| `silver.weather_observation_hour` | table | Station and hour | 21,984 | 2024-04-01 01:00:00+09 to 2026-10-04 00:00:00+09 | JMA observations |
| `silver.fuel_import_month` | table | Fuel and calendar month | 96 | 2024-01-01 to 2026-08-01 | National import volumes, values and unit prices |
| `gold.area_generation_mix_interval` | view | Area and 30-minute slot | 43,968 | 2024-04-01 00:00:00+09 to 2026-10-03 23:30:00+09 | Published generation by fuel |
| `gold.area_fundamentals_interval` | view | Area and 30-minute slot | 553,824 | 2023-04-01 00:00:00+09 to 2026-10-03 23:30:00+09 | Prices, demand, weather and generation |
| `gold.daily_area_fundamentals` | view | Area and delivery day | 11,538 | 2023-04-01 to 2026-10-03 | Daily market fundamentals |
| `gold.monthly_fuel_market` | view | Calendar month | 43 | 2023-04-01 to 2026-10-01 | Tokyo prices and national fuel import unit costs |

## Column definitions

### `silver.area_demand_hour`

| Column | DuckDB type |
| --- | --- |
| `delivery_start` | `TIMESTAMP WITH TIME ZONE` |
| `delivery_end` | `TIMESTAMP WITH TIME ZONE` |
| `area_id` | `VARCHAR` |
| `demand_mwh` | `DOUBLE` |
| `downloaded_at` | `TIMESTAMP WITH TIME ZONE` |
| `source_snapshot_id` | `VARCHAR` |

### `silver.unit_generation_interval`

| Column | DuckDB type |
| --- | --- |
| `delivery_start` | `TIMESTAMP WITH TIME ZONE` |
| `delivery_end` | `TIMESTAMP WITH TIME ZONE` |
| `slot` | `SMALLINT` |
| `plant_code` | `VARCHAR` |
| `area_name` | `VARCHAR` |
| `plant_name` | `VARCHAR` |
| `unit_name` | `VARCHAR` |
| `fuel_type` | `VARCHAR` |
| `generation_mwh` | `DOUBLE` |
| `source_updated_at` | `TIMESTAMP WITH TIME ZONE` |
| `downloaded_at` | `TIMESTAMP WITH TIME ZONE` |
| `source_snapshot_id` | `VARCHAR` |

### `silver.weather_observation_hour`

| Column | DuckDB type |
| --- | --- |
| `observed_at` | `TIMESTAMP WITH TIME ZONE` |
| `station_id` | `VARCHAR` |
| `area_id` | `VARCHAR` |
| `temperature_c` | `DOUBLE` |
| `wind_speed_mps` | `DOUBLE` |
| `sunshine_hours` | `DOUBLE` |
| `solar_radiation_mj_m2` | `DOUBLE` |
| `temperature_quality` | `SMALLINT` |
| `wind_speed_quality` | `SMALLINT` |
| `sunshine_quality` | `SMALLINT` |
| `solar_radiation_quality` | `SMALLINT` |
| `downloaded_at` | `TIMESTAMP WITH TIME ZONE` |
| `source_snapshot_id` | `VARCHAR` |

### `silver.fuel_import_month`

| Column | DuckDB type |
| --- | --- |
| `month_start` | `DATE` |
| `commodity_code` | `VARCHAR` |
| `fuel_id` | `VARCHAR` |
| `quantity_unit` | `VARCHAR` |
| `quantity` | `DOUBLE` |
| `value_jpy` | `DOUBLE` |
| `unit_value_jpy_per_unit` | `DOUBLE` |
| `downloaded_at` | `TIMESTAMP WITH TIME ZONE` |
| `source_snapshot_id` | `VARCHAR` |

### `gold.area_generation_mix_interval`

| Column | DuckDB type |
| --- | --- |
| `delivery_start` | `TIMESTAMP WITH TIME ZONE` |
| `area_id` | `VARCHAR` |
| `nuclear_mwh` | `DOUBLE` |
| `hydro_mwh` | `DOUBLE` |
| `coal_mwh` | `DOUBLE` |
| `gas_mwh` | `DOUBLE` |
| `oil_mwh` | `DOUBLE` |
| `geothermal_mwh` | `DOUBLE` |
| `wind_mwh` | `DOUBLE` |
| `solar_mwh` | `DOUBLE` |
| `other_mwh` | `DOUBLE` |
| `reported_units` | `BIGINT` |
| `missing_units` | `BIGINT` |
| `latest_source_update` | `TIMESTAMP WITH TIME ZONE` |

### `gold.area_fundamentals_interval`

| Column | DuckDB type |
| --- | --- |
| `delivery_start` | `TIMESTAMP WITH TIME ZONE` |
| `delivery_date` | `DATE` |
| `slot` | `SMALLINT` |
| `area_id` | `VARCHAR` |
| `area_price_yen_per_kwh` | `DOUBLE` |
| `demand_mwh_per_hour` | `DOUBLE` |
| `temperature_c` | `DOUBLE` |
| `wind_speed_mps` | `DOUBLE` |
| `sunshine_hours` | `DOUBLE` |
| `solar_radiation_mj_m2` | `DOUBLE` |
| `nuclear_mwh` | `DOUBLE` |
| `hydro_mwh` | `DOUBLE` |
| `coal_mwh` | `DOUBLE` |
| `gas_mwh` | `DOUBLE` |
| `oil_mwh` | `DOUBLE` |
| `geothermal_mwh` | `DOUBLE` |
| `wind_mwh` | `DOUBLE` |
| `solar_mwh` | `DOUBLE` |
| `other_mwh` | `DOUBLE` |
| `reported_units` | `BIGINT` |
| `missing_units` | `BIGINT` |

### `gold.daily_area_fundamentals`

| Column | DuckDB type |
| --- | --- |
| `delivery_date` | `DATE` |
| `area_id` | `VARCHAR` |
| `mean_price_yen_per_kwh` | `DOUBLE` |
| `max_price_yen_per_kwh` | `DOUBLE` |
| `mean_demand_mwh_per_hour` | `DOUBLE` |
| `mean_temperature_c` | `DOUBLE` |
| `max_temperature_c` | `DOUBLE` |
| `mean_wind_speed_mps` | `DOUBLE` |
| `daily_solar_radiation_mj_m2` | `DOUBLE` |
| `gas_generation_mwh` | `DOUBLE` |
| `coal_generation_mwh` | `DOUBLE` |
| `oil_generation_mwh` | `DOUBLE` |
| `nuclear_generation_mwh` | `DOUBLE` |
| `hydro_generation_mwh` | `DOUBLE` |
| `wind_generation_mwh` | `DOUBLE` |
| `solar_generation_mwh` | `DOUBLE` |
| `maximum_missing_units` | `BIGINT` |

### `gold.monthly_fuel_market`

| Column | DuckDB type |
| --- | --- |
| `month_start` | `DATE` |
| `mean_tokyo_price_yen_per_kwh` | `DOUBLE` |
| `max_tokyo_price_yen_per_kwh` | `DOUBLE` |
| `coal_import_value_yen_per_mt` | `DOUBLE` |
| `crude_oil_import_value_yen_per_kl` | `DOUBLE` |
| `lng_import_value_yen_per_mt` | `DOUBLE` |

## Interpreting the catalog

Silver holds validated public observations. Gold exposes joins and aggregates shared across analyses. A blank generation value differs from a zero denoting a shutdown. Fuel import unit cost is a monthly proxy calculated by dividing national CIF import value by volume. See [Medallion architecture](../design/medallion-architecture.md) for transformations between layers.
