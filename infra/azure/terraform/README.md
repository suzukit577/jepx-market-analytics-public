# Azure infrastructure

このTerraform構成は、個人開発用のAzure Databricks Premium workspace、ADLS Gen2、Access Connector、Unity Catalogの5層schema、受け渡し用Volumeを作る。認証情報と`terraform.tfvars`、stateはGit管理しない。

初回はAzure CLIで対象subscriptionへログインし、例をコピーして値を設定する。

```sh
cp terraform.tfvars.example terraform.tfvars
az login
terraform init
terraform fmt -check
terraform validate
terraform plan -out main.tfplan
terraform apply main.tfplan
```

workspace作成後にUnity Catalogが自動設定されるAzure Databricks環境を前提とする。実行者にはAzure resource作成権限、ADLS filesystemをAzure AD認証で作るdata-plane権限に加え、workspace内でstorage credential、external location、catalog、schema、volumeを作る権限が必要である。

この初期構成は学習用の小規模環境で、public network accessを許可する。private endpoint、customer-managed key、複数環境のremote stateは、継続運用または外部利用の要件が確定してから追加する。費用の見落としを避けるため、`monthly_budget_amount`、`budget_start_date`、`budget_contact_emails`を全て設定した場合だけresource group budgetを作る。
