# Code Review Policy

## 目的

JEPX Market Analytics の独立 review で、requirement、実装、data provenance、統計・risk 計算、SQL、公開境界を照合するための基準を定める。Review 中は原則として file を変更しない。

## Review の入力

1. Requirement と acceptance criteria。
2. Base と head、または対象 Git diff。
3. 関連する設計、設定、data source、結果文書。
4. 実行済みの verification と未確認領域。

## Review dimensions

1. **Requirement correctness**：依頼された挙動と failure behavior を満たすか。
2. **Data provenance**：provider、dataset、source URL、取得日時、version、hash、raw／derived の区別を追跡できるか。
3. **Temporal validity**：受渡時刻、公表時刻、取得時刻、分析時刻を区別し、将来情報や訂正版を過去の予測へ混ぜていないか。
4. **Data contract**：row grain、key、unit、timezone、欠損、重複、改訂、極端価格の扱いが明示されるか。
5. **Statistical validity**：population、target、window、baseline、validation、uncertainty、distribution assumption が結果の主張と対応するか。
6. **Risk and finance**：loss sign、currency、MW／MWh／kWh、VaR／Expected Shortfall、exposure、valuation date、scenario の規約が一貫するか。
7. **SQL and warehouse**：[SQLコーディング規約](docs/reference/sql-style.md)に従い、parameter binding、row grain、join cardinality、transaction、Bronze／Silver／Gold の責務を守るか。
8. **Implementation and types**：Pydantic contract、例外、file I/O、resource cleanup、numerical stability が正しいか。
9. **Directory, module, and abstraction boundaries**：[実装ごとの構成レビュー](docs/design/architecture.md#reviewing-the-module-structure)と[抽象化の確認項目](docs/design/architecture.md#abstraction-checklist)に従い、変更箇所と隣接モジュールを確認する。責務、変更理由、依存方向、データ契約、テスト境界に加え、用語・数式・既定値・モデル一覧・成果物ライフサイクルについて、同じ定義を複数箇所で管理していないかを調べ、`KEEP`、`MOVE`、`MERGE`、`SPLIT`の判断が妥当か確認する。Findingは、同期して直すことになる具体的な変更と対象fileをevidenceとし、行数やcode形状の類似だけを根拠にしない。信頼境界を分けるための重複契約は、その検証責任を確認する。
10. **Test adequacy**：expected、boundary、failure、revision、timezone、unit、SQL injection、回帰条件を検証するか。
11. **Documentation consistency**：README、config、実行 guide、結果文書、実装が一致するか。
12. **Scope discipline**：無関係な feature、refactor、format、data artifact を混ぜていないか。
13. **Security and privacy**：credential、個人・勤務先情報、非公開 position、private dataset、local path を含めないか。

## データ処理の再実行と復旧

[データ基盤の実践](docs/guides/data-engineering-practice.md)に沿って、入力版と論理結果、品質不合格時の旧版保護、DBと台帳の切替え途中での読取り停止、再反映後の整合を確認する。取得から構築までの検証とpublisherだけの検証を区別し、例外注入の合格を強制終了・電源断・無停止提供・クラウド運用の保証へ広げない。

## Publication readiness

公開、release、外部 data・model・画像・文書の追加時だけ適用する。

- Code、raw／derived data、database、model、result、notebook output、画像、文書、Agent 設定を asset ごとに inventory する。
- Author／provider、source URL、取得日、version、取得方法、license／利用規約、attribution、再配布条件を source 自体で確認する。
- Data を取得できること、加工結果を公開できること、raw data を再配布できることを別々に判断する。
- README から取得 command、保存先、Git 境界、提供元が利用条件を定めるページへたどれるか確認する。
- Current tree だけでなく Git history、tag、release、Git LFS に credential、private data、公開不可 asset がないか確認する。
- 判定できない asset は `Blocked／unknown` とし、公開範囲へ含めない。

## Finding format

各 finding は ID、severity、file／line、category、problem、failure scenario、evidence、recommended direction、confidence を含める。Severity は `BLOCKER`、`MAJOR`、`MINOR` を使う。

Summary には overall assessment、確認した requirement と test、未確認領域、残る不確実性を記載する。Style の好みではなく、結果、再現性、安全性、公開可否へ影響する問題を優先する。

## Review artifact

Claude Code は、finding がない場合も含め、完了した review を `.ai/reviews/current.md` へ保存する。独立性を保つため、repository、requirement、Git diff、test 結果による分析が完了するまで、既存の review artifact を読まない。

既存の `current.md` がある場合は、内容を判断材料にせず `.ai/reviews/archive/<YYYY-MM-DD-HHMM>.md` へ移してから新しい結果を書く。Artifact には review 日時、base／head または対象 diff、確認した requirement・文書・test、summary、finding、未確認領域、残る不確実性を記録する。各 finding には `Codex validation: UNREVIEWED` を付ける。

`.ai/reviews/` は local-only の一時成果物であり、Git 管理しない。Credential、個人の絶対 path、private data、不要な code 全文を転記しない。Codex は各 finding を検証し、`VALID`、`PARTIALLY_VALID`、`INVALID`、根拠、対応、verification、resolution commit を artifact へ追記する。恒久的な設計判断だけを architecture、ADR、仕様、test へ反映し、レビューの原文だけに判断を残さない。

## Verification

```sh
make validate-config
make validate-docs
make check
git diff --check
```

Codex は各 finding を `VALID`、`PARTIALLY_VALID`、`INVALID` に分類し、成立する問題だけを最小変更で修正する。

## 可読性と文章の意味の確認

[可読性と日本語の推敲](AGENTS.md#可読性と日本語の推敲)を、既存の対象範囲と severity に従って確認する。命名・コメント・テスト名の不一致は、呼び出し経路と仕様を根拠に、誤読や変更時の失敗を説明する。未確認事項を finding へ昇格させず、整形や好みだけの提案は分ける。

文章の修正では、主張、条件、否定、数量、確実性、許可・義務・保証と時制を原文に照合する。正確性・安全性・数値的妥当性などの既存レビューを、可読性の確認だけで代替しない。

## 設計説明と根拠の対応

[仕様の理解と階層化した説明](AGENTS.md#仕様の理解と階層化した説明)に従い、変更の要点から判断理由と根拠へたどれるか確認する。
特に、予測時点の情報集合、受渡・公表時刻、単位、行粒度、基準モデル、評価期間と結果の限界が、対象の仕様・コード・テストと一致するかを確認する。
計画と実装の差、根拠のない説明、未検証事項の完了扱いを区別する。
説明は案内として使い、独立レビューでは元の根拠を照合する。文書の長さ、図や HTML の有無、人間の理解確認への未回答だけを不具合の根拠にしない。
