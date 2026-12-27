# データの扱い

[English](../../../data/README.md) · [文書一覧](../index.md)

外部データは提供元の利用条件に従って取得する。元ファイル、DuckDB、分析の実行結果はGitへ含めない。このリポジトリに置くのは、取得・検査コード、取得対象を固定する設定、テスト用に作った小さな合成データである。

公開する分析結果には、出典表示などの条件を守れば加工結果を公開できるデータだけを使う。一般送配電事業者の個別データは、利用条件を個別に確認できるまで標準取得経路へ含めない。

## 保存先

```text
data/
├── raw/                 取得した元ファイルと取得記録
│   ├── jepx/           一日前市場と価格感応度の年度CSV
│   ├── hjks/
│   ├── occto/interconnector_flow/
│   ├── fundamentals/demand/
│   ├── fundamentals/generation/
│   ├── fundamentals/weather/
│   ├── fundamentals/fuel-import/
│   └── public-archive-20261012/
│       ├── jepx/       全公式年度系列、日別入札カーブ、分断エリア
│       ├── occto/      10エリア需給・発電、予備率、系統制約
│       ├── jma-observation/  10エリア代表官署の時間観測
│       └── jma-forecast/     10エリア代表区域の発表時刻付き予報
├── processed/           元ファイルから再生成できる中間データ
├── public-warehouse/    中核市場データのDuckDBと台帳
├── fundamentals-warehouse/  需要・発電・気象・燃料を加えたDuckDBと台帳
└── warehouse/           公開結果へ使わない検証用DuckDBと台帳
```

DuckDBのBronze層には取得版の台帳、Silver層には形式と単位を検査した値、Referenceには方向・対応・閾値、Gold層には再利用可能な集計と結合を保存する。中核分析は`public-warehouse/`、公開ファンダメンタルズ分析は`fundamentals-warehouse/`から再構築でき、`warehouse/`の再取得不能または公開対象外の入力を参照しない。層間で行う検査と変換は[メダリオンアーキテクチャ](../design/medallion-architecture.md)、GoldのER図と論理キーは[Goldデータモデル](../design/gold-data-model.md)で確認する。

## 守ること

1. 取得した元ファイルを上書きしない。訂正版は別の版として保存する。
2. 完了年度はファイル全体、進行年度は`source_end`までの元バイト列をSHA-256で照合する。
3. 受渡日時、取得日時、公表日時、仮定した利用可能時刻を区別する。
4. 欠損、重複、5分・30分刻みからのずれ、単位不明の値を黙って補正しない。
5. 有限の極端価格を、外れ値という理由だけで削除しない。
6. 過去の公表版を確認できない実績値は事後分析に限って使う。
7. 分析結果に提供元、データ名、版、入力ハッシュを残す。

## 取得コマンド

```sh
uv run --locked jepx-market download-jepx configs/sources/jepx-20261003.toml
uv run --locked jepx-market download-price-sensitivity configs/sources/jepx-price-sensitivity-20261003.toml
uv run --locked jepx-market download-interconnector configs/sources/occto-interconnector-20261003.toml
uv run --locked jepx-market acquire-fundamentals configs/fundamentals.toml
uv run --locked jepx-market validate-public-archive configs/sources/public-data-archive-20261012.toml
uv run --locked jepx-market acquire-public-archive configs/sources/public-data-archive-20261012.toml
uv run --locked jepx-market download-hjks data/raw/hjks
```

`acquire-public-archive`は、価格形成、翌日価格予測、市場リスク、先渡構造に必要な公式Rawを一括取得する。長時間の取得は`--group`で`jepx-annual`、`jepx-daily`、`occto`、`jma-observation`、`jma-forecast`に分けて再開できる。取得済みの元ファイルとmanifestがそろう期間は通信せず、異なるバイト列で既存版を上書きしない。

提供元と利用上の注意は[データソース](../../sources/data-sources.md)、DuckDBの構築とリスク計測は[実行ガイド](../guides/getting-started.md)に記載している。
