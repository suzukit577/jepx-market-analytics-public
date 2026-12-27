# Goldデータモデル

[English](../../design/gold-data-model.md) · [文書一覧](../index.md)

更新日：2026-10-13

## 目的と参照先

この文書は、DuckDBのGold層について、relationの粒度、論理キー、導出関係、結合時の注意点を示す。Goldは複数分析で共有する集計・結合であり、モデル固有のlag、移動窓、標準化、学習・評価分割は含めない。

現在のGold relationはすべて`VIEW`である。DuckDB上の物理的な主キー・外部キー制約は持たないため、本書のキーは粒度を表す論理キーである。実装は変換SQLで、列名・型・行数は実DBから生成したデータカタログで確認する。本書ではrelation間の関係を説明する。

- 中核Goldの列定義と行数：[中核データカタログ](../../results/data-catalog-v1.md#列定義)
- 拡張Goldの列定義と行数：[ファンダメンタルズ・データカタログ](../../results/fundamentals-data-catalog-v1.md#列定義)
- 層の責務と構築・公開手順：[メダリオンアーキテクチャ](medallion-architecture.md)
- 変換SQL：[`warehouse/`](../../../src/jepx_market_analytics/warehouse/)

## Warehouseごとの構成

| Warehouse | Gold relation | 役割 |
| --- | --- | --- |
| 中核公開warehouse | 6ビュー | JEPX市場、価格感応度、OCCTO連系線を共通の30分・日次粒度へ変換する |
| ファンダメンタルズ拡張warehouse | 中核6ビュー + 4ビュー | 中核DBを複製し、需要、気象、公開発電実績、燃料輸入を結合する |
| ローカル検証warehouse | 停止2ビュー、設定時に需給1ビュー | 公開経路へ混在させない停止情報と個別送配電事業者の需給を集約する |

ファンダメンタルズ拡張warehouseは中核6ビューを別定義で作り直さず、検査済みの中核DBを複製してから4ビューを追加する。このため、同じ構築版では中核relationの名前と意味が維持される。

## 中核GoldのER図

図の線は導出または分析上の結合を表し、DuckDBに宣言した外部キーではない。`PK`は複合論理キーの構成列を示す。図中の`TIMESTAMPTZ`は`TIMESTAMP WITH TIME ZONE`の表示上の略記であり、正確なDuckDB型はデータカタログを参照する。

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
  GOLD_DAILY_PRICE_SENSITIVITY ||--|{ GOLD_PRICE_SENSITIVITY : "delivery_dateで集計"
  GOLD_INTERCONNECTOR_MARKET_INTERVAL ||--|| GOLD_INTERCONNECTOR_MARKET_STATE : "時刻と境界コード"
  GOLD_PRICE_SENSITIVITY o|--o{ GOLD_INTERCONNECTOR_MARKET_STATE : "受渡開始時刻"
  GOLD_AREA_PRICE }o--o{ GOLD_INTERCONNECTOR_MARKET_STATE : "Referenceの境界・側・エリア対応"
```

`gold.daily_market`は`silver.market_interval`から直接集計するため、図の`gold.area_price`との線は受渡日で分析上対応できることを示す。`gold.interconnector_market_state`とエリア価格の多対多関係は、`reference.interconnector_boundary_area`で境界の送電側・受電側を解決してから1つの境界価格へ集約される。

## 中核Goldのrelation定義

| Relation | 論理キー・粒度 | 主な内容 | 直接入力 |
| --- | --- | --- | --- |
| [`gold.area_price`](../../results/data-catalog-v1.md#goldarea_price) | `delivery_start`, `area_id`。エリア・受渡30分コマ | 受渡日、コマ番号、9エリア価格のlong形式 | `silver.market_interval` |
| [`gold.daily_market`](../../results/data-catalog-v1.md#golddaily_market) | `delivery_date`。受渡日 | 48コマの件数、システム価格、約定量、最大エリアbasis | `silver.market_interval` |
| [`gold.price_sensitivity`](../../results/data-catalog-v1.md#goldprice_sensitivity) | `delivery_start`。受渡30分コマ | 現在の市場価格と感応度ファイル内基準価格の差、500・1,000・5,000 MWの仮想価格応答、利用可能時刻 | 市場・価格感応度Silver |
| [`gold.daily_price_sensitivity`](../../results/data-catalog-v1.md#golddaily_price_sensitivity) | `delivery_date`。受渡日 | 48コマの価格差と1,000 MW応答の日次集計 | `gold.price_sensitivity` |
| [`gold.interconnector_market_interval`](../../results/data-catalog-v1.md#goldinterconnector_market_interval) | `market_interval_start`, `interconnector_code`。連系線・受渡30分コマ | 5分値の観測件数、潮流、計画潮流、利用可能容量、計画・実績利用率 | `silver.interconnector_flow_interval` |
| [`gold.interconnector_market_state`](../../results/data-catalog-v1.md#goldinterconnector_market_state) | `market_interval_start`, `interconnector_code`。分析境界・受渡30分コマ | 混雑状態、方向をそろえた価格差、分析適格性、1,000 MW価格応答 | 連系線Gold、市場・感応度Gold、境界Reference |

### 中核relationの制約

- `gold.area_price`は1市場コマを9エリアへ展開する。受渡日だけで結合すると1日当たり最大432行になるため、30分分析では`delivery_start`と`area_id`を使う。
- `gold.price_sensitivity`の価格応答は、同じ感応度ファイル内の基準価格との差である。現在の市場CSVとの価格差は別列に残す。
- `gold.interconnector_market_interval`は5分値が6件未満でも行を残し、`observation_count`と各非欠測件数で完全性を示す。
- 利用可能容量が0の行は計画利用率を定義しない。`gold.interconnector_market_state`では`congestion_state = 'capacity_unavailable'`として、混雑・非混雑と分ける。
- `is_analysis_eligible`は潮流、計画、容量、境界両側の同質な価格がそろう条件である。`FALSE`の行を暗黙に削除しない。

## ファンダメンタルズ拡張GoldのER図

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

  GOLD_AREA_PRICE ||--|| GOLD_AREA_FUNDAMENTALS_INTERVAL : "時刻とエリア"
  GOLD_AREA_GENERATION_MIX_INTERVAL o|--o| GOLD_AREA_FUNDAMENTALS_INTERVAL : "時刻とエリア"
  GOLD_DAILY_AREA_FUNDAMENTALS ||--|{ GOLD_AREA_FUNDAMENTALS_INTERVAL : "受渡日とエリアで集計"
  GOLD_AREA_PRICE }o--|| GOLD_MONTHLY_FUEL_MARKET : "東京価格を暦月集計"
```

## ファンダメンタルズ拡張Goldのrelation定義

| Relation | 論理キー・粒度 | 主な内容 | 直接入力 |
| --- | --- | --- | --- |
| [`gold.area_generation_mix_interval`](../../results/fundamentals-data-catalog-v1.md#goldarea_generation_mix_interval) | `delivery_start`, `area_id`。エリア・受渡30分コマ | 燃種別発電量、報告・欠測ユニット数、最新更新時刻 | `silver.unit_generation_interval` |
| [`gold.area_fundamentals_interval`](../../results/fundamentals-data-catalog-v1.md#goldarea_fundamentals_interval) | `delivery_start`, `area_id`。エリア・受渡30分コマ | エリア価格、需要、気象、燃種別発電 | エリア価格Gold、需要・気象Silver、発電Gold |
| [`gold.daily_area_fundamentals`](../../results/fundamentals-data-catalog-v1.md#golddaily_area_fundamentals) | `delivery_date`, `area_id`。エリア・受渡日 | 日次価格、需要、気象、燃種別発電、最大欠測ユニット数 | `gold.area_fundamentals_interval` |
| [`gold.monthly_fuel_market`](../../results/fundamentals-data-catalog-v1.md#goldmonthly_fuel_market) | `month_start`。暦月 | 東京価格と全国の石炭・原油・LNG輸入単価proxy | エリア価格Gold、`silver.fuel_import_month` |

### 拡張relationの制約

- `gold.area_fundamentals_interval`は`gold.area_price`を基準に需要、気象、発電を左結合する。入力がない値は`NULL`のまま残し、0へ置換しない。
- 需要の1時間値は同じ時間内の2コマへ対応し、列名`demand_mwh_per_hour`で元の1時間量であることを示す。
- 気象値は観測区間の終了時刻を基準に市場コマへ対応付ける。
- `reported_units`と`missing_units`を確認せず、燃種別発電量だけを完全なエリア総量として扱わない。
- `gold.monthly_fuel_market`の燃料値は全国CIF輸入単価の代理変数であり、発電所着価格、熱量換算価格、限界費用ではない。

## ローカル任意Gold

次の3ビューは[`warehouse/gold.py`](../../../src/jepx_market_analytics/warehouse/gold.py)に実装しているが、中核公開warehouseとファンダメンタルズ拡張warehouseの必須relationではない。再取得可能性または公開条件の境界が異なるため、公開GoldのER図へ混在させない。

| Relation | 論理キー・粒度 | 内容 |
| --- | --- | --- |
| `gold.latest_unit_outage_event` | `area_id`, `plant_code`, `unit_name`, `outage_start`。停止事象の最新改訂 | 更新時刻と元行順で改訂を1件へ解決した停止情報 |
| `gold.daily_outage_start` | `outage_start_date`, `outage_type`。停止開始日・停止種別 | 開始件数と公表影響量 |
| `gold.daily_area_energy` | `area_id`, `delivery_date`, `series`。エリア・受渡日・系列 | 需要、発電、風力・太陽光、ピーク需要、利用可能時刻確認数 |

## 結合時の注意点

1. 30分粒度では時刻だけで結合せず、エリアまたは境界コードを論理キーへ含める。
2. 日次relationと30分relationを結合するときは、日次値がコマ数またはエリア数だけ複製される。再集計する場合は重複を意識する。
3. `delivery_start`と`market_interval_start`は同じ受渡30分の開始時刻を表すが、relationの領域に合わせて名称を分けている。
4. 時刻列は`TIMESTAMP WITH TIME ZONE`で保持し、`delivery_date`はAsia/Tokyoの受渡日から導出する。プロセスのローカルタイムゾーンへ依存させない。
5. `NULL`は未公表、欠測、方向不定、容量判定不能などを含む。0と同じ意味にせず、件数列と状態列を併用する。

## 実DBでの確認

列名とDuckDB型は、対象DBを読み取り専用で開き、次のSQLでも確認できる。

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

個別relationは`DESCRIBE gold.area_price;`のように確認する。relationの行数と対象期間は固定版ごとに変わるため、本書へ複写せず、版ごとに生成するデータカタログを参照する。
