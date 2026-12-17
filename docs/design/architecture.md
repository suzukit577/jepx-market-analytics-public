# 実装構成

更新日：2026-10-16

この文書はコードの責務と依存方向を定義する。リポジトリの目的、分析ごとの入力・処理・公開出力、読者別の入口は[リポジトリマップ](../overview/repository-map.md)を正本とする。

## リポジトリ構成

Git管理する主要なディレクトリと設定ファイルは次のように配置する。

```text
.
├── .github/
│   └── workflows/             GitHub Actionsの品質検査
├── configs/
│   └── sources/               分析条件と固定した入力版の設定
├── data/
│   └── README.md              Raw、DuckDB、生成物の保存規則とGit境界
├── docs/
│   ├── adr/                   重要な設計判断
│   ├── assets/                公開文書から参照する固定図
│   ├── design/                実装中の技術仕様と数理定義
│   ├── guides/                環境構築と実行手順
│   ├── overview/              分析範囲とデータフロー
│   ├── reference/             規約、決定一覧、ロードマップ
│   ├── sources/               データソースと利用条件の調査
│   └── results/               条件を固定した分析結果
├── infra/
│   └── azure/terraform/       Azure・Databricks・Unity CatalogのIaC
├── databricks/
│   └── resources/             Declarative Automation Bundleのjob定義
├── scripts/                   独立した監査とリポジトリ保守
├── src/
│   └── jepx_market_analytics/ 実行時に使うPythonパッケージ
├── tests/
│   ├── integration/           CLIとパイプラインの結合検証
│   └── unit/                  領域別の単体・契約検証
├── Makefile                   開発・分析コマンドの入口
├── databricks.yml             Databricks bundleの入口
├── pyproject.toml             パッケージ、依存関係、ツール設定
└── uv.lock                    固定した依存関係
```

Rawデータ、DuckDB、実行成果物、静的サイトはローカルで生成し、Git管理には含めない。保存先と生成手順は[データフロー](../overview/data-flow.md)と[実行ガイド](../guides/getting-started.md)を正本とする。

## 成果物境界

| 段階 | 保存先 | Git管理 | 役割 |
| --- | --- | --- | --- |
| 実行条件 | `configs/` | 対象 | 入力版、期間、モデル、評価条件を固定する |
| 元データと分析DB | `data/` | `README.md`以外は対象外 | Raw、層別DuckDB、ローカル実験台帳を保持する |
| 実行単位の詳細 | `artifacts/` | 対象外 | 予測値、指標、設定、環境、完了manifestを変更せず保持する |
| 公開結果 | `docs/results/` | 対象 | 結論、条件、固定JSON・CSV、来歴をレビュー可能にする |
| 公開図 | `docs/assets/` | 対象 | 固定結果から再生成できるSVGを文書へ埋め込む |
| 静的画面 | `site/` | 対象外 | 同じ公開結果をPlotlyで閲覧する |
| 配布物 | `dist/` | 対象外 | sdistとwheelを検証時に生成する |

公開文書は`artifacts/`を直接参照しない。公開対象に選んだ要約を`docs/results/`へ固定し、入力版、設定、実行ID、成果物ハッシュを個別レポートに残す。これにより、詳細なローカル成果物と、GitHubでレビューできる公開成果物を分ける。

## パッケージ構成

```text
src/jepx_market_analytics/
├── core/        エリア識別子、市場カレンダー、設定の共通型、成果物runとハッシュ
├── data/        公式データの取得、読み込み、形式検査
├── warehouse/   DuckDBの構築、集計、カタログ、読み取り専用プレビュー
├── analytics/   市場因子の計算、共通市場フレーム、探索的データ分析
├── forecasting/ 時間順特徴量、予測モデル、旧方式の位相特徴、評価
├── topology/    日次曲線PH、類似日、予測への追加効果、遅延埋め込み、エリア構造
├── risk/        損失系列、VaR、Expected Shortfall、検定
├── studies/     複数領域を組み合わせる固定条件の横断分析
├── experiments/ 実行成果物の検査、検索用DuckDB、共通指標のrun間比較
├── presentation/ 固定結果から静的ダッシュボードを生成
└── cli.py       コマンドの登録と終了コード
```

`core/calendar.py`は内閣府祝休日とJEPX公表の先渡昼間型商品受渡除外日を統合する市場カレンダーの正本である。固定した公式祝休日CSVとJEPX年度公開スケジュールから正規化した非週末除外日は、`resources/`へ出典、変換、hashとともに同梱する。`forecasting/`と`topology/`は同じ需要側暦列を参照し、先渡受渡可否は将来の先渡分析用に別列で保持する。

取得、保存、分析を分けているのは、データ取得方法を変えても数理計算を直さずに済み、計算方法を増やしても元データの読み込みを重複させないためである。warehouse内の層、層間処理、品質検査と公開手順は[メダリオンアーキテクチャ](medallion-architecture.md)を正本とする。

`data/`の網羅Raw取得は、提供元ごとに`jepx_archive.py`、`occto_archive.py`、`jma_archive.py`へ分け、`public_archive.py`は取得順の調整だけを担う。提供元ごとに画面上限、文字コード、履歴とスナップショットの区別、schema検査、更新周期が異なるためである。元バイト列の排他的作成、SHA-256、取得記録は`raw_snapshot.py`へ集約し、既存のファンダメンタルズ取得も同じ不変Raw契約を使う。

`experiments/`は各分析領域へ依存せず、`core/artifacts.py`が確定した共通manifestと実行ディレクトリだけを読む。成果物を変更せず、状態、hash、設定、指標をローカルDuckDBへ正規化する。台帳の行粒度、再構築と比較の契約は[実験成果物と台帳](experiment-management.md)を正本とする。

ファンダメンタルズ増分価値分析は、既存の固定予測比較を分岐で肥大化させず、`forecasting/`内で次の責務へ分ける。

```text
forecasting/
├── fundamental_study_config.py    レシピ、候補条件、内側・外側分割の設定契約
├── fundamental_recipes.py         利用可能時点別の特徴集合と派生表現
├── fundamental_candidate_models.py Ridge、LightGBM、MLP候補の適合と外側再学習
├── fundamental_optimization.py    Optuna探索空間と内側目的関数の実行
├── fundamental_selection.py       内側時系列起点による候補の採点と選択
├── fundamental_contracts.py       起点別予測、損失、診断の型付き出力契約
├── fundamental_diagnostics.py     対標本区間、局面別誤差、分布移動
├── fundamental_study.py           外側起点、レシピ、モデルの実行順
└── fundamental_study_pipeline.py  固定DuckDBの読込みと不変runの永続化
```

特徴レシピはモデル実装へ依存せず、候補選択は外側評価指標の集計へ依存しない。Optuna依存は`fundamental_optimization.py`へ限定し、手動候補と探索候補は同じ候補学習関数を通る。診断は学習を行わず、確定した予測と特徴配列から再計算できる。pipelineは個別の数理処理を持たず、設定、入力、成果物manifestをつなぐ。この境界により、特徴定義、探索方式、モデル候補、推測統計、保存形式の変更を別々に検査できる。

`warehouse/`では、独立したschema、永続化、Gold変換、検査またはカタログを持つ機能群をサブパッケージへまとめる。現在は次の構成とする。

```text
warehouse/
├── interconnector/  境界定義、5分値の保存、30分集約、市場状態と集計
├── fundamentals/    需要・発電・気象・燃料を加える拡張DB、検査、カタログ
├── catalog.py       中核市場DBのカタログ生成
├── catalog_contracts.py 2種類のカタログで共有するrelation契約
├── market_catalog_relations.py 中核市場カタログのrelation一覧
├── delta_export.py  検査済みDuckDBからhash付きParquet受け渡し版を作る
├── databricks_publish.py  Volume上の受け渡し版を版管理Delta表へ公開する
├── pipeline.py      ローカル利用を含む市場DBの実行フロー
└── validation.py    中核市場DBの層間契約検査
```

市場、価格感応度、停止情報、エリア需給の各モジュールは、中核構築から直接使う少数の永続化・Gold・集計処理であるため、現時点ではサブパッケージを増やさない。機能ごとに独立したschema、公開手順、検査が増えた場合にサブパッケージ化を再検討する。

## 依存方向

```mermaid
flowchart LR
  D[data] --> C[core]
  W[warehouse] --> C
  W --> D
  A[analytics] --> C
  A --> D
  F[forecasting] --> C
  F --> A
  T[topology] --> C
  R[risk] --> C
  R --> D
  R --> A
  S[studies] --> C
  S --> D
  S --> A
  S --> F
  S --> R
  X[experiments] --> C
  P[presentation]
  CLI[CLI] --> D
  CLI --> W
  CLI --> A
  CLI --> F
  CLI --> T
  CLI --> R
  CLI --> S
  CLI --> X
  CLI --> P
```

`core`は他の領域へ依存しない。JEPXの9エリア識別子は`core/areas.py`だけで定義し、取得、分析、TDA、warehouseで同じ順序を参照する。`core/artifacts.py`はrun ID、開始・完了時刻、設定・依存・Git参照の保存、成果物ハッシュ、完了manifestの契約を持ち、個別pipelineは計算結果と固有metadataだけを渡す。`data`は市場、連系線、需要、発電、気象、燃料を含む公式データの取得と検査までを担当し、分析コードを参照しない。HTTPS取得の間隔、timeout、再試行は`data/http.py`を共通境界とする。`analytics`は検査済み市場データの共通フレーム、因子、探索的集計を担当する。`forecasting`は時間順の特徴量、予測モデル、初回比較で使った日次状態点群の位相特徴、評価を担当し、`forward.py`は確認的評価の凍結と1回限りの採点境界を持つ。`topology`は入力とfiltrationが異なる4用途を独立した契約で扱い、日次曲線PHの要約だけを、予測への追加効果を測る専用分析へ渡す。`topology/pipeline.py`は4用途の計算順序、`topology/artifacts.py`は表形式の出力契約、要約、永続化を担当する。`risk`は市場因子を損失へ換算し、ローリング検証と翌日価格曲線シナリオ生成を行う。`studies`は、9エリア比較のように複数領域の公開インターフェースを固定条件で組み合わせ、個別アルゴリズムを持たない。`warehouse`は保存、集計、データカタログ、読み取り専用プレビューを担当し、`pipeline.py`の共通ビルドへ公開・ローカルprofileの差だけを渡す。`experiments`は領域固有のモデルを参照せず、完了・未完了・破損runを判定し、実行条件と有限な数値指標を検索用に索引化する。`pruning.py`は公開参照と最新版を保護した完了runの整理計画を担当する。`presentation`は固定済みの公開結果と利用可否文書だけを読み、取得・分析処理へ依存しない。公開文書用の市場EDA、市場状態、予測、ファンダメンタルズ、リスク、TDA図は入力契約と変更理由が異なるため個別moduleへ分け、`figure_style.py`でMatplotlibの表示規則、`figure_output.py`でSVG保存とアクセシビリティ契約を共有し、`figures.py`は一括生成だけを担当する。ファンダメンタルズ増分価値図は`fundamental_value_models.py`で固定JSONを検査し、`figure_fundamental_value.py`で描画する。分析フローはデータ座標を持たない概念図として`figure_overview.py`で直接SVGを構成する。ダッシュボードのPlotly資産は`builder.py`がサイトへ同梱し、9エリア比較の対話処理は専用JavaScriptへ分ける。

クラウド連携も`warehouse`の保存境界に置く。`delta_export.py`はDatabricksへ依存せず不変のParquet版を作り、`databricks_publish.py`はPySpark runtimeだけに依存してDelta履歴表と現在版viewを更新する。取得や分析のロジックを外部integrationへ複製しない。

この依存方向はテストで確認している。ルートの`cli.py`にはコマンド登録と共通の例外処理だけを置き、各コマンドの処理は担当パッケージに残す。

## モデル追加時の原則

新しい手法は、既存の市場因子と時間順の評価期間を使える形で追加する。実行結果には、入力データの版、推定期間、評価期間、特徴量、欠損処理、乱数シード、比較対象を残す。

共通化は、同じ形の実装が2つ以上できてから行う。将来の利用可能性だけを根拠として、基底クラスや空のインターフェースを導入しない。

`runner.py`は通常分析、9エリア比較、複数起点比較で共通するRidge、LightGBM、MLPの起動と特徴量条件の切替えを担当する。`models.py`は線形回帰と勾配ブースティング、`neural.py`はMLPの構造と予測の呼出し口を持つ。学習期間だけを使う標準化、pinball loss、早期終了、最適化手法は`neural_training.py`へ集約する。全ての対象エリアと評価起点が同じモデル実装を通り、比較経路ごとの候補分岐を持たない構成とする。

## Module 境界とコメント

Module の行数は複雑性を調べる弱い signal であり、合否条件ではない。300 行未満は通常の範囲、300–500 行は凝集していれば許容する。500 行を超えた場合も、変更理由、分岐、state、dependency が増えているかを確認してから、分割による file 間移動と比較する。

分割は、market data、warehouse、analytics、risk、presentation、外部 integration、persistence、独立 algorithm、dependency、lifecycle、test boundary 等、変更理由が異なる場合に行う。時刻、単位、情報集合、目的関数、制約、評価期間等、数式と data contract を一緒に確認する要素は局所化する。行数だけを減らす中継 module、単一用途の factory・interface・wrapper は作らない。Review finding は LOC だけでなく、具体的な coupling、循環、test 困難、重複した invariant、変更影響を evidence とする。

モジュール、クラス、本番コードの関数には日本語のdocstringを付ける。通常コメントには、時刻や単位の扱い、情報漏洩を防ぐ条件、数式の選択理由など、コードからは分からない判断を書く。処理を日本語で言い直しただけのコメントは加えない。

## 実装ごとの構成レビュー

コードを変更するときは、機能の実装と構成の確認を同じ作業として扱う。新しいディレクトリやモジュールを機械的に増やすのではなく、実装前と実装後に次の手順で責務の境界を確認する。

1. 実装前に、変更内容を受け持つパッケージとモジュール、直接の依存先、利用元を特定する。新規モジュールが必要な場合は、既存モジュールに置くと複数の変更理由が混在することを説明できるか確認する。
2. 実装後にGit差分と周辺のツリーを読み、変更したモジュールと隣接モジュールを次の4区分で判定する。
   - `KEEP`：責務と変更理由が1つのまとまりにあり、依存方向、データ契約、テストの境界も一致している。
   - `MOVE`：責務はまとまっているが、配置先のパッケージがその責務を所有していないか、依存方向に反している。
   - `MERGE`：中継だけのモジュール、1か所からしか使わない薄いラッパー、同じ不変条件を重複して持つモジュール等があり、分離による読み取りコストが責務を分ける効果を上回る。
   - `SPLIT`：独立して変わる責務、外部依存、永続化、アルゴリズム、ライフサイクルまたはテスト境界が同居し、変更影響や不変条件を局所化できない。
3. `MOVE`、`MERGE`または`SPLIT`と判断した箇所は、要求の範囲内で再構成してから同じ観点で再確認する。同じ変更で安全に完了できない広範な移行は、具体的な問題、保留理由、追跡先を記録する。
4. インポート、公開インターフェース、設定、文書、テストを新しい境界に合わせ、Ruff、mypy、pytest、パッケージのビルドを実行する。
5. 完了報告またはプルリクエストへ、対象範囲、最終判定、構成を維持または変更した理由を簡潔に記録する。

局所的な変更では変更モジュールと直接の依存先・利用元を確認する。新しいパッケージの追加、複数パッケージをまたぐ変更、共通層への変更では、依存方向に関係するパッケージ全体まで範囲を広げる。行数は調査対象を見つけるために使い、単独では`MOVE`、`MERGE`または`SPLIT`の根拠にしない。

### 抽象化の確認項目

抽象化の目的は、ファイル数を減らすことではなく、1つの仕様変更を1つの正本へ閉じ込めることである。構成レビューでは、現在の差分だけでなく、同じ業務上の変更を次に行うときに修正が必要になる箇所を具体的に想定し、次を確認する。

1. **用語と不変条件の正本**：エリア識別子、単位、時刻、列名、数式、既定値、モデル一覧等を複数箇所で定義しない。複数領域で共有する定義は、依存方向上もっとも低い共通層へ置く。
2. **同じ処理の実行経路**：同じモデル群やアルゴリズムを異なる分析条件で使う場合は、共通の実行経路へ明示的な条件を渡す。引数構築、分岐、結果整形を分析ごとに複製しない。
3. **横断的なライフサイクル**：run ID、開始・完了時刻、hash、manifest、原子的な公開等、すべての実行が守る契約は共通化する。分析固有のmetadataや判断まで共通層へ押し込まない。
4. **計算と副作用の境界**：純粋な計算、外部取得、永続化、表示は、変更理由またはテスト方法が異なる場合に分ける。呼出し順だけを持つpipelineと、表形式への変換や保存を担うartifact処理を同じ理由で変更させない。
5. **意図的な契約の重複**：公開成果物や表示層のような信頼境界では、上流の内部型を直接共有せず、入力schemaを境界側でも検証することがある。この重複は検証責任と依存を切るための設計として記録し、単なる重複実装と区別する。
6. **抽象化の根拠**：共通化は、2つ以上の実在する利用箇所、または複数実行が必ず守る不変条件を根拠とする。将来用途だけを理由に基底クラス、factory、空のinterface、引数を転送するだけのwrapperを作らない。
7. **テストの境界**：正本へ集約した定義やライフサイクルは共通契約としてテストする。各利用元では、その契約を再実装したテストを増やさず、分析固有の入力、分岐、成果物だけを確認する。

同じ仕様変更で同じ列挙、式、既定値または分岐を2箇所以上直す必要がある場合は、`MERGE`または`MOVE`の候補とする。独立して変更できる計算と永続化が同居している場合は`SPLIT`の候補とする。一方、信頼境界をまたぐ検証schemaや、異なる数理的意味を持つ類似処理は、理由を記録したうえで`KEEP`とする。名前やコード形状の類似だけでは共通化しない。

## SQL

埋め込みSQLは[SQLコーディング規約](../reference/sql-style.md)に従う。値はプレースホルダーへ結び付け、SQL文字列へ連結しない。
