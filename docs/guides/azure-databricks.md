# Azure Databricks実行ガイド

## 前提

この手順は、ローカルで構築した検査済みDuckDBをDeltaへ転送する初回検証用である。取得・品質検査・層別変換までをクラウドへ移す方針と実装状態は[クラウド実行設計](../design/cloud-execution.md)を参照する。分析・学習・検証は引き続きローカルで実行する。

この手順はAzure subscriptionをまだ変更しないローカル検証と、費用が発生する実環境操作を分ける。`terraform plan`まではresourceを作らず、`terraform apply`以降はAzure課金対象になる。

必要なCLIはTerraform 1.10以降2.0未満、Azure CLI、Databricks CLI 1.20以降2.0未満である。バージョン制約の正本は`infra/azure/terraform/versions.tf`と`databricks.yml`とする。Azure Databricks Premium、Unity Catalog、serverless jobsを利用できるregionと権限を確認する。

## 1. ローカル受け渡し版を作る

先に公開用DuckDBを構築し、warehouse validationを通す。

```sh
uv run --locked jepx-market run-public-market configs/public-market.toml
make delta-staging
```

出力先は`artifacts/databricks-staging/<run_id>/`である。`manifest.json`と13 relationのParquetを持ち、同じrun IDの既存版はhashと件数が一致する場合だけ再利用する。

## 2. Azure resourceのplanを確認する

```sh
cd infra/azure/terraform
cp terraform.tfvars.example terraform.tfvars
az login
terraform init
terraform fmt -check
terraform validate
terraform plan -out main.tfplan
```

`terraform.tfvars`へsubscription ID、region、catalog名を設定する。予算通知を使う場合は予算額、月初の開始日時、通知先を全て設定する。planでDatabricks Premium workspace、ADLS Gen2、Access Connector、role assignment、Unity Catalog object、任意のbudget以外が作られないことを確認してからapplyする。

予算開始月と通知先は実際に使う値へ変更する。予算通知は実行を停止する仕組みではない。workspace作成後にUnity Catalogの有効化・権限を追加設定する必要がある場合は、その前提を満たしてからcatalog等の作成へ進む。

## 3. resourceを作る

```sh
terraform apply main.tfplan
terraform output
```

applyはAzureへresourceを作り、費用が発生し得る操作である。出力されたworkspace URL、catalog名、landing Volume pathを後続コマンドで使う。Terraform stateと`terraform.tfvars`はGit管理しない。

## 4. 受け渡し版をVolumeへ転送する

```sh
databricks auth login --host https://<workspace-url> --profile jepx-dev
databricks fs cp -r \
  artifacts/databricks-staging/<run_id> \
  dbfs:/Volumes/<catalog>/operations/landing/<run_id> \
  --profile jepx-dev
```

転送元はrun IDのディレクトリそのものとする。jobはVolume上で全ParquetのSHA-256を再計算するため、欠落・改変した転送版をDeltaへ公開しない。

## 5. Bundleを検査してjobを実行する

repository rootへ戻り、workspace hostをprofileから解決する。

```sh
databricks bundle validate -t dev \
  --var="catalog=<catalog>,release_id=<run_id>" \
  --profile jepx-dev
databricks bundle deploy -t dev \
  --var="catalog=<catalog>,release_id=<run_id>" \
  --profile jepx-dev
databricks bundle run publish_market_warehouse -t dev \
  --var="catalog=<catalog>,release_id=<run_id>" \
  --profile jepx-dev
```

jobはserverless environment version 6を使う。Python wheelを導入せず、runtime同梱のPySparkでParquetをDeltaへ移すため、ローカル分析packageのPython 3.13制約とは分離される。

初回検証では標準性能モード、実行時間上限、同時実行数と再試行制限を適用する。具体値は[費用と実行制限](../design/cloud-execution.md#費用と実行制限)を参照する。現在のjobに定期scheduleはなく、取得・変換を含む運用jobと混同しない。

## 6. 公開版を確認する

Databricks SQLまたはCatalog Explorerで次を確認する。

```sql
SELECT
    warehouse_run_id
    , warehouse_contract_version
    , relation_count
    , total_rows
    , published_at
    , status
FROM
    jepx_market_analytics_dev.operations.warehouse_release
ORDER BY
    published_at DESC
;
```

各層の元relation名は最新完了runだけを返すview、末尾`_history`はrun IDを持つ履歴表である。jobが途中失敗した場合は原因を直して同じrun IDを再実行する。完了releaseが追加されるまでは以前のcurrent viewが維持される。

## 7. 実行費用と復旧を記録する

成功runと再実行について、job run ID、warehouse run ID、開始・終了時刻、DBU、保存量増分を記録する。Databricksの`system.billing.usage`で同じjob run IDに対応する使用量を合算し、契約単価とAzure側の保存・通信等の料金から月額を見積もる。請求情報の反映前に0件であっても、無料とは判断しない。

別の入力版で途中失敗を発生させ、現在版が前の完了runを参照し続けることを確認する。その入力版を再実行して、行数が増殖せず全relationが同じrunへ切り替わることを確かめる。型・値の同値性と復旧を確認するまではクラウド版をローカル分析の正本にしない。

定期実行の開始条件は[ADR 0004の完成条件](../adr/0004-cloud-data-pipeline-boundary.md#完成条件)とする。データ更新の運用が安定するまでは、学習・Optuna・バックテストをこのjobへ追加しない。

## 未実施の確認

repositoryだけでは、Azure側のregion対応、権限、Terraform providerの認証、Bundle deploy、serverless job、実費を確認できない。実環境を作った最初のrunで、plan、所要時間、DBU、storage増分、relation件数、再実行、途中失敗時の切替えを記録する。
