# JEPX Market Analytics

This independent study tests how well public data can predict prices for the 48 half-hour intervals in Japan’s day-ahead electricity market. In a [backtest for Tokyo](docs/results/price-forecast-rolling-v1.md) from 29 September 2025 to 23 September 2026, three models had lower mean absolute errors than a forecast that used the previous day’s price for each interval.
A [separate backtest](docs/results/path-risk-v3.md) measured how much more it cost to buy 1 MWh in each interval than on the previous day. The increase exceeded the daily Ornstein–Uhlenbeck model’s 95% threshold on 74 of 368 days (20.11%, compared with the expected 5%). These historical results do not establish future performance or constitute trading advice. [Dashboard in Japanese](https://suzukit577.github.io/jepx-market-analytics-public/) · [Data sources and terms](docs/sources/data-sources.md)

JEPX一日前市場で、過去の価格や約定量から翌日の48コマの価格をどこまで予測できるかを調べます。毎コマ1 MWhずつ買うと仮定し、1日分の購入費が前日よりどれほど増える可能性があるかも検証します。公式データの取得、DuckDBへの保存、価格予測、リスク計測、図表の作成はすべて手元のPCで実行できます。

東京エリアの360日分を比較すると、3つの学習モデルはいずれも、前日の同じコマの価格をそのまま使う予測より平均絶対誤差が小さくなりました。購入費の増加額を別に検証したところ、日次OUモデルの95%上限を超えた日は368日中74日（20.11%）で、想定の5%を上回りました。点予測の改善が損失の見積もりにも役立つかは未検証です。[分析の範囲と前提](docs/overview/project.md#主題と中心の問い)で、2つの検証の関係を説明しています。

個人で行った非公式の分析です。日本卸電力取引所（JEPX）、電力広域的運営推進機関（OCCTO）、気象庁、財務省をはじめ、各データ提供機関とは提携・協力関係にありません。公表データを加工して作成したレポートと図には、それぞれ出典を示しています。

扱うのは公開情報に限ります。特定の事業者のポジション、契約、費用、設備制約、ヘッジは推定しません。コードと成果物の場所は[リポジトリマップ](docs/overview/repository-map.md)、主な結論は[分析結果](docs/results/README.md)から確認できます。

## クイックスタート

Python 3.13、[uv](https://docs.astral.sh/uv/)、makeを使用します。`make check`でダッシュボードの判定規則をテストする場合はNode.js 20以降も必要です。

### 同梱の分析結果を見る

[分析ダッシュボードをブラウザーで開く](https://suzukit577.github.io/jepx-market-analytics-public/)。翌日価格曲線と日次VaRは[コマ間の相関を反映したv3](docs/results/path-risk-v3.md)を表示します。

次の手順で`docs/results/`の固定結果からダッシュボードを生成し、`site/index.html`をブラウザーで開きます。市場データの取得やモデルの再学習は不要です。

```sh
git clone https://github.com/suzukit577/jepx-market-analytics-public.git
cd jepx-market-analytics-public
make sync
make dashboard
```

### 元データから分析を再実行する

同梱したv1の価格予測は祝休日の特徴量を追加する前の結果です。市場系列を使うモデルの入力は48列から50列に、外部の実績値も使うモデルでは75列から77列に変わりました。学習条件も異なるため、現行コードで再学習してもv1の数値は再現できません。[比較条件と限界](docs/design/forecast-methodology.md)を参照してください。

同じディレクトリで、[JEPX](https://www.jepx.jp/)の一日前市場価格・価格感応度と[OCCTOの連系線潮流](https://www.occto.or.jp/institution/keitoujouhou/)を取得します。対象は2026年10月3日までです。認証は不要で、元ファイルはGit管理外の`data/raw/`に保存します。訂正などで固定したハッシュと一致しない場合は処理が止まります。[取得条件と加工結果の公表範囲](docs/sources/data-sources.md)を確認してください。

```sh
make validate-config
uv run --locked jepx-market download-jepx configs/sources/jepx-20261003.toml
uv run --locked jepx-market download-price-sensitivity configs/sources/jepx-price-sensitivity-20261003.toml
uv run --locked jepx-market download-interconnector configs/sources/occto-interconnector-20261003.toml
uv run --locked jepx-market run-public-market configs/public-market.toml
uv run --locked jepx-market run-risk configs/risk.toml
uv run --locked jepx-market run-risk-backtest configs/risk-backtest.toml
make data-catalog eda forecast rolling-forecast topology path-risk
make area-comparison figures dashboard experiment-index
```

中核DBは`data/public-warehouse/market.duckdb`、実行成果物は`artifacts/`、静的画面は`site/index.html`に生成され、いずれもGit管理外です。`make db-preview`で市場DBを読み取り専用で確認できます。拡張データの取得、実行時間、復旧方法は[実行ガイド](docs/guides/getting-started.md)と[運用ガイド](docs/guides/operations.md)に記載しています。

## このリポジトリが提供するもの

| 成果物 | 内容 | 確認する場所 |
| --- | --- | --- |
| データ基盤 | 公式データの取得、版固定、品質検査、RawからGoldまでの変換 | [データフロー](docs/overview/data-flow.md)・[Goldデータモデル](docs/design/gold-data-model.md)・[データカタログ](docs/results/data-catalog-v1.md) |
| 分析と検証 | 市場構造の集計と、翌日予測・VaR・価格曲線を過去のデータで時間順に評価する処理 | [分析結果](docs/results/README.md)・[評価設計](docs/design/evaluation-design.md) |
| 公開成果物 | 結論、図、固定JSON・CSV、実行ID、設定SHA-256と入力フィンガープリント | `docs/results/`・`docs/assets/` |

![公開データから固定分析結果までの流れ](docs/assets/analysis-overview-v1.svg)

## 分析の構成

| 目的 | 確認する必要があること | 見るもの | この結果から言えること |
| --- | --- | --- | --- |
| 全国共通の変動と地域固有の価格差を分ける | 同じ30分軸で連系線状態と価格分離が対応するか | 状態別率・価格差。[市場EDA](docs/results/market-eda-v1.md)・[市場状態](docs/results/interconnector-market-state-v1.md) | 地域差は例外ではなく、連系線状態は価格差を整理する記述軸になる。因果効果は識別しない |
| 公開市場履歴による翌日48コマ予測の追加価値を測る | 地域や評価起点を変えても単純基準からの改善が残るか | MAE・区間被覆。[9エリア比較](docs/results/area-comparison-v1.md)・[複数起点比較](docs/results/price-forecast-rolling-v1.md) | 3学習モデルは前日同コマを上回った。候補変更後の同一期間再分析なので、順位の確認には将来期間が必要 |
| 損失分布と価格曲線生成の仮定を比較する | 過去の評価期間で裾の頻度・大きさ・依存を再現できるか | VaR・Expected Shortfall・超過診断・分布スコア。[VaRバックテスト](docs/results/risk-backtest-v1.md)・[価格曲線](docs/results/path-risk-v3.md) | v3でOUの依存を修正しても日次VaRの校正不良が残る。平均分布スコアと裾の適合を分けて判断する |
| 公開市場要因と位相特徴の増分価値を調べる | 特徴群、モデル条件、評価期間を分けても市場履歴モデルを改善するか | 相関・対標本損失差。[市場要因EDA](docs/results/fundamentals-eda-v1.md)・[増分予測価値](docs/results/fundamental-predictive-value-v1.md)・[TDA](docs/results/market-topology-v1.md) | 全遅行実績と派生特徴は3モデルで悪化。需要・気象の一部は差を区別できず、予報入力での将来検証候補として残る |

各分析で分かることとその限界は[分析の範囲と前提](docs/overview/project.md#プロジェクトの構成)で説明しています。入力データから計算結果までコードを追うには[リポジトリマップ](docs/overview/repository-map.md)を参照してください。数式と固定したパラメータは[分析設計](docs/design/analysis-design.md)、[予測方法論](docs/design/forecast-methodology.md)、[リスク計測の定義](docs/design/risk-methodology.md)に記載しています。

## 主な分析結果

### 市場構造

全国共通価格だけでは、エリア別の価格エクスポージャーを十分に表せません。61,536コマの市場履歴では9エリアの価格水準に差があり、2025年4月1日以降の13境界では、容量を確認できた255,436行について分析上の混雑時に価格分離率68.5%、非混雑時に6.0%となりました。利用可能容量0の7,148行はどちらにも含めません。同時点の関係であり、因果効果ではありません。

![JEPX一日前市場の1日48コマと月平均システムプライス](docs/assets/market-eda-v1.svg)

### 翌日価格予測

東京の2025年9月29日から2026年9月23日を重複しない90日ずつに分けると、4期間すべてで3モデルの平均絶対誤差（MAE）が前日同コマ基準を下回りました。360日全体では、基準が3.058円/kWh、MLPが2.478円/kWh、Ridgeが2.510円/kWh、LightGBMが2.555円/kWhでした。

この比較では、結果を一度見た期間で候補と再学習手順を変更しています。v1ではMLPが条件付き中央値、RidgeとLightGBMが条件付き平均を推定しており、学習の目的も異なります。モデル間の差は検定していないため、将来もMLPが最良とは判断できません。市場価格の利用可能時刻は受渡日0時と仮定しており、当時の公表時刻や訂正前の値は復元していません。

現在のコードは、内閣府の固定祝休日スナップショットとJEPX公表の先渡昼間型商品受渡除外日を統合した[市場カレンダーマスタ](docs/design/market-calendar.md)を使います。先渡カレンダーをスポット休場日とは扱いません。v1の予測値は追加前の履歴結果として維持し、祝休日特徴は次回再実行と前向き評価から適用します。

![翌日価格予測の複数起点比較](docs/assets/forecast-rolling-v1.svg)

公開ファンダメンタルズは需要・気象・発電を分け、Ridge、LightGBM、全結合NNの条件を各外側学習期間内で選び直しました。東京の非重複90日評価を4回集約すると、全遅行実績と派生特徴は3モデルすべてでMAEの悪化を支持しました。LightGBMの前週実績proxy、需要、気象は市場履歴との差を区別できず、期間別には改善例もあります。したがって一律に無効とはせず、翌日予報・計画値を取得できた場合の将来検証候補として残します。

![公開ファンダメンタルズの増分予測価値](docs/assets/fundamental-predictive-value-v1.svg)

### リスク検証

VaRの超過率が想定値に近いだけでは、リスクモデルが妥当とは判断できません。東京エリア1 MWh購入のローリング検証では、EWMA法の95%超過率は想定5%に対して5.11%でしたが、超過は時間的に集中しました。同日48コマで同じ閾値を共有するため、コマ単位のKupiec・Christoffersen p値は参考値であり、形式的な採否には使いません。翌日48コマの日次VaRではEWMA再標本化の95%超過率は4.08%、加法再標本化は6.25%でした。日次OUのコマ間innovation共分散を修正したv3では、95%日次VaR超過率は20.11%となり、想定5%を大きく上回りました。平均分布スコアが最小でも裾の校正不良が残ります。

修正前後の対応と季節・期間別の診断は[価格曲線シナリオv3](docs/results/path-risk-v3.md)を参照してください。

## 補助分析

| 対象 | 結果 | 解釈 |
| --- | --- | --- |
| 公開ファンダメンタルズ | 全遅行実績と派生特徴は3モデルで悪化。LightGBMの需要・気象などは差を区別できなかった | 遅行実績の結果を翌日予報の性能や因果寄与へ読み替えない |
| Persistent Homology | 通常の曲線統計への追加で翌日最大価格のMAEが0.306円/kWh、スパイク分類のBrier scoreが0.0358悪化した | 現在の前処理では予測上の追加価値を支持しない |

## 成果物と再現性

| パス | 内容 | Git管理 |
| --- | --- | --- |
| `configs/` | 入力版、期間、モデル、評価条件 | 対象 |
| `docs/results/` | 公開レポートと固定JSON・CSV | 対象 |
| `docs/assets/` | 固定結果から生成したSVG | 対象 |
| `data/` | Rawと検査済みDuckDB | `README.md`以外は対象外 |
| `artifacts/` | 予測値、指標、設定、環境、完了manifest | 対象外 |
| `site/` | Plotlyを同梱した静的ダッシュボード | 対象外 |

取得バイト列からGoldまでを層別に保存し、検査に合格した版だけを通常参照先へ原子的に反映します。各実行には入力版、設定、乱数シード、環境、成果物ハッシュを記録し、DuckDB実験台帳から検索できます。[メダリオンアーキテクチャ](docs/design/medallion-architecture.md)・[Goldデータモデル](docs/design/gold-data-model.md)・[実験管理](docs/design/experiment-management.md)

## 技術構成

| 責務 | 主な技術 |
| --- | --- |
| 取得・データ基盤 | Python、DuckDB、Pydantic、SHA-256 |
| 予測・統計評価 | scikit-learn、LightGBM、PyTorch、Optuna、移動ブロック・ブートストラップ |
| 定量リスク | NumPy、VaR・Expected Shortfall、日次ベクトル再標本化、因子正規・日次OU、CRPS・Energy Score・被覆検定 |
| 位相的データ解析 | GUDHI、Ripser.py、scikit-learn |
| 表示・品質管理 | Matplotlib、Plotly、pytest、mypy、Ruff、Bandit、pip-audit、GitHub Actions |

パッケージと依存方向は[実装構成](docs/design/architecture.md)、設定とコマンドの対応は[設定一覧](configs/README.md)に記載しています。

## 制約と次の検証

9エリアの比較では、学習期間と評価期間の分け方を1通りに固定しました。評価の開始日を変えて予測を比べたのは東京エリアの360日分だけです。PHの検証も東京に限り、前処理は1通りです。価格曲線のシナリオは、ある時点から見た翌日48コマの価格をまとめて生成します。複数日にわたる価格の推移は扱いません。次の検証は[ロードマップ](docs/reference/roadmap.md)に記載しています。

## データとライセンス

独自のコードと文書には[MIT License](LICENSE)を適用します。外部データの利用条件は提供元ごとに異なります。市場の年度CSVやDuckDBは同梱しません。集計結果のほか、[市場の図](docs/results/market-eda-v1.md)を再生成するための1日48コマの東京・システム価格と、[内閣府の祝休日・JEPXの先渡受渡除外日を加工した暦](src/jepx_market_analytics/resources/README.md)を収録しています。気象庁や財務省などのデータも使う拡張分析の対象と出典は[データソースと利用条件](docs/sources/data-sources.md)で確認できます。

内容は無保証であり、投資、取引、ヘッジ、設備運用に関する助言ではありません。
