# 設定ファイル一覧

設定ファイルを移動すると相対参照の修正が必要になり、その修正によって固定結果に記録した設定のSHA-256も変わります。このため既存パスを維持し、この対応表を入口とします。`sources/`には提供元から取得する入力版の固定条件を置き、ルート直下にはデータ構築または分析実行の条件を置きます。IDは各設定に記録した`source_id`、`build_id`または`analysis_id`です。

「公開結果」は、その設定を入力または実行条件として使った代表的な固定結果を示します。元データ、DuckDB、実行成果物そのものはGit管理外です。

## データ取得とウェアハウス

| 設定 | ID | 段階・役割 | 完全な実行コマンド | 担当領域 | 公開結果 |
| --- | --- | --- | --- | --- | --- |
| `sources/jepx-20261003.toml` | `jepx-spot-20261003` | JEPX一日前市場の入力版を取得 | `uv run --locked jepx-market download-jepx configs/sources/jepx-20261003.toml` | `data` | [市場概況](../docs/results/market-overview-v1.md) |
| `sources/jepx-price-sensitivity-20261003.toml` | `jepx-price-sensitivity-20261003` | JEPX価格感応度の入力版を取得 | `uv run --locked jepx-market download-price-sensitivity configs/sources/jepx-price-sensitivity-20261003.toml` | `data` | [価格感応度の取得・品質監査](../docs/results/price-sensitivity-v1.md) |
| `sources/occto-interconnector-20261003.toml` | `occto-interconnector-20261003` | OCCTO連系線潮流の入力版を取得 | `uv run --locked jepx-market download-interconnector configs/sources/occto-interconnector-20261003.toml` | `data` | [連系線データの取得・品質監査](../docs/results/interconnector-data-v1.md) |
| `sources/public-data-archive-20261012.toml` | `public-data-archive-20261012` | 4分析目的に必要なJEPX・OCCTO・気象庁Rawを網羅取得 | `uv run --locked jepx-market acquire-public-archive configs/sources/public-data-archive-20261012.toml` | `data` | [目的別データ取得範囲と定義](../docs/sources/data-intake-inventory.md) |
| `warehouse.toml` | `warehouse-baseline-v1` | 再取得できない固定HJKS版を含む市場DBを構築 | `uv run --locked jepx-market run-market configs/warehouse.toml` | `warehouse` | —（ローカル専用） |
| `public-market.toml` | `public-market-v1` | 公開条件を満たす中核市場DBを構築 | `uv run --locked jepx-market run-public-market configs/public-market.toml` | `warehouse` | [公開ウェアハウス・データカタログ](../docs/results/data-catalog-v1.md) |
| `fundamentals.toml` | `market-fundamentals-v1` | 需要・発電・気象・燃料を取得し、拡張DBを構築 | `make acquire-fundamentals fundamentals` | `data`、`warehouse` | [公開ファンダメンタルズ・データカタログ](../docs/results/fundamentals-data-catalog-v1.md) |
| `interconnector-boundaries.toml` | — | 連系線境界と方向のReference正本 | —（ウェアハウス構築時に参照） | `warehouse` | [連系線データの取得・品質監査](../docs/results/interconnector-data-v1.md) |

`warehouse.toml`は、再取得できない過去のHJKS停止情報スナップショットを前提とするローカル経路です。一般送配電事業者の個別データを取得する設定やURLは公開ツリーへ含めていません。第三者が公開データだけで再実行する経路は`public-market.toml`です。取得条件と実行順序は[実行ガイド](../docs/guides/getting-started.md#公開用ウェアハウス)を参照してください。

## 分析

| 設定 | ID | 段階・役割 | 完全な実行コマンド | 担当領域 | 公開結果 |
| --- | --- | --- | --- | --- | --- |
| `eda.toml` | `market-eda-v1` | 市場構造を確認する記述分析 | `make eda` | `analytics` | [市場EDA](../docs/results/market-eda-v1.md) |
| `forecast-v2.toml` | `price-forecast-v2` | 祝休日、5 seed、中央値目的による東京の固定分割比較 | `make forecast` | `forecasting` | —（未実行） |
| `forecast.toml` | `price-forecast-v1` | 公開済み履歴設定。再生成は結果文書の固定revisionを使用 | — | `forecasting` | [東京エリアの市場履歴モデル比較](../docs/results/price-forecast-v1.md) |
| `forecast-rolling-v2.toml` | `price-forecast-rolling-v2` | 現行定義で東京の主要モデルを4評価期間で比較 | `make rolling-forecast` | `forecasting` | —（未実行） |
| `forecast-rolling.toml` | `price-forecast-rolling-v1` | 公開済み履歴設定 | — | `forecasting` | [複数起点の予測評価](../docs/results/price-forecast-rolling-v1.md) |
| `forward/forecast-2026q4.toml` | `price-forecast-forward-v1` | 前向き評価の過去の設定例 | 新しい期間の設定と`freeze-forecast-spec`、`score-forward-forecast`の順序は[運用ガイド](../docs/guides/operations.md#前向き予測評価)を参照 | `forecasting` | —（設定例） |
| `area-comparison-v2.toml` | `area-comparison-v2` | 現行予測定義による9エリア横断比較 | `make area-comparison` | `studies` | —（未実行） |
| `area-comparison.toml` | `area-comparison-v1` | 公開済み履歴設定 | — | `studies` | [9エリアの予測・リスク比較](../docs/results/area-comparison-v1.md) |
| `forecast-fundamentals-v2.toml` | `price-forecast-fundamentals-v2` | 現行予測定義で公開ファンダメンタルズを追加 | `make forecast-fundamentals` | `forecasting` | —（未実行） |
| `forecast-fundamental-study-v1.toml` | `fundamental-predictive-value-v1` | 特徴群、モデル選択、複数起点、同日実績診断による外生情報の増分価値分析 | `make fundamental-study` | `forecasting` | [公開ファンダメンタルズの増分予測価値](../docs/results/fundamental-predictive-value-v1.md) |
| `forecast-fundamental-study-optuna-v1.toml` | `fundamental-predictive-value-optuna-v1` | 内側時系列評価だけを使うOptuna探索によるハイパーパラメータ頑健性検証 | `make fundamental-study-optuna` | `forecasting` | —（未実行） |
| `forecast-fundamentals.toml` | `price-forecast-fundamentals-v1` | 公開済み履歴設定 | — | `forecasting` | [全モデル・特徴量追加比較](../docs/results/price-forecast-fundamentals-v1.md) |
| `fundamentals-eda.toml` | `fundamentals-eda-v1` | 需要・発電・気象・燃料の探索的EDA | `make fundamentals-eda` | `analytics` | [公開ファンダメンタルズと東京エリア価格](../docs/results/fundamentals-eda-v1.md) |
| `risk.toml` | `risk-baseline-v1` | 全期間のリスク計測方法を比較 | `uv run --locked jepx-market run-risk configs/risk.toml` | `risk` | [ベースラインリスク計測](../docs/results/risk-baseline-v1.md) |
| `risk-backtest.toml` | `risk-backtest-v1` | VaRを365日窓でローリング検証 | `uv run --locked jepx-market run-risk-backtest configs/risk-backtest.toml` | `risk` | [ローリングVaRバックテスト](../docs/results/risk-backtest-v1.md) |
| `path-risk-v3.toml` | `path-risk-v3` | OU innovation共分散を修正した5方式のローリング校正 | `make path-risk` | `risk` | [OU修正と再評価](../docs/results/path-risk-v3.md) |
| `path-risk.toml` | `path-risk-v2` | 公開済み履歴設定。日次OUの依存実装に既知の不備あり | — | `risk` | [翌日価格曲線シナリオのモデルリスク比較](../docs/results/path-risk-v2.md) |
| `topology.toml` | `market-topology-v1` | PHの4用途と増分価値を探索比較 | `make topology` | `topology` | [JEPXスポット価格のTDA分析](../docs/results/market-topology-v1.md) |

設定の形式だけを確認するときは`make validate-config`を実行します。分析設定は、取得時刻を除いたrelationの列・型・行から作る論理フィンガープリントを照合します。同じ公表版を別の時刻に再取得しても一致し、分析値が変われば停止します。DuckDBファイル自体のSHA-256は、公開済みコピーと実行成果物の完全性検査に別途使用します。
