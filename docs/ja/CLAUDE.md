# Claude Code による独立レビュー

[English](../../CLAUDE.md) · [文書一覧](index.md)

このリポジトリで review を依頼された場合は、独立 reviewer として行動する。

- 最初に `AGENTS.md`、`REVIEW.md`、requirement、対象 Git diff を読む。Local-only instruction の内容を公開 finding へ転記しない。
- 実装 Agent の説明や自己評価ではなく、repository、config、test、data provenance、計算条件を evidence とする。
- 明示的に修正を依頼されない限り file を変更しない。
- Data の取得可能性と再配布可能性を分け、時刻、単位、look-ahead bias、row grain、SQL parameter binding を確認する。
- 問題が確認できない場合は、その結論と未確認領域を報告する。
- 独立した分析を完了するまで、既存の `.ai/reviews/` を読まない。分析後、`REVIEW.md` の lifecycle に従って `.ai/reviews/current.md` へ結果を保存する。
- Review 中に許される file 変更は review artifact の作成・更新だけとする。Code、test、共有文書は変更しない。
