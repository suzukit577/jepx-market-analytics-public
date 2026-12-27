# 実行ガイド

[English](../../guides/getting-started.md) · [文書一覧](../index.md)

## 実行環境

Python 3.13、uv、Node.js 20以降を使う。Node.jsは静的ダッシュボードのJavaScript判定規則をテストするために必要であり、`make check`の必須依存である。

```sh
make sync
make hooks-install
make validate-config
make check
make security
```

`make security`は、Banditで`src/`と`scripts/`を静的検査し、pip-auditで`uv.lock`から同期した第三者依存の既知脆弱性を検査する。ローカルの編集可能パッケージ自身は依存監査の対象外とし、同じコマンドをGitHub Actionsでも実行する。

macOSでLightGBM読込み時にOpenMPが見つからない場合は、`brew install libomp`を一度実行する。Python依存は引き続き`uv.lock`から同期する。

### 2026-12-27 の依存監査

監査で脆弱性を 2 件検出した。この時点で、いずれも PyPI に修正版はなかった。

- [LightGBM 4.7.0](https://github.com/advisories/GHSA-fhjh-xqqj-cjf5) は、不正なテキスト形式のモデルを読み込んで SHAP 値を計算すると、メモリを破損するおそれがある。[予測のテスト](../../../tests/unit/forecasting/test_models.py)では、通常の予測と候補比較の両方で、初期モデルを指定せずに学習し、`pred_contrib=False` で予測することを確認する。
- [Pillow 13.0.0](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) は、ImageMath で整数の除算や剰余を計算すると異常終了することがある。Matplotlib が Pillow に依存している。[図のテスト](../../../tests/unit/presentation/test_figures.py)では公開用 SVG を 14 点生成し、ImageMath の二項演算を呼ぶと失敗する。

[監査スクリプト](../../../scripts/check_dependency_audit.py)は、Pillow 13.0.0 の `CVE-2026-137940` と LightGBM 4.7.0 の `CVE-2026-92786` だけを警告扱いにする。各脆弱性について、期限は日本時間の 2027 年 1 月 31 日までとする。期限内でも `pip-audit` が修正版を報告した場合は、その指摘で監査が失敗する。ほかの脆弱性を検出した場合や監査を完了できなかった場合も失敗する。

確認したのは、上記の予測と図の生成に限られる。修正版が公開されたら `uv.lock` を更新し、`make check` と `make security` を再実行する。

## 公開データの取得

取得対象のファイル名とSHA-256は設定へ固定している。完了年度はファイル全体、進行年度は`source_end`までの元バイト列を照合する。締切後に追記されたコマは解析対象から除くが、締切以前の訂正や形式変更はハッシュ不一致として停止する。

```sh
uv run --locked jepx-market download-jepx configs/sources/jepx-20261003.toml
uv run --locked jepx-market download-price-sensitivity configs/sources/jepx-price-sensitivity-20261003.toml
uv run --locked jepx-market download-interconnector configs/sources/occto-interconnector-20261003.toml
```

連系線潮流はOCCTO公式の一括ダウンロード画面から月単位で取得する。2025年4月から2026年10月3日までで約186万行となる。取得コードは月ごとの元CSVを保存し、16列の形式、5分時刻、区間名、数値、重複、欠測、SHA-256を検査する。

## 公開用ウェアハウス

JEPX一日前市場、価格感応度、OCCTO連系線潮流だけからDuckDBを構築する。この経路には、再取得できないHJKS固定版と公開利用を保留した東京電力データを含めない。

```sh
uv run --locked jepx-market validate-public-market configs/public-market.toml
uv run --locked jepx-market run-public-market configs/public-market.toml
```

実行成果物は`artifacts/public-market-v1-<run_id>/`、日常参照用コピーは`data/public-warehouse/market.duckdb`に作られる。構築後に必須relation、SilverからBronzeへの系譜、30分粒度、Referenceの対応数を検査し、結果を`warehouse_validation.json`へ保存する。全項目が合格したrunだけを日常参照用へ原子的に反映する。層間契約と失敗時の扱いは[メダリオンアーキテクチャ](../design/medallion-architecture.md)を参照する。元データ、DuckDB、実行成果物はGit管理外である。

DuckDB CLIを利用できる場合は、次のように確認できる。

```sh
duckdb data/public-warehouse/market.duckdb
```

```sql
SELECT
    market_interval_start
    , boundary_label
    , average_planned_utilization
    , congestion_state
    , is_congested
    , direction_aligned_price_spread_yen_per_kwh
FROM
    gold.interconnector_market_state
WHERE
    is_analysis_eligible
ORDER BY
    market_interval_start DESC
    , interconnector_code ASC
LIMIT 10
;
```

## DuckDBの確認とGitHub上のカタログ

公開DuckDBの構造、件数、期間、列定義はMarkdownへ生成できる。データ本体をGitへ追加せず、GitHub上でウェアハウスの内容を確認するための集計である。

```sh
make data-catalog
```

出力は`docs/results/data-catalog-v1.md`へ保存される。ファンダメンタルズ拡張を構築した後は`make fundamentals-data-catalog`で別カタログも生成できる。SQLを対話的に試す場合は、DuckDB公式UIを起動する。

```sh
make db-preview
```

ブラウザで`http://localhost:4213`を開き、左側のDatabasesから`market`を選ぶ。市場DBは`READ_ONLY`で接続し、UIのノートブック情報はGit管理外の`data/.preview/`へ分けて保存する。ファンダメンタルズDBを開く場合は`uv run --locked jepx-market preview-db data/fundamentals-warehouse`を使う。初回だけ公式配布元からUI拡張を取得する。終了は起動した端末で`Ctrl-C`を押す。

## リスク計測とバックテスト

全期間の分布比較と、直前365日だけを使う時間順評価は別コマンドとする。

```sh
uv run --locked jepx-market validate-risk configs/risk.toml
uv run --locked jepx-market run-risk configs/risk.toml
uv run --locked jepx-market validate-risk-backtest configs/risk-backtest.toml
uv run --locked jepx-market run-risk-backtest configs/risk-backtest.toml
uv run --locked jepx-market validate-path-risk configs/path-risk-v3.toml
make path-risk
```

バックテストは各評価日の前日までを推定に使う。無条件3方式とEWMAフィルタード・ヒストリカル法は日次VaRを当日の48コマへ、季節・時間帯別ヒストリカル法は6時間帯ごとのVaRを該当する12コマへ適用する。EWMA方式は過去損失を当時の分散で標準化し、推定窓末の分散へ換算してから経験分布を作る。`risk_backtest_summary.json`にはKupiec検定、Christoffersen検定、季節・時間帯・エリア価格分離・東京隣接境界混雑別の超過率を保存する。連系線混雑は事後診断だけに使い、VaRの予測入力には含めない。

`make path-risk`は修正版`path-risk-v3`について、全期間の100,000本の翌日価格曲線シナリオ比較に加え、各評価日の直前365日で5つの生成規則を再校正する。ローリング部分は各評価日・各方式当たり2,000本とし、累積購入損失のVaR・Expected Shortfall、日次超過、48コマ価格区間の被覆を保存する。日別の分布スコア、コマ間相関と高価格日の診断は`path_backtest.csv`、全期間・四半期・季節別集計は`path_period_diagnostics.csv`へ保存する。48コマは1つの評価時点から見た翌日の受渡商品であり、複数日にわたる価格軌跡ではない。公開済み`path-risk-v2`は履歴設定と固定結果として残し、現行コードで同じIDを再利用しない。

## 探索的データ分析と翌日価格予測

EDAと予測は、公開用ウェアハウスのSHA-256を設定へ固定してから実行する。DuckDBが別の構築版に置き換わった場合は、黙って実行せず不一致で停止する。

```sh
uv run --locked jepx-market validate-eda configs/eda.toml
make eda
uv run --locked jepx-market validate-forecast configs/forecast-v2.toml
make forecast
uv run --locked jepx-market validate-rolling-forecast configs/forecast-rolling-v2.toml
make rolling-forecast
```

EDAは分布、季節性、自己相関、スパイク区間、エリア相関を`artifacts/market-eda-v1-<run_id>/`へ保存する。分析期間の最終完全日については、集約前の48コマを`observed_day_price.csv`へ保存し、固定した公開JSONと図から日内変動を確認できるようにする。予測比較は、前日同コマ、前週同コマ、同曜日・同コマ中央値、Ridge、LightGBM、全結合NN（MLP）の6候補を1つの時間順分割で学習する。複数起点比較も同じ6候補を非重複の90日評価期間4回で反復学習し、日次MAE差の移動ブロック・ブートストラップ区間を保存する。全評価予測はGit管理外とし、公開文書には検査済みの集計と上記1日分だけを置く。

MLPもCPUで実行し、GPUは必要ない。モデル数を増やす代わりに、同じ候補を9エリアと複数起点で繰り返し評価する。


## 9エリア比較と表示

同じ市場履歴、時間分割、特徴量で9エリアを比較する。3つの単純基準、Ridge、LightGBM、MLPを全エリアで実行し、地域ごとに候補集合を変えない。各エリア1 MWh購入の5方式・2水準のローリングVaRも同じrunへ集計する。

```sh
uv run --locked jepx-market validate-area-comparison configs/area-comparison-v2.toml
make area-comparison
make figures
make dashboard
```

現行実行は`artifacts/area-comparison-v2-<run_id>/`へ保存する。公開済みv1の集計は`docs/results/area-comparison-v1.json`、説明は[9エリアの予測・リスク比較](../results/area-comparison-v1.md)に履歴結果として固定している。README用SVGは`docs/assets/area-comparison-v1.svg`、ローカルの対話画面は`site/index.html`へ生成する。画面はエリアを切り替えて予測指標とVaR検証を確認でき、外部APIへ接続しない。

## 実験台帳

分析runは不変の成果物を`artifacts/`へ残す。横断検索用のDuckDB台帳は成果物を置き換えず、manifestと全ファイルのSHA-256を検査してから再構築する。

```sh
make experiment-index
make experiment-list
uv run --locked jepx-market compare-experiments artifacts/experiment-registry.duckdb RUN_ID_A RUN_ID_B
```

台帳と元成果物はGit管理外である。スキーマ、破損・未完了runの扱い、比較可能性の限界は[実験管理](../design/experiment-management.md)を参照する。

## 公開ファンダメンタルズ

OCCTO東京需要・ユニット別発電、気象庁東京観測、財務省燃料輸入統計を公式画面から取得し、中核市場DBの検査済みコピーへ追加する。元CSVはGit管理外で、取得元、期間、取得時刻、SHA-256をmanifestへ保存する。

```sh
make acquire-fundamentals
make fundamentals
make fundamentals-data-catalog
make fundamentals-eda
make forecast-fundamentals
uv run --locked jepx-market validate-fundamental-study configs/forecast-fundamental-study-v1.toml
make fundamental-study
uv run --locked jepx-market validate-fundamental-study configs/forecast-fundamental-study-optuna-v1.toml
make fundamental-study-optuna
```

取得は月または年単位の低頻度処理であり、OCCTOユニット別発電の要求間隔は1秒以上に固定する。提供元の画面仕様や利用条件が変わった場合は自動処理を継続せず、[データソース台帳](../../sources/data-sources.md)を先に更新する。

拡張DBは`data/fundamentals-warehouse/market.duckdb`、実行成果物は`artifacts/`へ保存する。構築後に需要24時間、設備日48コマ、Bronze系譜、Gold結合を検査し、合格版だけを原子的に反映する。固定版は約710 MBで、全件再構築と予測比較はいずれも個人用CPUで完了する。

`make forecast-fundamentals`は全ての遅行実績を追加した固定条件との履歴比較を生成する。`make fundamental-study`は、同じ評価日のまま特徴群と表現を分け、各外側学習期間内の3つの時系列起点だけでRidge、LightGBM、MLPの候補条件を選ぶ。候補別内側損失、4つの外側起点別誤差、日次対標本差、95%区間、時間帯・季節・価格局面別誤差、欠測率・分布移動、モデル採用列を1つのrunへ保存する。

`make fundamental-study-optuna`は同じ外側評価を保ったまま、LightGBMとMLPを各20試行のTPEで探索する。Ridgeは1変数の比較なので明示した4点を維持する。Optunaの目的関数は外側学習期間内の3つの内側MAEだけを参照し、外側検証・評価期間を提案や枝刈りへ使わない。既存の手動候補も先頭試行へ含めるため、この実行は固定候補だけで結論した可能性を調べる頑健性検証である。全条件をCPUで再学習するため、通常の`make fundamental-study`より時間を要する。

`oracle_all`は対象日の需要・気象・発電実績を使うため、実運用できない。これは取得済みデータ項目を同日実績として追加した有限標本上の診断であり、理論上の情報価値上限や翌日予報の性能として扱わない。結果は既に確認した期間を再利用する探索的分析である。確認的な採用判断は、設定を凍結した後の未観測期間で行う。

## Persistent Homology分析

日次曲線、予測特徴、14日遅延埋め込み、9エリア月次相関を同じ固定DuckDBから計算する。

```sh
uv run --locked jepx-market validate-topology configs/topology.toml
make topology
```

日次曲線の0次PHとbottleneck距離はGUDHI、点群と距離行列のRips PHはRipser.pyで計算する。全diagramと日次指標は`artifacts/market-topology-v1-<run_id>/`へ保存する。現在の固定版はCPUで約20秒で完了し、GPUは必要ない。欠けた日は補間せず、除外日を`topology_summary.json`へ記録する。[数式と4用途の区別](../design/topology-methodology.md)

## ローカル拡張データ

`configs/warehouse.toml`は、HJKSの固定取得版と東京エリア需給を含むローカル検証用の構成である。HJKSは過去の取得版を再取得できず、東京エリア需給から作る結果は公開しない。この構成が必要な場合だけ次を実行する。

```sh
uv run --locked jepx-market validate-market configs/warehouse.toml
uv run --locked jepx-market run-market configs/warehouse.toml
uv run --locked jepx-market data-status configs/warehouse.toml
```

公開結果に使えるデータとローカル検証だけに使うデータの境界は、[データソースと利用可否](../../sources/data-sources.md)を参照する。
