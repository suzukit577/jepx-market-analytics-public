# Azure Databricks実行設計

更新日：2026-12-17

## 目的と現在の範囲

クラウド移行は保留している。掲載した結果の取得・計算・検証はローカルで行った。以下はデータ更新をローカルPCの起動から独立させるための設計と実装状況である。再開する場合は[ADR 0004](../adr/0004-cloud-data-pipeline-boundary.md)に従い、初期移行の範囲をデータパイプラインに限定する。

| 処理 | 初期移行後の実行場所 | 現在の状態 |
| --- | --- | --- |
| 公式データ取得・不変Raw保存 | クラウド | ローカル実装あり。クラウド実行は未実装 |
| 品質検査・Bronze／Silver／Reference／Gold更新 | クラウド | DuckDBで実装済み。クラウド実行は未実装 |
| 検査済み版のDelta保存 | クラウド | 転送・公開jobは実装済み。実環境では未検証 |
| 完了版の取得・ローカル入力の固定 | ローカル | クラウドからの受け渡しは未実装 |
| 探索的分析・学習・Optuna・バックテスト・リスク計算 | ローカル | 既存の実行経路を維持 |
| 図表・レポート生成・実験台帳 | ローカル | 既存の実行経路を維持 |

現在のクラウド向け実装は、中核公開warehouseをDuckDBからDeltaへ移す経路だけである。以下の構成図はこの実装を示し、取得からGold更新までがクラウドで稼働済みであることを意味しない。日次予測とレポート生成のクラウド移行は、データパイプラインの完成後に別途判断する。

## 分析への寄与と評価対象

[本編の主題](../overview/project.md#主題と中心の問い)に対して、クラウドは予測時点の入力版を継続して残す基盤となる。需要予測、気象予報、発電計画などは、利用条件と取得可能性を確認した系列から対象を選ぶ。受渡・対象時刻、公表時刻、取得時刻、改訂版、保存した内容を対応付け、後日の実績や改訂値を過去の予測入力へ混ぜない。公表時刻を確認できない場合は仮定として区別し、当時版を取得した事実へ読み替えない。

この価値は継続収集を実装・運用してから確認するものであり、現行のDelta転送だけでは達成しない。過去に未保存で再取得できない版は復元できないため、取得開始後の入力蓄積が将来期間の検証を支える。予測値の事前保存と候補固定は[前向き予測評価](../guides/operations.md#前向き予測評価)に従い、初期段階ではローカルで行う。

| 評価対象 | 記録する証拠 |
| --- | --- |
| 入力版と時点の追跡 | 予測締切までに取得した版、公表・取得時刻、Rawのハッシュ、検査済み版への来歴 |
| 継続取得 | 対象ごとの予定取得回数、成功・失敗・未実行、更新の遅延。公表時刻が不明な系列では公表からの遅延を実測値としない |
| 再実行と復旧 | 同じ版の再実行で重複しないこと、途中失敗時の前版維持、復旧に要した時間と操作 |
| 分析入力の同値性 | 完了runを固定した受け渡しと、ローカル側との件数・型・値の照合 |
| 維持費 | 成功・失敗を含む実行ごとの課金量、所要時間、保存量、通信・ログ等を含む予定頻度での月額 |

これらを具体的な運用目標として、権限、job、ストレージ、テーブル管理を検証する。現行規模はローカルで計算できるため、分散処理による性能向上を導入済みの成果とはしない。Databricksの採用理由は[ADR 0003](../adr/0003-azure-databricks-cloud-execution.md)、費用確認と初期移行の完成条件は[ADR 0004](../adr/0004-cloud-data-pipeline-boundary.md)を維持する。

## 構成

```mermaid
flowchart LR
  D[検査済みDuckDB] --> E[Parquet受け渡し版<br/>manifest・hash・件数]
  E --> V[Unity Catalog Volume<br/>landing]
  V --> J[Databricks serverless job]
  J --> H[Delta履歴表<br/>run ID付き]
  H --> Q[件数検査]
  Q --> M[operations.warehouse_release]
  M --> C[現在版view<br/>Bronze・Silver・Reference・Gold]
  T[Terraform] --> A[ADLS Gen2・Access Connector<br/>Workspace・Unity Catalog]
  B[Declarative Automation Bundle] --> J
```

TerraformはAzure resourceとUnity Catalog objectを作る。Databricks Bundleは処理jobを管理する。データ内容は、ローカルで検査済みのDuckDBから`export-delta-staging`が作る受け渡し版を介して渡す。

## 保存契約

| 場所 | 保存内容 | 更新規則 | 完了条件 |
| --- | --- | --- | --- |
| `artifacts/databricks-staging/<run_id>/` | relation別Parquet、manifest | 同じrun IDを上書きしない | 全hashと行数が一致 |
| Unity Catalog Volume | 転送済み受け渡し版 | run ID別に追加 | manifestと全Parquetをjobが再検査 |
| `<catalog>.<layer>.<relation>_history` | `warehouse_run_id`を加えたDelta表 | run ID単位の`replaceWhere` | sourceとDeltaの行数一致 |
| `<catalog>.operations.warehouse_release` | 完了run、入力hash、件数、公開時刻 | 全relation成功後に1行を置換 | `status = 'complete'` |
| `<catalog>.<layer>.<relation>` | 最新完了runだけを返すview | release台帳を参照 | 未完了runを返さない |

Delta表を直接上書きして最新状態だけを残さない。途中停止したrunの行が一部の履歴表へ存在しても、release台帳に完了行がない限り現在版viewは切り替わらない。再実行は同じrun IDの行だけを置換する。

## 認証と秘密情報

ローカルの初回構築はAzure CLIとDatabricksの統合認証を使う。subscription ID、利用者、token、Terraform state、`terraform.tfvars`はGitへ追加しない。Access Connectorのsystem-assigned managed identityへADLSの`Storage Blob Data Contributor`を付与し、storage keyやSASをコードとjobへ渡さない。

CI/CDを追加する場合はGitHub ActionsのOIDCと専用service principalを使い、長期tokenをrepository secretへ置かない。planとdeployを分け、production applyにはGitHub environmentの承認とplan artifactの照合を要求する。

## 費用と実行制限

Terraformは任意のresource group budgetを作れる。予算額、開始月、通知先の3項目を設定しない場合はbudgetを作らない。予算は通知用であり、超過時にresourceやjobを自動停止しない。

Delta転送jobの実行制限は`databricks/resources/market_warehouse.job.yml`を正本とする。標準性能モード、同時実行1、実行時間上限3,600秒、自動再試行0とし、serverlessの自動最適化による再試行も無効にする。scheduleを持たず、手動実行から始める。時間制限は金額の上限ではないため、毎回の実測が必要である。

定期実行を有効にする前に、成功・失敗を含む1回のDBU、所要時間、保存量増分と実際の請求単価を記録する。予定回数から月額を算出し、保存、通信、ログ等の料金も加える。予算を超える見込みなら取得対象や頻度を見直す。提供元の更新周期に合わせ、月次系列を日次で全件取得しない。重いモデル探索と全期間バックテストはクラウドの定期jobに含めない。

## ローカルとの同値性

初期経路では、DuckDBデータカタログの13 relationを全てParquetへ出力する。受け渡しmanifestには、warehouse contract version、run ID、DuckDB file hash、取得時刻を除いた論理フィンガープリント、relation別行数、Parquet hashを保存する。Databricks jobは転送後のhashとDelta書込み後の行数を検査する。

列型と値の完全な同値検査は次段階で追加する。少なくとも日時型、decimal、`NULL`、boolean、浮動小数点の代表relationについて、DuckDBとDeltaの集約fingerprintを比較してからクラウド版を分析入力へ使う。

## 取得・変換を移す前提

既存パッケージの`requires-python`は3.13系、serverless environment version 6はPython 3.12系である。取得・変換コードを現行jobへそのまま導入できるとは扱わない。`data`と`warehouse`の依存関係とruntime互換性を検証し、同じparser、単位変換、時刻、品質契約を再利用する。Pythonの対応範囲を広げる場合も、テストと固定依存の検証を先に行う。

ローカル分析へ渡すデータは、更新中の現在版viewを表ごとに読む方式にしない。1つの完了run IDに固定した受け渡し版を作り、全ファイルを検査してからローカルの入力版として選択する。この逆方向の受け渡しは未実装である。

## 次に移す境界

1. Terraform planとBundle validateを実Azure環境で通す
2. 1つの固定runをVolumeへ転送し、13 relationのDelta公開と再実行を確認する
3. failure injectionでrelease台帳が切り替わらないことを確認する
4. DuckDB／Deltaの値fingerprintを比較する
5. runtime互換性を確認し、JEPXを起点に取得・Raw保存・品質検査・層別変換をクラウドへ移す
6. OCCTO等の入力を同じ受入契約で追加し、中核Goldと完了版のローカル受け渡しを検証する
7. 実行時間と実費を測り、対象別の更新頻度を固定して定期実行を有効にする

分析runとMLflowへの移行は初期段階に含めない。完成条件は[ADR 0004](../adr/0004-cloud-data-pipeline-boundary.md#完成条件)、操作手順は[Azure Databricksガイド](../guides/azure-databricks.md)を参照する。
