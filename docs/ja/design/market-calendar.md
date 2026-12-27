# 市場カレンダーマスタ

[English](../../design/market-calendar.md) · [文書一覧](../index.md)

更新日：2026-10-12

## 目的

需要が休日型になる日と、JEPXが公表する市場固有の除外日を同じフラグで表さない。`core/calendar.py`では、暦日ごとに次を保持する。

| 列 | 意味 |
| --- | --- |
| `calendar_date` | 日本標準時の暦日 |
| `iso_weekday` | 月曜を1とする曜日 |
| `holiday_name` | 内閣府CSVの祝日・休日名称。該当しない日は欠損 |
| `is_weekend` | 土曜または日曜 |
| `is_holiday` | 内閣府CSVに掲載された祝日、振替休日または国民の休日 |
| `is_weekend_or_holiday` | `is_weekend OR is_holiday`。2区分をまとめた暦特徴 |
| `jepx_forward_daytime_exclusion_type` | JEPX先渡市場の昼間型商品受渡除外区分。`weekend`、`holiday_or_substitute`、`other`または欠損 |
| `is_jepx_forward_daytime_delivery_day` | JEPX先渡市場の昼間型商品が受渡対象とする日 |
| `spot_auction_date` | 当該受渡日のスポット取引日 |
| `calendar_version` | 内閣府とJEPXの固定スナップショットを組み合わせた版 |

[JEPX](https://www.jepx.jp/)の「電力取引 > 取引概要 > 年度公開スケジュール」は、先渡市場の商品別取引期間と「昼間型商品受渡除外日」を掲載している。後者は土・日曜日、祝日・振替休日、その他を分けているため、2022〜2026年度版から2023〜2027年の非週末除外日を固定した。週末は日付から決定し、JEPX固有の`other`を内閣府祝日とは別に保持する。

このJEPXカレンダーは先渡市場の昼間型商品に関する受渡カレンダーであり、スポット市場の休場日を意味しない。一日前市場の`spot_auction_date`はJEPXの取引概要が示す翌日受渡という日付関係を表す。公式資料が定義していない包括的な「JEPX営業日」は作らない。

## 固定データと利用条件

祝休日は[内閣府「国民の祝日」](https://www8.cao.go.jp/chosei/shukujitsu/gaiyou.html)の公式CSVを2026年10月12日に取得し、2023年から2027年の行だけをUTF-8へ変換してパッケージへ固定した。JEPX側は年度公開スケジュールPDFを固定して、昼間型商品の非週末除外日だけをISO日付と公表区分へ正規化した。元ファイルのSHA-256、変換内容、取得先、[内閣府ホームページ利用規約](https://www.cao.go.jp/notice/rule.html)は`src/jepx_market_analytics/resources/README.md`に記録する。

春分・秋分、将来の特例休日、JEPXの「その他」除外日を独自計算しない。固定版の対象外を要求した場合は停止し、内閣府CSVとJEPX年度公開スケジュールを確認して、両スナップショット、ハッシュ、version、テストを同時に更新する。

## 予測で使う列

翌日価格予測と日次曲線PHの予測比較は、曜日と年周期の正弦・余弦、`is_weekend`、`is_holiday`、`is_weekend_or_holiday`を同じ列順で使う。先渡昼間型の受渡可否はスポット価格予測の説明変数ではないため、予測特徴へ入れない。市場カレンダーは将来の先渡分析で、商品期間と受渡対象日を対応付けるために保持する。

既存の公開v1予測結果はこのマスタ追加前に生成した履歴成果物で、祝休日特徴を含まない。2026年第4四半期の前向き評価を凍結するcommit以降は、新しい共通暦定義を使う。
