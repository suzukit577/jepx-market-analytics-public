# 公開ウェアハウス・データカタログ

[English](data-catalog-v1.en.md) · [文書一覧](../ja/index.md)

このページは、JEPXとOCCTOの公開データからローカルに再構築するDuckDBの構造を示す。データベース本体と元データはGit管理に含めない。件数と期間は固定した構築版から生成している。

- 構築版：`public-market-v1-20261010T120500Z-cb1466e8`
- DuckDB SHA-256：`43298890c460ba75140bd742bb11c0623d2fe6879f87738cfc03d40caa68ead8`
- DB論理フィンガープリント：`ec0cb663527f771f5450a8b58fcf7490bd83b3f5da5be529c862f23fc9c0b4d6`
- Warehouse contract version：`1`
- 出典：日本卸電力取引所（JEPX）および電力広域的運営推進機関（OCCTO）の公表データを加工して作成

層間の変換、品質検査、公開手順は[メダリオンアーキテクチャ](../ja/design/medallion-architecture.md)で確認できる。

## 全体構造

```mermaid
flowchart LR
  B[Bronze: 入力版台帳] --> S[Silver: 検査済み明細]
  R[Reference: 方向・対応・閾値] --> G[Gold: 分析用集計・結合]
  S --> G
  G --> A[EDA・予測・リスク分析]
```

## Relation一覧

| Relation | 種別 | 1行の粒度 | 行数 | 対象期間 | 用途 |
| --- | --- | --- | ---: | --- | --- |
| `bronze.source_snapshot` | table | 取得ファイル1版 | 27 | — | 入力版、ハッシュ、取得時刻を追跡する |
| `silver.market_interval` | table | 受渡30分コマ | 61,536 | 2023-04-01〜2026-10-03 | JEPX価格、入札量、約定量を検査済みの型で保持する |
| `silver.price_sensitivity_interval` | table | 受渡30分コマ | 61,536 | 2023-04-01〜2026-10-03 | 売買量変化に対する仮想システムプライスを保持する |
| `silver.interconnector_flow_interval` | table | 連系線・5分値 | 1,687,716 | 2025-04-01〜2026-10-03 | OCCTOの潮流、空容量、計画潮流を保持する |
| `gold.area_price` | view | エリア・受渡30分コマ | 553,824 | 2023-04-01〜2026-10-03 | 9エリア価格をlong形式で参照する |
| `gold.daily_market` | view | 受渡日 | 1,282 | 2023-04-01〜2026-10-03 | 価格、約定量、最大エリア差を日次集計する |
| `gold.daily_price_sensitivity` | view | 受渡日 | 1,282 | 2023-04-01〜2026-10-03 | 価格感応度を日次集計する |
| `gold.price_sensitivity` | view | 受渡30分コマ | 61,536 | 2023-04-01〜2026-10-03 | 実績システム価格との差と感応度を計算する |
| `reference.interconnector_boundary` | table | 分析境界 | 13 | — | 連系線またはフェンスの向きと名称を定義する |
| `reference.interconnector_boundary_area` | table | 分析境界・側・エリア | 29 | — | 境界の送電側と受電側を定義する |
| `gold.interconnector_market_interval` | view | 連系線・受渡30分コマ | 281,286 | 2025-04-01〜2026-10-03 | 5分潮流を市場コマへ集約する |
| `reference.interconnector_market_parameter` | table | 構築版 | 1 | — | 混雑と価格差の判定閾値を固定する |
| `gold.interconnector_market_state` | view | 分析境界・受渡30分コマ | 281,286 | 2025-04-01〜2026-10-03 | 混雑、方向別価格差、価格感応度を結合する |

## 列定義

### `bronze.source_snapshot`

| 列 | DuckDB型 |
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

| 列 | DuckDB型 |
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

| 列 | DuckDB型 |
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

| 列 | DuckDB型 |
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

| 列 | DuckDB型 |
| --- | --- |
| `delivery_start` | `TIMESTAMP WITH TIME ZONE` |
| `delivery_date` | `DATE` |
| `slot` | `SMALLINT` |
| `area_id` | `VARCHAR` |
| `area_price_yen_per_kwh` | `DOUBLE` |

### `gold.daily_market`

| 列 | DuckDB型 |
| --- | --- |
| `delivery_date` | `DATE` |
| `interval_count` | `BIGINT` |
| `mean_system_price_yen_per_kwh` | `DOUBLE` |
| `max_system_price_yen_per_kwh` | `DOUBLE` |
| `mean_matched_mwh` | `DOUBLE` |
| `max_abs_area_basis_yen_per_kwh` | `DOUBLE` |

### `gold.daily_price_sensitivity`

| 列 | DuckDB型 |
| --- | --- |
| `delivery_date` | `DATE` |
| `interval_count` | `BIGINT` |
| `mean_abs_system_price_difference_yen_per_kwh` | `DOUBLE` |
| `max_abs_system_price_difference_yen_per_kwh` | `DOUBLE` |
| `mean_sell_1000_change_yen_per_kwh` | `DOUBLE` |
| `mean_buy_1000_change_yen_per_kwh` | `DOUBLE` |

### `gold.price_sensitivity`

| 列 | DuckDB型 |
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

| 列 | DuckDB型 |
| --- | --- |
| `interconnector_code` | `VARCHAR` |
| `boundary_label` | `VARCHAR` |
| `boundary_kind` | `VARCHAR` |
| `forward_source_area_count` | `SMALLINT` |
| `forward_sink_area_count` | `SMALLINT` |

### `reference.interconnector_boundary_area`

| 列 | DuckDB型 |
| --- | --- |
| `interconnector_code` | `VARCHAR` |
| `boundary_side` | `VARCHAR` |
| `area_id` | `VARCHAR` |

### `gold.interconnector_market_interval`

| 列 | DuckDB型 |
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

| 列 | DuckDB型 |
| --- | --- |
| `basis_tolerance_yen_per_kwh` | `DOUBLE` |
| `congestion_threshold` | `DOUBLE` |

### `gold.interconnector_market_state`

| 列 | DuckDB型 |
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

## 参照方法

ローカルでは `make db-preview` で公式DuckDB UIを起動する。市場DBは読み取り専用で接続し、UIのノートブック情報はGit管理外の別DBへ保存する。代表的なSQLは[実行ガイド](../ja/guides/getting-started.md)に記載している。
