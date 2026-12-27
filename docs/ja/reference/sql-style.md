# SQLコーディング規約

[English](../../reference/sql-style.md) · [文書一覧](../index.md)

更新日：2026-10-04

この規約は、アプリケーションからSQLを実行するプロジェクトで再利用できる共通ルールと、このリポジトリでの適用方法をまとめたものである。対象のデータベースやドライバーが変わっても、SQLと値を分離し、行の粒度、時刻、単位、欠損の意味をレビューできる状態を保つ。

前半の「共通規約」は他のプロジェクトでもそのまま使える。後半の「このリポジトリでの適用」はDuckDB、Python、メダリオン構成に固有の決定である。このリポジトリのSQL規約を変えるときは、この文書を更新する。

## 別のプロジェクトで使うとき

この文書を別のプロジェクトへ移す場合は、「共通規約」を残し、適用編で次の4点を決める。

1. データベース、接続ドライバー、プレースホルダー記法
2. スキーマ、テーブル、マイグレーションまたは再構築の方針
3. 日時型、基準タイムゾーン、金額や数量の単位
4. formatter、linter、テストで自動検査する範囲

規約をコピーしただけで終えず、プロジェクト内の既存SQLへ適用し、CIで検査する。対象DBが複数ある場合は共通規約を共有し、方言ごとの適用編を分ける。

## 共通規約

### SQLを書く前に決めること

整形や実装を始める前に、次の項目を明らかにする。

1. 出力1行が何を表すか。
2. 行を一意にする列は何か。
3. 時刻はイベント時刻、公表時刻、取得時刻、格納時刻のどれか。
4. 数値の単位と精度は何か。
5. `NULL`は未観測、対象外、取得不能のどれを意味するか。
6. 読み取りか更新か。更新なら、どこまでを1つのトランザクションにするか。

テーブルでは一意キーと`PRIMARY KEY`、集計では出力粒度と`GROUP BY`を対応させる。この6点を説明できないSQLは、短くても採用しない。

### 値はSQLへ埋め込まず、ドライバーへ渡す

実行時に決まる値は、SQL文字列へ連結せず、プレースホルダーとパラメーターを使って渡す。

```python
query = """
    SELECT
        order_id
        , ordered_at
        , amount_yen
    FROM
        sales_order
    WHERE
        customer_id = ?
        AND ordered_at >= ?
    ORDER BY
        ordered_at ASC
        , order_id ASC
    ;
"""
rows = connection.execute(query, (customer_id, period_start)).fetchall()
```

この`?`は値を後から文字列置換する印ではない。SQLの構造と値を分けてドライバーへ渡すためのパラメーターマーカーである。ドライバーが値の型変換と引用を処理するため、値に引用符やSQL断片が含まれてもSQL構造として解釈されない。SQLインジェクションを防ぐだけでなく、日付、数値、`NULL`を文字列化せずに渡せる。

ドライバーが内部で文を事前準備するか、実行計画を再利用するかは実装による。値バインドは安全な境界として必須にするが、性能向上は計測せずに仮定しない。

プレースホルダーの記法はドライバーごとに異なる。利用するAPIの仕様を確認し、同じプロジェクト内で混在させない。

| 方式 | 記法の例 | 主なAPI例 |
| --- | --- | --- |
| qmark | `WHERE id = ?` | DuckDB、SQLite |
| numeric | `WHERE id = :1`または`$1` | ドライバー固有 |
| named | `WHERE id = :order_id` | DB-APIやORMの一部 |
| format | `WHERE id = %s` | PostgreSQL、MySQL系ドライバーの一部 |
| pyformat | `WHERE id = %(order_id)s` | DB-APIの一部 |

Python DB-APIは、ドライバーが採用する方式を`paramstyle`で表す。`%s`を使うドライバーでも、Pythonの`%`演算子で文字列を作るわけではない。SQLとパラメーターを別の引数として実行APIへ渡す。

```python
# 悪い例：値がSQL構造の一部になる。
query = f"SELECT order_id FROM sales_order WHERE customer_id = '{customer_id}';"
rows = connection.execute(query).fetchall()
```

```python
# 悪い例：手作業のエスケープは、文字コードやDB方言の差を吸収できない。
escaped = customer_id.replace("'", "''")
query = f"SELECT order_id FROM sales_order WHERE customer_id = '{escaped}';"
```

#### バインドできるものとできないもの

プレースホルダーへ渡せるのは値である。SQLの文法を構成する要素はバインドできない。

| 対象 | 扱い方 |
| --- | --- |
| 文字列、数値、日付、真偽値、`NULL` | プレースホルダーへバインドする |
| `IN`句の各値 | 値の個数だけプレースホルダーを作り、各値をバインドする |
| テーブル名、列名、スキーマ名 | 固定するか、コード側の許可リストから選ぶ |
| `ASC`、`DESC` | 分岐で固定SQLを選ぶか、許可リストで検証する |
| 演算子、関数、任意のSQL断片 | 外部入力を受け取らず、固定したSQLとして実装する |
| bind非対応のDDLファイル名 | API仕様を確認し、解決済みパスをSQL文字列リテラルとして引用する |

テーブル名を`?`へ渡しても、多くのドライバーでは識別子ではなく文字列値として扱われる。識別子を動的にする必要がある場合は、外部入力をSQLへ直接入れず、許可した値からSQL上の名前へ写像する。

```python
SORT_COLUMNS = {
    "date": "ordered_at",
    "amount": "amount_yen",
}

sort_column = SORT_COLUMNS[requested_sort]
query = f"""
    SELECT
        order_id
        , ordered_at
        , amount_yen
    FROM
        sales_order
    ORDER BY
        {sort_column} ASC
        , order_id ASC
    ;
"""
```

このf-stringが許されるのは、`sort_column`が固定した辞書の値だけを取り、利用者の入力がそのまま入らないためである。可能なら動的な識別子自体を避け、固定SQLを分岐で選ぶ。

DuckDBの`ATTACH`のようにファイル名をbindできないDDLでは、次の条件をすべて満たす場合に限って引用済みのパスを補間する。

1. APIがプレースホルダーを受け付けないことを、実行時の検査または公式仕様で確認する。
2. `Path.resolve(strict=True)`で既存ファイルへ解決し、NUL文字を拒否する。
3. SQL文字列リテラルの単一引用符を二重化する専用関数を通す。
4. 補間後の変数名を`*_sql_literal`とし、通常の値や未検証文字列と区別する。
5. 読み取り用途では`READ_ONLY`を明示する。

この例外は値バインドの代替手段ではない。SELECT、INSERT、UPDATE、DELETEやbind可能なDDLでは引き続きプレースホルダーを使う。

#### 可変長のIN句

値の個数が実行時に決まる場合は、プレースホルダーだけを動的に作る。

```python
if not order_ids:
    return []

id_placeholders = ", ".join("?" for _ in order_ids)
query = f"""
    SELECT
        order_id
        , amount_yen
    FROM
        sales_order
    WHERE
        order_id IN ({id_placeholders})
    ORDER BY
        order_id ASC
    ;
"""
rows = connection.execute(query, order_ids).fetchall()
```

空配列を`IN ()`へ変換しない。空なら結果を返さない、条件を省略する、常に偽の固定SQLを選ぶ、のいずれかを仕様として決める。配列型やテーブル値パラメーターを使えるデータベースでは、その機能を優先する。

#### LIKE句

検索語も値として渡す。ワイルドカードを検索仕様として許すのか、文字として検索するのかを分ける。

```python
query = """
    SELECT
        customer_id
        , customer_name
    FROM
        customer
    WHERE
        customer_name LIKE ?
    ORDER BY
        customer_id ASC
    ;
"""
pattern = f"%{search_term}%"
rows = connection.execute(query, (pattern,)).fetchall()
```

`%`と`_`を文字として扱う場合は、対象DBの`ESCAPE`仕様に従って検索語をエスケープする。値バインドはSQLインジェクションを防ぐが、LIKEワイルドカードの意味までは変えない。

### アプリケーションコードへの埋め込み

- SQLは`execute()`へ直書きせず、役割が分かる名前付き変数へ格納する。
- 変数名は`query_<動作>_<対象>`を基本とする。例：`query_insert_snapshot`、`query_select_daily_market`。
- 1つの変数には1つのSQL文だけを入れる。
- SQLとパラメーターは実行APIの別引数として渡す。
- 複数行へ同じ文を実行する場合は`executemany()`を使う。大量データでは、COPY、バルクロード、Appenderなど対象DBの一括投入機能を検討する。
- SQL全文やパラメーターをログへ出す場合は、認証情報、個人情報、取引情報が含まれないか確認する。
- テーブル名や条件を組み立てる汎用クエリビルダーは、具体的な利用箇所が複数できてから作る。

### 名前

- スキーマ、テーブル、ビュー、列、別名は小文字の`snake_case`にする。
- テーブルとビューの名前は、1行の意味が分かる単数形を基本とする。
- 数値列は可能な限り単位を末尾に付ける。例：`amount_yen`、`energy_mwh`、`capacity_mw`。
- 日付は`*_date`、特定時点は`*_at`、期間の端は`*_start`と`*_end`を使い分ける。
- 集計列は計算内容を名前に含める。例：`row_count`、`mean_price_yen_per_kwh`。
- 別名には`AS`を明記する。テーブル別名は`a`や`t1`ではなく、`orders`や`customer`のように役割を示す。
- 予約語や組み込み関数と紛らわしい名前を避ける。引用符で無理に使えるようにはしない。

### 大文字・改行・インデント

- `SELECT`、`FROM`、`WHERE`、`JOIN`、`GROUP BY`などの予約語と、`VARCHAR`、`TIMESTAMPTZ`などの型名は大文字にする。
- テーブル名、列名、関数名は小文字にする。例：`count(*)`、`coalesce()`、`date_trunc()`。
- 埋め込みSQLではSQL本体をホスト言語のインデントに合わせ、句の中身をさらに一段下げる。
- `SELECT`、`FROM`、`WHERE`、`JOIN`、`ON`、`GROUP BY`、`HAVING`、`ORDER BY`、`LIMIT`、`INSERT INTO`、`VALUES`、`UPDATE`、`SET`、`DELETE FROM`は単独行に置く。
- 列、式、条件、キーを複数並べるときは縦に置き、2つ目以降を先頭カンマにする。
- `AND`と`OR`は条件の先頭に置く。両方が混在するときは括弧で評価順を示す。
- SQL文はセミコロンで終える。
- `BEGIN;`や単一テーブルの`SELECT count(*) FROM ...;`のように、1行で意味を読み切れる文は1行でよい。

### SELECTと集計

- 取得する列を明示する。`SELECT *`は入力列の追加が出力契約を暗黙に変えるため使わない。
- 結合で同名列が現れる場合は、全ての列をテーブル名または別名で修飾する。
- `GROUP BY 1`や`ORDER BY 2`のような位置指定は使わず、列名を書く。
- `ORDER BY`には`ASC`または`DESC`を明記する。出力順が結果に含まれる場合は、一意な順序になるまでキーを指定する。
- `DISTINCT`を重複除去の応急処置に使わない。重複が生じる粒度と結合条件を直す。
- `count(*)`は行数、`count(column)`は非`NULL`行数を数える場合に使い分ける。
- 集計値には計算方法と単位が分かる別名を付ける。
- ゼロ除算の可能性がある比率では`nullif(denominator, 0)`を使い、定義できない値を`0`へ置き換えない。

### JOIN、サブクエリ、CTE

- 結合は`INNER JOIN`、`LEFT JOIN`などを明示し、カンマ結合を使わない。
- `ON`には主キーまたは業務上の一意キーとの対応を書く。多対多になる可能性がある場合は、結合前後の行数と粒度をテストする。
- `LEFT JOIN`後に右側の列を`WHERE`で絞ると内部結合と同じになる。意図した場合を除き、右側の条件は`ON`へ置く。
- 一段の派生表で読みやすい場合はサブクエリを使える。複数段の変換や同じ中間結果を参照する場合はCTEへ分ける。
- CTEには`cte1`や`tmp`ではなく、`latest_revision`、`daily_sales`のように内容を表す名前を付ける。
- CTEは処理手順だけで分けず、入力粒度と出力粒度を説明できる単位にする。

### NULL、時刻、単位

- `NULL`をゼロ、空文字、仮の日付で代用しない。
- `coalesce()`は代替値に業務上の意味がある場合だけ使う。
- タイムゾーンを持つ絶対時点、現地日時、業務日を区別し、採用する型とタイムゾーンをプロジェクトで固定する。
- 日次集計では、どのタイムゾーンで日付へ変換したかをSQL上で明示する。
- 単位換算は式と出力列名を対応させる。異なる単位を同じ列へ格納しない。
- 表示用の丸め値を元データとして保存しない。丸めは最終出力で行う。

### DDLとDML

- `CREATE TABLE`では、列型、`NOT NULL`、`CHECK`、`UNIQUE`、`PRIMARY KEY`を分かる範囲で宣言する。
- `INSERT INTO`では列名を必ず明示する。テーブル定義の列順に依存しない。
- 長い列リストは括弧内で縦に並べ、先頭カンマを使う。
- `UPDATE`と`DELETE`では対象条件を明示し、実行前に影響行数を検証できる形にする。
- スキーマ変更はマイグレーションまたは再構築手順として履歴へ残し、手作業だけで本番DBを変更しない。

### トランザクションと接続

- 一部だけ成功すると整合性を失う更新は、1つのトランザクションへ入れる。
- 成功時だけ`COMMIT`し、例外時は`ROLLBACK`する。
- 接続はコンテキスト管理または`finally`で確実に閉じる。
- トランザクション中に外部API呼び出しや長時間の計算を行わない。
- 同じ接続を複数スレッドで共有できるかはドライバー仕様を確認する。

## このリポジトリでの適用

### DuckDBとPython

このリポジトリはDuckDB Python APIの`execute()`と`executemany()`を使う。値のプレースホルダーは`?`へ統一する。

```python
query_insert = """
    INSERT INTO
        bronze.source_snapshot (
            snapshot_id
            , provider
            , dataset
        )
    VALUES
        (?, ?, ?)
    ;
"""
connection.execute(query_insert, (snapshot_id, provider, dataset))
```

DuckDBは`$1`や名前付きパラメーターにも対応するが、同じリポジトリ内で記法を混在させない。現在の実装では、列数から`VALUES`のプレースホルダーを作る場合と、上記の条件を満たす`ATTACH`の引用済みパスだけSQLのf-stringを許可する。補間する変数名は`placeholders`または`sql_literal`で終え、bind可能な実データは必ず実行APIの第2引数へ渡す。

### メダリオン各層

| スキーマ | 保持する内容 |
| --- | --- |
| `bronze` | Raw zoneにある入力ファイルの版、ハッシュ、取得・公表時刻の状態 |
| `silver` | 型、時刻、単位をそろえた検査済みの原子データ |
| `reference` | 設定から再生成する方向、対応、判定閾値 |
| `gold` | 複数分析で再利用する集計・結合view |

- 絶対時点は`TIMESTAMPTZ`、市場日や集計日は`DATE`で持つ。
- UTCの時刻から日本の暦日を作る場合は、`timezone('Asia/Tokyo', timestamp)`を明示してから`DATE`へ変換する。
- 未観測の公表時刻は`NULL`のまま保持し、仮定した時刻は別列と根拠列へ保存する。
- 価格、電力量、出力は`_yen_per_kwh`、`_mwh`、`_mw`で区別する。
- DuckDBは再生成可能な成果物として扱う。部分修復の`UPDATE`や`DELETE`を追加する前に、再構築で表せない理由を確認する。
- 入力台帳と明細など、片方だけでは意味を持たない更新は同じトランザクションへ入れる。

各層の内容と変換契約は[メダリオンアーキテクチャ](../design/medallion-architecture.md)を参照する。

### 自動検査

`tests/unit/warehouse/test_sql_style.py`では、次の項目を検査する。

- `execute()`と`executemany()`が名前付きquery変数を使っていること
- query変数がSQL文字列または許可したプレースホルダー・引用済みDDLパス用f-stringであること
- SQL文がセミコロンで終わること
- `SELECT *`を使っていないこと
- `INSERT INTO`で対象列を明示していること
- SQLのf-stringへ実データや未検証の識別子を補間していないこと

句の配置、先頭カンマ、列の単位、時刻と`NULL`の意味、結合前後の粒度はレビューで確認する。

## レビューチェックリスト

1. 出力1行の意味と一意キーが一致しているか。
2. SQL文字列と実行時の値が分かれているか。
3. 動的な識別子や並び順が許可リストで制限されているか。
4. 時刻、単位、`NULL`の扱いが列名と一致しているか。
5. 結合で行数が意図せず増減しないか。
6. 更新範囲とトランザクション境界が一致しているか。
7. 出力順が必要な処理で、一意な`ORDER BY`があるか。
8. SQL単体でも入力、処理、出力を追えるか。

## 参考仕様

- [Python Database API Specification v2.0（PEP 249）](https://peps.python.org/pep-0249/)
- [DuckDB Python DB API](https://duckdb.org/docs/stable/clients/python/dbapi)
- [DuckDB Prepared Statements](https://duckdb.org/docs/stable/clients/c/prepared)
