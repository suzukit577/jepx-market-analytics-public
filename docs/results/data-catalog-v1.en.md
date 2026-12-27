# Public warehouse data catalog

[日本語](data-catalog-v1.md) · [Documentation](../README.md)

This catalog describes a local DuckDB database rebuilt from public JEPX and OCCTO data. Git excludes the database and original data. Counts and dates refer to the build identified below.

- Build `public-market-v1-20261010T120500Z-cb1466e8`
- DuckDB SHA-256 `43298890c460ba75140bd742bb11c0623d2fe6879f87738cfc03d40caa68ead8`
- Logical database fingerprint `ec0cb663527f771f5450a8b58fcf7490bd83b3f5da5be529c862f23fc9c0b4d6`
- Warehouse contract version `1`
- Derived from data published by the Japan Electric Power Exchange (JEPX) and the Organization for Cross-regional Coordination of Transmission Operators, Japan (OCCTO).

See [Medallion architecture](../design/medallion-architecture.md) for layer transformations, quality checks and publication steps.

## Structure

```mermaid
flowchart LR
  B[Bronze: Input versions] --> S[Silver: Validated records]
  R[Reference: Directions, mappings and thresholds] --> G[Gold: Aggregates and joins]
  S --> G
  G --> A[EDA, forecasting and risk analysis]
```

## Relations

| Relation | Type | Row granularity | Rows | Period | Purpose |
| --- | --- | --- | ---: | --- | --- |
| `bronze.source_snapshot` | table | One version of a downloaded file | 27 | — | Track input versions, hashes and retrieval times |
| `silver.market_interval` | table | 30-minute delivery slot | 61,536 | 2023-04-01 to 2026-10-03 | Store validated and typed JEPX prices, bids and cleared volumes |
| `silver.price_sensitivity_interval` | table | 30-minute delivery slot | 61,536 | 2023-04-01 to 2026-10-03 | Store hypothetical system prices for changes in trading volume |
| `silver.interconnector_flow_interval` | table | Interconnector and five-minute interval | 1,687,716 | 2025-04-01 to 2026-10-03 | Store OCCTO flows, remaining capacity and scheduled flows |
| `gold.area_price` | view | Area and 30-minute delivery slot | 553,824 | 2023-04-01 to 2026-10-03 | View prices for nine areas in long format |
| `gold.daily_market` | view | Delivery day | 1,282 | 2023-04-01 to 2026-10-03 | Aggregate daily prices, cleared volumes and maximum area spreads |
| `gold.daily_price_sensitivity` | view | Delivery day | 1,282 | 2023-04-01 to 2026-10-03 | Aggregate daily price sensitivity |
| `gold.price_sensitivity` | view | 30-minute delivery slot | 61,536 | 2023-04-01 to 2026-10-03 | Calculate deviations from the observed system price and sensitivity |
| `reference.interconnector_boundary` | table | Study boundary | 13 | — | Define names and directions for interconnectors and fences |
| `reference.interconnector_boundary_area` | table | Study boundary, side and area | 29 | — | Define the sending and receiving sides of each boundary |
| `gold.interconnector_market_interval` | view | Interconnector and 30-minute delivery slot | 281,286 | 2025-04-01 to 2026-10-03 | Aggregate five-minute flows to market slots |
| `reference.interconnector_market_parameter` | table | Build | 1 | — | Fix congestion and spread thresholds |
| `gold.interconnector_market_state` | view | Study boundary and 30-minute delivery slot | 281,286 | 2025-04-01 to 2026-10-03 | Join congestion, directional spreads and price sensitivity |

## Column definitions

### `bronze.source_snapshot`

| Column | DuckDB type |
| --- | --- |
| `snapshot_id` | `VARCHAR` |
| `provider` | `VARCHAR` |
| `dataset` | `VARCHAR` |
| `period_label` | `VARCHAR` |
| `fiscal_year` | `INTEGER` |
| `filename` | `VARCHAR` |
| `sha256` | `VARCHAR` |
| `byte_count` | `BIGINT` |
| `row_count` | `BIGINT` |
| `source_url` | `VARCHAR` |
| `release_timestamp_status` | `VARCHAR` |
| `downloaded_at` | `TIMESTAMP WITH TIME ZONE` |

### `silver.market_interval`

| Column | DuckDB type |
| --- | --- |
| `delivery_start` | `TIMESTAMP WITH TIME ZONE` |
| `delivery_date` | `DATE` |
| `slot` | `SMALLINT` |
| `sell_bid_mwh` | `DOUBLE` |
| `buy_bid_mwh` | `DOUBLE` |
| `matched_mwh` | `DOUBLE` |
| `system_price_yen_per_kwh` | `DOUBLE` |
| `hokkaido_price_yen_per_kwh` | `DOUBLE` |
| `tohoku_price_yen_per_kwh` | `DOUBLE` |
| `tokyo_price_yen_per_kwh` | `DOUBLE` |
| `chubu_price_yen_per_kwh` | `DOUBLE` |
| `hokuriku_price_yen_per_kwh` | `DOUBLE` |
| `kansai_price_yen_per_kwh` | `DOUBLE` |
| `chugoku_price_yen_per_kwh` | `DOUBLE` |
| `shikoku_price_yen_per_kwh` | `DOUBLE` |
| `kyushu_price_yen_per_kwh` | `DOUBLE` |
| `block_sell_bid_mwh` | `DOUBLE` |
| `block_sell_matched_mwh` | `DOUBLE` |
| `block_buy_bid_mwh` | `DOUBLE` |
| `block_buy_matched_mwh` | `DOUBLE` |
| `available_at` | `TIMESTAMP WITH TIME ZONE` |
| `available_at_assumed` | `TIMESTAMP WITH TIME ZONE` |
| `availability_basis` | `VARCHAR` |
| `source_snapshot_id` | `VARCHAR` |

### `silver.price_sensitivity_interval`

| Column | DuckDB type |
| --- | --- |
| `delivery_start` | `TIMESTAMP WITH TIME ZONE` |
| `delivery_date` | `DATE` |
| `slot` | `SMALLINT` |
| `source_system_price_yen_per_kwh` | `DOUBLE` |
| `sell_500_mw_price_yen_per_kwh` | `DOUBLE` |
| `buy_500_mw_price_yen_per_kwh` | `DOUBLE` |
| `sell_1000_mw_price_yen_per_kwh` | `DOUBLE` |
| `buy_1000_mw_price_yen_per_kwh` | `DOUBLE` |
| `sell_5000_mw_price_yen_per_kwh` | `DOUBLE` |
| `buy_5000_mw_price_yen_per_kwh` | `DOUBLE` |
| `available_at` | `TIMESTAMP WITH TIME ZONE` |
| `available_at_assumed` | `TIMESTAMP WITH TIME ZONE` |
| `availability_basis` | `VARCHAR` |
| `source_snapshot_id` | `VARCHAR` |

### `silver.interconnector_flow_interval`

| Column | DuckDB type |
| --- | --- |
| `interval_start` | `TIMESTAMP WITH TIME ZONE` |
| `market_interval_start` | `TIMESTAMP WITH TIME ZONE` |
| `delivery_date` | `DATE` |
| `five_minute_slot` | `SMALLINT` |
| `interconnector_code` | `VARCHAR` |
| `interconnector_name` | `VARCHAR` |
| `forward_operating_capacity_mw` | `DOUBLE` |
| `reverse_operating_capacity_mw` | `DOUBLE` |
| `forward_wide_area_adjustment_mw` | `DOUBLE` |
| `reverse_wide_area_adjustment_mw` | `DOUBLE` |
| `forward_margin_mw` | `DOUBLE` |
| `reverse_margin_mw` | `DOUBLE` |
| `forward_available_capacity_mw` | `DOUBLE` |
| `reverse_available_capacity_mw` | `DOUBLE` |
| `forward_planned_flow_mw` | `DOUBLE` |
| `reverse_planned_flow_mw` | `DOUBLE` |
| `actual_flow_mw` | `DOUBLE` |
| `forward_capacity_expansion_mw` | `DOUBLE` |
| `reverse_capacity_expansion_mw` | `DOUBLE` |
| `availability_basis` | `VARCHAR` |
| `source_snapshot_id` | `VARCHAR` |

### `gold.area_price`

| Column | DuckDB type |
| --- | --- |
| `delivery_start` | `TIMESTAMP WITH TIME ZONE` |
| `delivery_date` | `DATE` |
| `slot` | `SMALLINT` |
| `area_id` | `VARCHAR` |
| `area_price_yen_per_kwh` | `DOUBLE` |

### `gold.daily_market`

| Column | DuckDB type |
| --- | --- |
| `delivery_date` | `DATE` |
| `interval_count` | `BIGINT` |
| `mean_system_price_yen_per_kwh` | `DOUBLE` |
| `max_system_price_yen_per_kwh` | `DOUBLE` |
| `mean_matched_mwh` | `DOUBLE` |
| `max_abs_area_basis_yen_per_kwh` | `DOUBLE` |

### `gold.daily_price_sensitivity`

| Column | DuckDB type |
| --- | --- |
| `delivery_date` | `DATE` |
| `interval_count` | `BIGINT` |
| `mean_abs_system_price_difference_yen_per_kwh` | `DOUBLE` |
| `max_abs_system_price_difference_yen_per_kwh` | `DOUBLE` |
| `mean_sell_1000_change_yen_per_kwh` | `DOUBLE` |
| `mean_buy_1000_change_yen_per_kwh` | `DOUBLE` |

### `gold.price_sensitivity`

| Column | DuckDB type |
| --- | --- |
| `delivery_start` | `TIMESTAMP WITH TIME ZONE` |
| `delivery_date` | `DATE` |
| `slot` | `SMALLINT` |
| `system_price_yen_per_kwh` | `DOUBLE` |
| `source_system_price_yen_per_kwh` | `DOUBLE` |
| `system_price_difference_yen_per_kwh` | `DOUBLE` |
| `sell_500_change_yen_per_kwh` | `DOUBLE` |
| `buy_500_change_yen_per_kwh` | `DOUBLE` |
| `sell_1000_change_yen_per_kwh` | `DOUBLE` |
| `buy_1000_change_yen_per_kwh` | `DOUBLE` |
| `sell_5000_change_yen_per_kwh` | `DOUBLE` |
| `buy_5000_change_yen_per_kwh` | `DOUBLE` |
| `available_at` | `TIMESTAMP WITH TIME ZONE` |
| `available_at_assumed` | `TIMESTAMP WITH TIME ZONE` |
| `availability_basis` | `VARCHAR` |
| `source_snapshot_id` | `VARCHAR` |

### `reference.interconnector_boundary`

| Column | DuckDB type |
| --- | --- |
| `interconnector_code` | `VARCHAR` |
| `boundary_label` | `VARCHAR` |
| `boundary_kind` | `VARCHAR` |
| `forward_source_area_count` | `SMALLINT` |
| `forward_sink_area_count` | `SMALLINT` |

### `reference.interconnector_boundary_area`

| Column | DuckDB type |
| --- | --- |
| `interconnector_code` | `VARCHAR` |
| `boundary_side` | `VARCHAR` |
| `area_id` | `VARCHAR` |

### `gold.interconnector_market_interval`

| Column | DuckDB type |
| --- | --- |
| `market_interval_start` | `TIMESTAMP WITH TIME ZONE` |
| `delivery_date` | `DATE` |
| `interconnector_code` | `VARCHAR` |
| `interconnector_name` | `VARCHAR` |
| `observation_count` | `BIGINT` |
| `actual_flow_count` | `BIGINT` |
| `planned_flow_count` | `BIGINT` |
| `planned_capacity_count` | `BIGINT` |
| `planned_direction_conflict_count` | `BIGINT` |
| `average_actual_flow_mw` | `DOUBLE` |
| `minimum_actual_flow_mw` | `DOUBLE` |
| `maximum_actual_flow_mw` | `DOUBLE` |
| `average_absolute_flow_mw` | `DOUBLE` |
| `average_planned_flow_mw` | `DOUBLE` |
| `average_absolute_planned_flow_mw` | `DOUBLE` |
| `average_planned_allocatable_capacity_mw` | `DOUBLE` |
| `average_planned_utilization` | `DOUBLE` |
| `maximum_planned_utilization` | `DOUBLE` |
| `average_actual_to_capacity_ratio` | `DOUBLE` |
| `maximum_actual_to_capacity_ratio` | `DOUBLE` |

### `reference.interconnector_market_parameter`

| Column | DuckDB type |
| --- | --- |
| `basis_tolerance_yen_per_kwh` | `DOUBLE` |
| `congestion_threshold` | `DOUBLE` |

### `gold.interconnector_market_state`

| Column | DuckDB type |
| --- | --- |
| `market_interval_start` | `TIMESTAMP WITH TIME ZONE` |
| `delivery_date` | `DATE` |
| `interconnector_code` | `VARCHAR` |
| `interconnector_name` | `VARCHAR` |
| `boundary_label` | `VARCHAR` |
| `boundary_kind` | `VARCHAR` |
| `observation_count` | `BIGINT` |
| `actual_flow_count` | `BIGINT` |
| `planned_flow_count` | `BIGINT` |
| `planned_capacity_count` | `BIGINT` |
| `average_actual_flow_mw` | `DOUBLE` |
| `average_planned_flow_mw` | `DOUBLE` |
| `average_planned_allocatable_capacity_mw` | `DOUBLE` |
| `average_planned_utilization` | `DOUBLE` |
| `maximum_planned_utilization` | `DOUBLE` |
| `average_actual_to_capacity_ratio` | `DOUBLE` |
| `maximum_actual_to_capacity_ratio` | `DOUBLE` |
| `planned_flow_direction` | `VARCHAR` |
| `congestion_state` | `VARCHAR` |
| `boundary_price_homogeneous` | `BOOLEAN` |
| `forward_source_price_yen_per_kwh` | `DOUBLE` |
| `forward_sink_price_yen_per_kwh` | `DOUBLE` |
| `forward_price_spread_yen_per_kwh` | `DOUBLE` |
| `direction_aligned_price_spread_yen_per_kwh` | `DOUBLE` |
| `is_congested` | `BOOLEAN` |
| `is_price_separated` | `BOOLEAN` |
| `is_analysis_eligible` | `BOOLEAN` |
| `system_price_yen_per_kwh` | `DOUBLE` |
| `sell_1000_change_yen_per_kwh` | `DOUBLE` |
| `buy_1000_change_yen_per_kwh` | `DOUBLE` |
| `max_abs_1000_mw_response_yen_per_kwh` | `DOUBLE` |

## Inspecting the data

Run `make db-preview` to open the official DuckDB UI locally. The market database attaches read-only. Notebook metadata goes into a separate database outside Git. See the [run guide](../guides/getting-started.md) for sample SQL.
