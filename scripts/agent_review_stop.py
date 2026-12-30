#!/usr/bin/env python3
"""Request one self-review in the current session before responding."""

import json
import sys

REVIEW = (
    "終了前に、今回の依頼で自分が変更した箇所と最終回答案だけを"
    "同じセッションで一度自己レビューしてください。AGENTS.md の可読性・日本語推敲の規則と、"
    "該当する下位の規約を優先してください。\n1. コードを変更した場合は、名前・コメント・"
    "テスト名・複雑な式を実際の動作と照合する。防御処理を不要と判断する前に型・呼び出し元・"
    "呼び出し先・信頼境界を確認する。閾値や fallback の理由を創作せず、formatter "
    "の指摘を重複させない。\n2. 日本語は原文・依頼・根拠と比べ、条件、否定、数量、確実性、"
    "許可・義務・保証、時制、文体を保つ。未確認の主体・原因・実装上の主張を加えず、数式、"
    "導出、例、制約、出典を短文化のために削らない。\n"
    "確認済みの不備だけを現在の依頼と権限の範囲で修正し、"
    "コードを直したら関連検証を再実行する。レビュー専用・計画中・"
    "質問への回答ではファイルを変更しない。既存の他者の差分や無関係なファイルを対象にしない。"
    "未確認事項は未確認として示す。この hook は独立レビューでも検査合格の証明でもない。別の "
    "AI、subagent、外部サービスを起動せず、会話ログ・機密・無関係な個人情報を読まない。"
    "自己レビュー後は通常の最終回答で終了する。\nJEPX では公表・受渡・取得・分析の時刻、"
    "予測時点の情報集合、単位、欠損・改訂を区別する。計測結果と仮定、価格感応度・Greeks・"
    "感度分析を混同せず、型だけを根拠にデータ検証を取り除かない。"
)


def main() -> int:
    """Return only the Stop decision without saving the content."""
    try:
        event = json.load(sys.stdin)
    except (ValueError, UnicodeError):
        print("agent-review-stop: invalid JSON input", file=sys.stderr)
        return 1
    if not isinstance(event, dict):
        print("agent-review-stop: expected an object", file=sys.stderr)
        return 1
    if event.get("hook_event_name") != "Stop":
        print("{}")
        return 0
    active = event.get("stop_hook_active", False)
    if not isinstance(active, bool):
        print("agent-review-stop: invalid stop_hook_active", file=sys.stderr)
        return 1
    if active:
        print("{}")
        return 0
    print(json.dumps({"decision": "block", "reason": REVIEW}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
