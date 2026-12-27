# 実験成果物と台帳

[English](../../design/experiment-management.md) · [文書一覧](../index.md)

更新日：2026-10-09

## 実行ディレクトリと実験台帳の役割

分析とWarehouse構築の各実行は、入力版、設定、環境、計算結果を`artifacts/<run-id>/`へ保存する。再現には実行ディレクトリ内のファイルを使い、実験台帳は複数の実行を検索・比較するための索引として生成する。台帳を更新しても、実行ディレクトリ内のファイルは変更しない。

実験台帳はメダリオンアーキテクチャの新しい層ではない。Bronze、Silver、Reference、Goldは市場データの変換段階を表し、実験台帳はそれらを入力にした実行の条件と出力を横断して参照する。市場データの層間契約は[メダリオンアーキテクチャ](medallion-architecture.md)、バッチの更新・復旧手順は[データ更新と復旧](../guides/operations.md)を参照する。

## 変更しない実行成果物

実行IDは、分析または構築ID、UTC開始時刻、乱数suffixから作る。再実行は新しいIDを発行し、既存の完了結果を上書きしない。各パイプラインは、設定、環境、要約、表形式の結果等を書き出し、最後に`run.json`を作成する。

`run.json`には実行ID、完了時刻と直下にある各成果物のSHA-256を記録する。新しい共通ライフサイクルを使う実行では、開始時刻と所要時間も記録する。旧形式に開始時刻がない場合は推測で補わず、`NULL`として索引化する。`environment.json`にPython sourceごとのSHA-256がある場合は、ファイル名とhashを順序固定で連結し、1つの`source_digest`へ集約する。Git commitとdirty状態は既存metadataに記録されている場合だけ使い、台帳作成時にGitコマンドを実行して補完しない。

台帳作成時は、manifestが宣言した全成果物を実ファイルから再度hash化する。次の状態を区別する。

| 状態 | 判定 |
| --- | --- |
| `complete` | `run.json`があり、完了時刻、ファイル一覧、SHA-256と既知の構造化成果物が整合する |
| `incomplete` | 実行ディレクトリはあるが`run.json`がない、または完了時刻がない |
| `corrupt` | manifestを読めない、実行IDが一致しない、成果物の欠落・追加・hash不一致がある、既知形式を解析できない、危険な参照がある |

manifest内の成果物名は実行ディレクトリ直下の相対名だけを許す。親ディレクトリへの参照、絶対パス、symlink、入れ子のディレクトリは追跡しない。未知のファイル形式は内容を解釈せず、相対名、形式、byte数とhashだけを登録する。TOML、環境JSON、要約JSON、metrics CSVは検索用に解析するが、端末の絶対パスと認証情報を示す名前の値はパラメーターや指標の次元へ保存しない。

## DuckDBのテーブル

ローカル台帳は次の4表で構成する。

| テーブル | 1行の粒度と主キー | 主な内容 |
| --- | --- | --- |
| `experiment_run` | 1実行、`run_id` | 種別、状態、開始・完了時刻、入力DB・設定・source・manifestのhash、seed、対象期間、既存Git metadata |
| `experiment_artifact` | 1実行・1ファイル、`run_id, relative_path` | 形式、byte数、実測・宣言SHA-256、照合状態 |
| `experiment_parameter` | 1実行・1出所・1設定名 | ドット区切りの設定名と、文字列・数値・真偽値を分けた値 |
| `experiment_metric` | 1実行・1出所・1観測行・1指標 | 指標名、比較次元のJSON、有限な数値 |

要約JSONは数値の葉を階層付きの指標名へ変換する。`*metrics.csv`はモデル、エリア、評価起点等の識別列を`dimensions_json`へ残し、数値列を指標へ変換する。設定値と評価指標を分けることで、同じ設定を使った実行の抽出と、同じ定義を持つ指標の比較を別々に行える。

台帳は全表を1つのトランザクションで削除・再投入する。途中で失敗した場合は直前の台帳を残し、同じ成果物を再索引しても重複行を作らない。DuckDBには同一トランザクション内で子表と親表を全置換する際の外部キー制約上の制限があるため、DDLには外部キーを置かず、走査済みの実行から4表を同時に作る書込み境界で参照整合性を保つ。

## 操作

全実行をhash検証し、台帳を再構築する。

```sh
make experiment-index
```

保存先は`artifacts/experiment-registry.duckdb`である。全実行の一覧は次で確認する。

```sh
make experiment-list
```

状態または実行種別で絞る場合はCLIを直接使う。

```sh
uv run --locked jepx-market list-experiments \
  artifacts/experiment-registry.duckdb \
  --status corrupt

uv run --locked jepx-market list-experiments \
  artifacts/experiment-registry.duckdb \
  --run-type price-forecast-v1
```

2つの実行で共通する指標は、実行IDを明示して比較する。

```sh
uv run --locked jepx-market compare-experiments \
  artifacts/experiment-registry.duckdb \
  <left-run-id> \
  <right-run-id>
```

各コマンドはJSONを標準出力へ返す。台帳が失われた場合は実行成果物から再構築し、台帳のDuckDB自体には復旧を依存させない。

## 指標比較の範囲

実行 $r$ の指標キー集合を $\mathcal K_r$ とする。1つのキー $k\in\mathcal K_r$ は、出所となる成果物名、指標名、正規化した比較次元JSONの組である。左の実行を $L$ 、右の実行を $R$ とすると、比較対象は共通集合だけに限定する。

```math
\mathcal K_{L,R}
=
\mathcal K_L\cap\mathcal K_R.
```

$k\in\mathcal K_{L,R}$ の値を $m_k^{(L)},m_k^{(R)}\in\mathbb R$ とし、出力する差と相対差を次で定義する。

```math
\Delta_k
=
m_k^{(R)}-m_k^{(L)},
\qquad
\rho_k
=
\frac{\Delta_k}{\lvert m_k^{(L)}\rvert}.
```

基準値 $m_k^{(L)}=0$ では相対差を定義せず、`null`を返す。同じキーが1つの実行内で重複した場合は、次元不足による誤対応を避けるため比較を停止する。片方だけに存在する指標は出力しない。

この比較は値の対応付けであり、有効性の判定ではない。指標ごとに小さい方がよいか、入力DB、特徴量、評価期間と標本が一致するか、差が統計的に不確実性を超えるかは判断しない。分析上の主比較、信頼区間と判定規則は[評価設計と判定規則](evaluation-design.md)に従う。ファイル名や指標名を変更した実行を意味だけで自動対応させることもない。

## Git管理外に置く理由

`artifacts/`には全予測、モデル固有の出力、DuckDB、ローカル検証用入力に依存する結果が含まれ得る。実験台帳もそれらの存在とhashから再生成するローカル索引であり、公開可能な成果物だけを表すDBではない。バイナリDBをGitへ追加すると、差分をレビューできず、実行のたびに履歴を増やし、複数環境のローカル実行を1つの台帳へ誤って混ぜる。

このため`artifacts/`と`experiment-registry.duckdb`はGit管理外とする。公開リポジトリには、台帳の構築コード、テスト、設計、固定条件から選んだ集計結果だけを置く。公開結果に採用できるかは台帳の`complete`状態だけで決めず、入力データの利用条件と分析時点を別途確認する。
