# 文書一覧

[English](../README.md) · [概要](README.md) · [Methods](../design/methods.md) · [Results](../results/findings.md)

[リポジトリマップ](overview/repository-map.md)から、各分析で使うデータ、計算方法、結果の保存先をたどれます。分析の区分と適用範囲は[分析の範囲と前提](overview/project.md#プロジェクトの構成)、計算条件を固定したときの数値は`results/`内の各レポートを参照してください。

## まず読む

| 目的 | 文書 |
| --- | --- |
| 目的、入力、処理、成果物の全体像 | [リポジトリマップ](overview/repository-map.md) |
| 本編の主題、章構成、分析の立場と適用範囲 | [分析の範囲と前提](overview/project.md) |
| 本編と継続収集の作業順、状態、完了条件 | [検証ロードマップ](reference/roadmap.md#次の検証) |
| 主要結果から個別レポートへ進む | [分析結果](results/README.md) |
| 環境を構築して再実行する | [実行ガイド](guides/getting-started.md) |

## データ基盤

| 内容 | 文書 |
| --- | --- |
| データの利用可否と採否理由 | [データソース](../sources/data-sources.md) |
| 公開データの分析上の役割と採用範囲 | [公開データの役割と採用範囲](sources/data-landscape.md) |
| 目的別の取得範囲、定義、時点、品質契約 | [目的別データ取得範囲と定義](sources/data-intake-inventory.md) |
| 祝休日とJEPX先渡昼間型商品の受渡日の定義 | [市場カレンダーマスタ](design/market-calendar.md) |
| RawからGoldまでの層間処理 | [メダリオンアーキテクチャ](design/medallion-architecture.md) |
| GoldのER図、粒度、論理キー、結合関係 | [Goldデータモデル](design/gold-data-model.md) |
| 実行成果物、ハッシュ、検索用台帳 | [実験管理](design/experiment-management.md) |
| DuckDBの構造と件数 | [中核カタログ](../results/data-catalog-v1.md)・[ファンダメンタルズカタログ](../results/fundamentals-data-catalog-v1.md) |
| 更新、終了確認、復旧 | [運用ガイド](guides/operations.md) |
| データ契約、再実行、保存失敗を合成入力で検証 | [データ基盤の実践](guides/data-engineering-practice.md) |

## 市場分析

[分析設計](design/analysis-design.md)を入口として、[市場EDA](results/market-eda-v1.md)、[価格感応度](results/price-sensitivity-v1.md)、[9エリア比較](results/area-comparison-v1.md)、[連系線と市場状態](results/interconnector-market-state-v1.md)を参照します。

## 予測検証

方法と情報境界は[予測方法論](design/forecast-methodology.md)と[評価設計](design/evaluation-design.md)に記載しています。結果は[9エリア比較](results/area-comparison-v1.md)、[東京の固定分割比較](results/price-forecast-v1.md)、[東京の複数起点比較](results/price-forecast-rolling-v1.md)、[特徴量の追加比較](results/price-forecast-fundamentals-v1.md)に分けています。

## リスク検証

数式と損失定義は[リスク方法論](design/risk-methodology.md)、判定規則は[評価設計](design/evaluation-design.md)で確認してください。固定結果は[ベースライン](results/risk-baseline-v1.md)、[VaRバックテスト](results/risk-backtest-v1.md)、[翌日価格曲線シナリオv3](results/path-risk-v3.md)に記録しています。

## 補助分析

| 対象 | 方法 | 結果 |
| --- | --- | --- |
| 公開ファンダメンタルズ | [分析設計](design/analysis-design.md#ファンダメンタルズ分析) | [市場要因EDA](results/fundamentals-eda-v1.md)・[特徴量比較](results/price-forecast-fundamentals-v1.md) |
| Persistent Homology | [PH方法論](design/topology-methodology.md) | [TDA分析](results/market-topology-v1.md) |

## 実装・表示・規約

開発時は[作業規則](AGENTS.md)、[コードレビューの手順](REVIEW.md)、[Claude Code による独立レビュー](CLAUDE.md)を参照してください。

| 内容 | 文書 |
| --- | --- |
| パッケージ、依存方向、モジュール境界 | [実装構成](design/architecture.md) |
| 設定、コマンド、公開結果の対応 | [設定一覧](configs/README.md) |
| 静的サイト | [ダッシュボード](design/dashboard.md) |
| 固定図の表現規則 | [可視化規約](reference/visualization-style.md) |
| 採用した判断 | [決定一覧](reference/decisions.md) |
| 後続の検証 | [検証ロードマップ](reference/roadmap.md) |
| 公開前の変遷 | [プロジェクトの変遷](PROJECT_HISTORY.md) |
| 文書の更新規則 | [文書管理](reference/documentation.md) |

重要な判断は`adr/`、現在の仕様は`design/`、条件を固定した数値は個別の`results/`文書で確認してください。
