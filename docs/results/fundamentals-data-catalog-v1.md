# 公開ファンダメンタルズ・データカタログ

[English](fundamentals-data-catalog-v1.en.md) · [文書一覧](../ja/index.md)

JEPX公開市場DBへ、OCCTO需要・ユニット別発電、気象庁観測、財務省貿易統計を追加したローカルDuckDBの構造を示す。DB本体とRaw明細はGit管理へ含めない。

- DuckDB SHA-256：`a1a0304e8b449aed471e402c68c423129db83f5201c055c081ac637d074b4e14`
- DB論理フィンガープリント：`d09c18c3b39242c9da725bbdc4a565f14338a4c35e1de5a600bc16919f9a5cfe`
- 出典：JEPX・OCCTOの公表データ、気象庁ホームページ（https://www.data.jma.go.jp/risk/obsdl/）の観測データ、「貿易統計」（財務省）を加工して作成。貿易統計の取得経路：政府統計の総合窓口(e-Stat)（https://www.e-stat.go.jp/）

## Relation一覧

| Relation | 種別 | 1行の粒度 | 行数 | 対象期間 | 用途 |
| --- | --- | --- | ---: | --- | --- |
| `silver.area_demand_hour` | table | エリア・1時間 | 21,984 | 2024-04-01 00:00:00+09〜2026-10-03 23:00:00+09 | OCCTO需要実績 |
| `silver.unit_generation_interval` | table | ユニット・30分 | 5,918,304 | 2024-04-01 00:00:00+09〜2026-10-03 23:30:00+09 | OCCTO発電実績 |
| `silver.weather_observation_hour` | table | 観測地点・1時間 | 21,984 | 2024-04-01 01:00:00+09〜2026-10-04 00:00:00+09 | 気象庁観測値 |
| `silver.fuel_import_month` | table | 燃料・暦月 | 96 | 2024-01-01〜2026-08-01 | 全国輸入数量・金額・単価 |
| `gold.area_generation_mix_interval` | view | エリア・30分 | 43,968 | 2024-04-01 00:00:00+09〜2026-10-03 23:30:00+09 | 燃種別の公開発電量 |
| `gold.area_fundamentals_interval` | view | エリア・30分 | 553,824 | 2023-04-01 00:00:00+09〜2026-10-03 23:30:00+09 | 価格・需要・気象・発電 |
| `gold.daily_area_fundamentals` | view | エリア・受渡日 | 11,538 | 2023-04-01〜2026-10-03 | 市場要因の日次集計 |
| `gold.monthly_fuel_market` | view | 暦月 | 43 | 2023-04-01〜2026-10-01 | 東京価格と全国燃料輸入単価 |

## 列定義

### `silver.area_demand_hour`

| 列 | DuckDB型 |
| --- | --- |
| `delivery_start` | `TIMESTAMP WITH TIME ZONE` |
| `delivery_end` | `TIMESTAMP WITH TIME ZONE` |
| `area_id` | `VARCHAR` |
| `demand_mwh` | `DOUBLE` |
| `downloaded_at` | `TIMESTAMP WITH TIME ZONE` |
| `source_snapshot_id` | `VARCHAR` |

### `silver.unit_generation_interval`

| 列 | DuckDB型 |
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

| 列 | DuckDB型 |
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

| 列 | DuckDB型 |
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

| 列 | DuckDB型 |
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

| 列 | DuckDB型 |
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

| 列 | DuckDB型 |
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

| 列 | DuckDB型 |
| --- | --- |
| `month_start` | `DATE` |
| `mean_tokyo_price_yen_per_kwh` | `DOUBLE` |
| `max_tokyo_price_yen_per_kwh` | `DOUBLE` |
| `coal_import_value_yen_per_mt` | `DOUBLE` |
| `crude_oil_import_value_yen_per_kl` | `DOUBLE` |
| `lng_import_value_yen_per_mt` | `DOUBLE` |

## 読み方

Silverは検査済みの公表値、Goldは複数分析で共有する結合・集計である。発電量の空欄は停止を意味する0と区別し、燃料輸入単価は全国CIF輸入額を数量で割った月次proxyである。層間処理は[メダリオンアーキテクチャ](../ja/design/medallion-architecture.md)を参照する。
