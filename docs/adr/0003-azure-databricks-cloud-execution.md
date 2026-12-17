# ADR 0003：Azure Databricksをクラウド実行先とする

日付：2026-10-16

状態：採用

## 背景

現在の約710 MBの拡張DBは、個人用コンピュータ上のPythonとDuckDBで取得、変換、分析まで完了する。処理量だけを理由に分散基盤へ移す必要はない。一方、個人開発として、object storage、管理されたtable format、権限、ジョブ、再実行、費用管理を含むクラウド運用を、同じ市場分析で経験する価値がある。

PostgreSQLはtransaction、並行更新、migration、backupを学ぶ主軸として有力だが、このリポジトリの中心は行更新型の業務アプリケーションではなく、追記可能な市場スナップショットと分析用tableである。分析経路とメダリオン層を保ったままクラウドへ広げる点では、Azure Databricks、ADLS Gen2、Delta Lake、Unity Catalogの組合せが目的に合う。

## 判断

クラウド実行先をAzure Databricksとし、ADLS Gen2をobject storage、Delta Lakeをクラウドtable format、Unity Catalogを名前空間と権限の境界、Declarative Automation Bundlesをジョブ定義、TerraformをAzure・Databricks resourceの正本とする。

DuckDBは廃止しない。ローカル再現、単体・結合テスト、固定分析の短い実行経路として維持する。最初の縦断経路では、検査済みDuckDBの公開relationをhash付きParquetへ書き出し、Unity Catalog Volumeへ転送した後、Databricks jobがrun ID付きDelta履歴表へ公開する。全relationの件数検査が終わるまでrelease台帳を更新しない。

クラウド側でRawからGoldまでを直ちに再実装しない。最初に同じwarehouse内容をDeltaへ安全に公開できることを確認し、次に取得、Silver変換、Gold変換、分析runを順に移す。ローカルとクラウドで異なる業務計算を並行保守しないことを優先する。

## 代替案

- PostgreSQL／Supabaseを主DBにする案は、認証付きAPIや複数利用者の行更新が主目的になった時点で別の分析システムまたはサービス境界として検討する
- Azure上の仮想マシンだけでDuckDBを実行する案は、object storage、Delta、Unity Catalog、ジョブ運用の学習範囲が狭いため採用しない
- 最初から全取得・変換をSparkへ書き換える案は、現在の処理量に対して移植量が大きく、ローカルとの結果差の原因を増やすため採用しない

## 影響

Terraform apply、Volumeへの転送、Bundle deploy／runにはAzure subscriptionとDatabricks workspace権限が必要になる。remote state、private endpoint、customer-managed key、GitHub ActionsからのOIDC deployは初期実装に含めず、実環境を作る段階で追加する。

Databricks serverless environmentはPython 3.12系であるため、Python 3.13固定の分析wheelをそのまま導入しない。初期jobはDatabricks runtimeが提供するPySparkだけを使う独立scriptとし、分析packageのruntime互換性はクラウド分析を移す前に別途検証する。
