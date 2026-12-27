# Gold data model

[日本語](../ja/design/gold-data-model.md) · [Documentation](../README.md)

Updated 2026-10-13

## Purpose and references

This document explains the row grain, logical keys, derivations and join constraints for DuckDB’s Gold layer. Gold contains joins and aggregates shared by multiple studies. Model-specific lags, rolling windows, standardization and training or test splits belong outside Gold.

Every current Gold relation is a `VIEW`. DuckDB enforces no physical primary or foreign keys on these views, so the keys below describe logical row grain. Inspect the transformation SQL for implementation details and the catalogs generated from the databases for column names, types and row counts. Use this document to interpret relationships among views.

- The [core data catalog](../results/data-catalog-v1.en.md#column-definitions) lists core Gold column definitions and row counts.
- The [fundamentals data catalog](../results/fundamentals-data-catalog-v1.en.md#column-definitions) lists extended Gold column definitions and row counts.
- [Medallion architecture](medallion-architecture.md) describes layer responsibilities, builds and publication.
- [`warehouse/`](../../src/jepx_market_analytics/warehouse/) contains the transformation SQL.

## Warehouse configurations

| Warehouse | Gold relations | Role |
| --- | --- | --- |
| Core public warehouse | 6 views | Transform JEPX market and price sensitivity data and OCCTO interconnector observations to common half-hourly and daily grains |
| Fundamentals extension | 6 core plus 4 additional views | Copy the core database and join demand, weather, reported generation and fuel imports |
| Local validation warehouse | 2 outage views and 1 optional supply and demand view | Aggregate outages and individual network operator data separately from the public workflow |

The extension copies the validated core database before adding 4 views. Reusing the 6 existing definitions preserves their names and meaning for a given build.

## Core Gold entity–relationship diagram

Lines represent derivations or analytical joins, with no foreign key declarations in DuckDB. `PK` marks columns in logical keys. `TIMESTAMPTZ` abbreviates `TIMESTAMP WITH TIME ZONE` for display. Consult the catalogs for exact DuckDB types.

```mermaid
erDiagram
  GOLD_AREA_PRICE {
    TIMESTAMPTZ delivery_start PK
    VARCHAR area_id PK
    DATE delivery_date
    SMALLINT slot
    DOUBLE area_price_yen_per_kwh
  }
  GOLD_DAILY_MARKET {
    DATE delivery_date PK
    BIGINT interval_count
    DOUBLE mean_system_price_yen_per_kwh
    DOUBLE mean_matched_mwh
    DOUBLE max_abs_area_basis_yen_per_kwh
  }
  GOLD_PRICE_SENSITIVITY {
    TIMESTAMPTZ delivery_start PK
    DATE delivery_date
    SMALLINT slot
    DOUBLE system_price_difference_yen_per_kwh
    DOUBLE sell_1000_change_yen_per_kwh
    DOUBLE buy_1000_change_yen_per_kwh
  }
  GOLD_DAILY_PRICE_SENSITIVITY {
    DATE delivery_date PK
    BIGINT interval_count
    DOUBLE mean_abs_system_price_difference_yen_per_kwh
    DOUBLE mean_sell_1000_change_yen_per_kwh
    DOUBLE mean_buy_1000_change_yen_per_kwh
  }
  GOLD_INTERCONNECTOR_MARKET_INTERVAL {
    TIMESTAMPTZ market_interval_start PK
    VARCHAR interconnector_code PK
    DATE delivery_date
    BIGINT observation_count
    DOUBLE average_planned_utilization
    DOUBLE maximum_planned_utilization
  }
  GOLD_INTERCONNECTOR_MARKET_STATE {
    TIMESTAMPTZ market_interval_start PK
    VARCHAR interconnector_code PK
    VARCHAR congestion_state
    DOUBLE direction_aligned_price_spread_yen_per_kwh
    BOOLEAN is_analysis_eligible
    DOUBLE max_abs_1000_mw_response_yen_per_kwh
  }

  GOLD_DAILY_MARKET ||--|{ GOLD_AREA_PRICE : "delivery_date"
  GOLD_DAILY_PRICE_SENSITIVITY ||--|{ GOLD_PRICE_SENSITIVITY : "aggregate by delivery_date"
  GOLD_INTERCONNECTOR_MARKET_INTERVAL ||--|| GOLD_INTERCONNECTOR_MARKET_STATE : "time and boundary code"
  GOLD_PRICE_SENSITIVITY o|--o{ GOLD_INTERCONNECTOR_MARKET_STATE : "delivery start"
  GOLD_AREA_PRICE }o--o{ GOLD_INTERCONNECTOR_MARKET_STATE : "Reference mapping of boundary, side and area"
```

`gold.daily_market` aggregates `silver.market_interval` directly. The line to `gold.area_price` represents an analytical match on delivery date. For the many-to-many relationship between `gold.interconnector_market_state` and area prices, resolve sending and receiving sides with `reference.interconnector_boundary_area` before aggregating to a single boundary price.

## Core Gold relations

| Relation | Logical key and row grain | Main fields | Direct inputs |
| --- | --- | --- | --- |
| [`gold.area_price`](../results/data-catalog-v1.en.md#goldarea_price) | `delivery_start`, `area_id` per area and half-hour | Delivery date, interval number, 9 area prices in long format | `silver.market_interval` |
| [`gold.daily_market`](../results/data-catalog-v1.en.md#golddaily_market) | `delivery_date` per delivery day | Count of 48 intervals, system price, cleared volume, maximum area basis | `silver.market_interval` |
| [`gold.price_sensitivity`](../results/data-catalog-v1.en.md#goldprice_sensitivity) | `delivery_start` per half-hour | Current market price minus the sensitivity file’s reference price, hypothetical responses at 500, 1,000 and 5,000 MW, availability time | Market and sensitivity Silver data |
| [`gold.daily_price_sensitivity`](../results/data-catalog-v1.en.md#golddaily_price_sensitivity) | `delivery_date` per delivery day | Daily aggregates of price differences and 1,000 MW responses across 48 intervals | `gold.price_sensitivity` |
| [`gold.interconnector_market_interval`](../results/data-catalog-v1.en.md#goldinterconnector_market_interval) | `market_interval_start`, `interconnector_code` per link and half-hour | Number of 5-minute observations, actual and scheduled flows, available capacity, scheduled and actual utilization | `silver.interconnector_flow_interval` |
| [`gold.interconnector_market_state`](../results/data-catalog-v1.en.md#goldinterconnector_market_state) | `market_interval_start`, `interconnector_code` per analysis boundary and half-hour | Congestion state, direction-adjusted price spread, eligibility, 1,000 MW response | Interconnector, market and sensitivity Gold data, boundary Reference data |

### Core constraints

- `gold.area_price` expands each market interval into 9 areas. Joining only by delivery date can produce up to 432 rows per day. Use `delivery_start` and `area_id` for half-hour analysis.
- Price responses in `gold.price_sensitivity` use the reference price within the same sensitivity file. A separate column records the difference from the current market CSV.
- `gold.interconnector_market_interval` retains rows with fewer than 6 five-minute readings. `observation_count` and field-specific nonmissing counts indicate completeness.
- Scheduled utilization is undefined at zero available capacity. `gold.interconnector_market_state` uses `congestion_state = 'capacity_unavailable'` to distinguish these rows from both congested and uncongested intervals.
- `is_analysis_eligible` requires actual and scheduled flows, capacity and a uniform price on each side of the boundary. Do not silently drop `FALSE` rows.

## Extended Gold entity–relationship diagram

```mermaid
erDiagram
  GOLD_AREA_PRICE {
    TIMESTAMPTZ delivery_start PK
    VARCHAR area_id PK
    DOUBLE area_price_yen_per_kwh
  }
  GOLD_AREA_GENERATION_MIX_INTERVAL {
    TIMESTAMPTZ delivery_start PK
    VARCHAR area_id PK
    DOUBLE gas_mwh
    DOUBLE coal_mwh
    DOUBLE nuclear_mwh
    BIGINT reported_units
    BIGINT missing_units
  }
  GOLD_AREA_FUNDAMENTALS_INTERVAL {
    TIMESTAMPTZ delivery_start PK
    VARCHAR area_id PK
    DATE delivery_date
    SMALLINT slot
    DOUBLE demand_mwh_per_hour
    DOUBLE temperature_c
    DOUBLE solar_radiation_mj_m2
  }
  GOLD_DAILY_AREA_FUNDAMENTALS {
    DATE delivery_date PK
    VARCHAR area_id PK
    DOUBLE mean_price_yen_per_kwh
    DOUBLE mean_demand_mwh_per_hour
    DOUBLE gas_generation_mwh
    BIGINT maximum_missing_units
  }
  GOLD_MONTHLY_FUEL_MARKET {
    DATE month_start PK
    DOUBLE mean_tokyo_price_yen_per_kwh
    DOUBLE coal_import_value_yen_per_mt
    DOUBLE crude_oil_import_value_yen_per_kl
    DOUBLE lng_import_value_yen_per_mt
  }

  GOLD_AREA_PRICE ||--|| GOLD_AREA_FUNDAMENTALS_INTERVAL : "time and area"
  GOLD_AREA_GENERATION_MIX_INTERVAL o|--o| GOLD_AREA_FUNDAMENTALS_INTERVAL : "time and area"
  GOLD_DAILY_AREA_FUNDAMENTALS ||--|{ GOLD_AREA_FUNDAMENTALS_INTERVAL : "aggregate by delivery day and area"
  GOLD_AREA_PRICE }o--|| GOLD_MONTHLY_FUEL_MARKET : "Tokyo prices by calendar month"
```

## Extended Gold relations

| Relation | Logical key and row grain | Main fields | Direct inputs |
| --- | --- | --- | --- |
| [`gold.area_generation_mix_interval`](../results/fundamentals-data-catalog-v1.en.md#goldarea_generation_mix_interval) | `delivery_start`, `area_id` per area and half-hour | Generation by fuel, reporting and missing unit counts, latest update | `silver.unit_generation_interval` |
| [`gold.area_fundamentals_interval`](../results/fundamentals-data-catalog-v1.en.md#goldarea_fundamentals_interval) | `delivery_start`, `area_id` per area and half-hour | Area price, demand, weather, generation by fuel | Gold area prices, Silver demand and weather, Gold generation |
| [`gold.daily_area_fundamentals`](../results/fundamentals-data-catalog-v1.en.md#golddaily_area_fundamentals) | `delivery_date`, `area_id` per area and delivery day | Daily price, demand, weather, generation by fuel, maximum missing unit count | `gold.area_fundamentals_interval` |
| [`gold.monthly_fuel_market`](../results/fundamentals-data-catalog-v1.en.md#goldmonthly_fuel_market) | `month_start` per calendar month | Tokyo prices and national unit import price proxies for coal, crude oil and LNG | Gold area prices, `silver.fuel_import_month` |

### Extension constraints

- `gold.area_fundamentals_interval` left-joins demand, weather and generation to `gold.area_price`. Preserve absent inputs as `NULL` without replacing them with zero.
- Each hourly demand value maps to both half-hours in that hour. `demand_mwh_per_hour` identifies the original hourly quantity.
- Align weather values to market intervals by observation end time.
- Check `reported_units` and `missing_units` before interpreting generation by fuel as a complete area total.
- Fuel prices in `gold.monthly_fuel_market` proxy national CIF import unit values. They do not represent delivered plant prices, energy-adjusted prices or marginal costs.

## Optional local Gold views

[`warehouse/gold.py`](../../src/jepx_market_analytics/warehouse/gold.py) implements these 3 views. Neither public warehouse requires them. Differences in retrieval reproducibility or publication terms keep them outside the public Gold diagrams.

| Relation | Logical key and row grain | Contents |
| --- | --- | --- |
| `gold.latest_unit_outage_event` | `area_id`, `plant_code`, `unit_name`, `outage_start` per latest outage revision | One revision selected by update time and original row order |
| `gold.daily_outage_start` | `outage_start_date`, `outage_type` per start day and outage type | Number of starts and published impact |
| `gold.daily_area_energy` | `area_id`, `delivery_date`, `series` per area, delivery day and series | Demand, generation, wind and solar, peak demand and counts with verified availability times |

## Joining relations

1. For half-hour joins include an area or boundary code in the key along with the timestamp.
2. A daily value repeats for each matching interval or area when joining daily and half-hour data. Account for duplication before aggregating again.
3. `delivery_start` and `market_interval_start` both denote the start of the same half-hour delivery interval. Names reflect their respective domains.
4. Store timestamps as `TIMESTAMP WITH TIME ZONE` and derive `delivery_date` from the Asia/Tokyo delivery day, independently of the process time zone.
5. `NULL` can indicate unpublished or missing data, unknown direction or indeterminate capacity. Consult counts and state fields and distinguish these cases from zero.

## Inspecting the database

Open the target database read-only and run this SQL to check column names and DuckDB types.

```sql
SELECT
    table_name
    , column_name
    , data_type
FROM
    information_schema.columns
WHERE
    table_schema = 'gold'
ORDER BY
    table_name ASC
    , ordinal_position ASC
;
```

Inspect individual relations with commands such as `DESCRIBE gold.area_price;`. Row counts and date ranges vary by snapshot. Use the generated catalog for that version instead of copying them here.
