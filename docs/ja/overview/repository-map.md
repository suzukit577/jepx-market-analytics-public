# リポジトリマップ

[English](../../overview/repository-map.md) · [文書一覧](../index.md)

更新日：2026-12-17

## 目的

JEPX一日前市場の価格構造、翌日価格の予測、損失の分布を公開情報から分析する。各結果から、使ったデータの版、計算条件、実装、検証結果をたどれる。

公式データを取得・検査し、条件を固定して分析する。予測は時系列に沿って評価し、結果をレポートと図にまとめる。対象は市場の外から観測できる情報に限る。特定の事業者がポジションやヘッジを入力して使う画面は用意していない。

## 提供する3つの成果物

| 成果物 | 何を確認できるか | 主な入口 |
| --- | --- | --- |
| データ基盤 | 公式データの出典、版、単位、品質検査の条件 | [データフロー](data-flow.md)、[Goldデータモデル](../design/gold-data-model.md)、[データカタログ](../../results/data-catalog-v1.md) |
| 分析と検証 | 市場、予測、リスクの計算方法と評価期間中の結果 | [分析結果](../results/README.md)、各方法論 |
| 公開した図表と再現用の記録 | 図表、機械可読な固定結果、設定、実行ID、ハッシュをどこで確認できるか | `docs/results/`、`docs/assets/`、[実験管理](../design/experiment-management.md) |

各分析で使ったデータと計算条件を確認するときは、下の図を入力から順にたどる。結果の解釈と制約は、対応するレポートに記載した。

## 入力から公開結果まで

```mermaid
flowchart LR
  S[公式データ] --> C[固定設定]
  C --> W[検査済みDuckDB]
  W --> A[市場・予測・リスク分析]
  A --> V[時間順評価・統計検定]
  V --> R[変更しない実行成果物]
  R --> P[公開レポート・JSON/CSV・図]
  P --> D[静的ダッシュボード]
```

1つの実行単位（run）は、入力DuckDBと設定を読み、計算結果と検証結果を`artifacts/`へ保存する。公開対象に選んだ要約だけを`docs/results/`と`docs/assets/`へ固定し、同じ固定結果から`site/`を生成する。元CSV、DuckDB、全予測値、モデル実行の中間成果物はGitへ含めない。

掲載した分析結果はすべてローカルで生成した。

## 分析ごとの対応

| 問い | 主な入力 | 中心となる処理 | 公開出力 | 現時点で言えること |
| --- | --- | --- | --- | --- |
| 地域価格差はいつ、どのように現れるか | JEPX 30分価格・約定量、OCCTO連系線潮流 | 分布・自己相関、エリア価格差、混雑状態別比較 | [市場EDA](../results/market-eda-v1.md)、[連系線と市場状態](../results/interconnector-market-state-v1.md) | 地域差は例外ではなく、連系線状態は価格差を整理する記述軸になる。因果効果は識別しない |
| 公開市場履歴で翌日48コマを改善できるか | 予測日前の価格、システム価格、約定量、固定市場カレンダー | 3単純基準、Ridge、LightGBM、MLPの時間順比較 | [9エリア比較](../results/area-comparison-v1.md)、[複数起点比較](../results/price-forecast-rolling-v1.md) | 市場履歴の予測信号は複数期間で残るが、一意な最良モデルは決まらない |
| VaRと価格曲線の想定確率は実績と合うか | 東京価格の前日同コマ差、仮想1 MWh購入 | VaR・Expected Shortfall、Kupiec・Christoffersen検定、5日次状態モデル | [VaRバックテスト](../results/risk-backtest-v1.md)、[価格曲線シナリオv3](../results/path-risk-v3.md) | 平均分布スコアと裾校正は一致せず、指標を分けて検証する必要がある |
| 追加データや位相特徴に増分価値があるか | 需要、発電、気象、燃料輸入、価格曲線PH | 同時相関、特徴群別の内側モデル選択と複数起点評価、PH追加比較 | [市場要因EDA](../results/fundamentals-eda-v1.md)、[増分予測価値](../results/fundamental-predictive-value-v1.md)、[TDA分析](../results/market-topology-v1.md) | 全遅行実績・派生特徴とPHは採用を支持しない。需要・気象の一部は市場履歴との差を区別できず、将来検証候補として残る |

各レポートには、表の結論に対応する数値、実行ID、入力データと設定のSHA-256を記載している。

## 成果物の置き場所

| パス | 内容 | Git管理 | 読者が使う場面 |
| --- | --- | --- | --- |
| `configs/` | 入力版、期間、モデル、評価条件 | 対象 | 条件と再実行コマンドを確認する |
| `src/jepx_market_analytics/` | 取得、固定参照マスタ、Warehouse、分析、検証、表示の実装 | 対象 | 計算方法と責務境界をレビューする |
| `data/` | Raw、DuckDB、ローカル台帳 | `README.md`以外は対象外 | ローカルで元データと検査済みDBを扱う |
| `artifacts/` | 実行単位の予測値、指標、設定、環境、manifest | 対象外 | 実行結果を再集計し、実行間を比較する |
| `docs/results/` | 公開レポートと固定JSON・CSV | 対象 | 結論、条件、機械可読な要約を確認する |
| `docs/assets/` | 固定結果から生成したSVG | 対象 | READMEと結果文書の図を確認する |
| `site/` | Plotlyを同梱した静的ダッシュボード | 対象外 | 公開表示をローカルで確認する |
| `tests/` | 数値、時間境界、依存方向、公開安全性の契約 | 対象 | 結果を支える品質条件を確認する |

`docs/results/`のJSON・CSVは公開に必要な粒度へ限定する。`artifacts/`は同じ結果を再集計できる細かい粒度を持つが、入力データや実行環境の制約を含むため公開物とは分ける。

## コードの読み方

```text
data          公式データの取得と入力形式の検査
warehouse     Rawから検査済みDuckDBまでの保存・変換・品質検査
analytics     市場フレームと共通集計
forecasting   特徴量、予測モデル、時間順評価
risk          損失定義、VaR・ES、価格曲線、バックテスト
topology      Persistent Homologyを使う4つの分析
studies       9エリア比較など複数領域を組み合わせる固定分析
experiments   実行成果物の完全性検査と検索用台帳
presentation  固定結果から図と静的ダッシュボードを生成
```

依存方向と各モジュールの境界は[実装構成](../design/architecture.md)、設定と実行コマンドの全対応は[設定一覧](../configs/README.md)を参照する。

## 目的別の読み始め

| 知りたいこと | 最初に読む場所 |
| --- | --- |
| 5分で目的と結論を把握したい | ルートREADME、[分析結果](../results/README.md) |
| 入力から出力まで追いたい | この文書、[データフロー](data-flow.md)、[Goldデータモデル](../design/gold-data-model.md) |
| 数式と判定条件を確認したい | [分析設計](../design/analysis-design.md)、[評価設計](../design/evaluation-design.md) |
| ローカルで再実行したい | [実行ガイド](../guides/getting-started.md)、[設定一覧](../configs/README.md) |
| 実装をレビューしたい | [実装構成](../design/architecture.md)、`src/jepx_market_analytics/`、`tests/` |
| データを公開結果へ使える理由を確認したい | [データソースと利用可否](../../sources/data-sources.md) |

東京の[購入費と点予測の比較](../results/forecast-risk-v1.md)は、公開市場のDuckDBと `configs/forecast-risk-v1.toml` を `studies/forecast_risk.py` で処理する。`studies/forecast_risk_run.py` は集計と日別の結果を `artifacts/` に保存し、前向き評価の記録を検査する。
