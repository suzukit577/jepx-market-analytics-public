"""OCCTO公開画面のフォーム状態を機密値を表示せずに更新する"""

from __future__ import annotations

import json
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlencode

from jepx_market_analytics.data.contracts import DataError

IGNORED_INPUT_TYPES = frozenset({"radio", "checkbox", "button", "submit", "reset"})


class _FormParser(HTMLParser):
    """ブラウザーが送る初期フォーム値と選択式項目名を抽出する"""

    def __init__(self) -> None:
        """フォーム値と選択肢名を空の状態で初期化する"""
        super().__init__()
        self.values: dict[str, str] = {}
        self.choice_names: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """未選択のradio・checkboxを送信値へ混ぜずに項目を記録する"""
        attributes = {key: value or "" for key, value in attrs}
        name = attributes.get("name")
        if not name:
            return
        if tag == "input":
            input_type = attributes.get("type", "").lower()
            if input_type in IGNORED_INPUT_TYPES:
                # 未選択項目まで空値で送ると、サーバー側で選択済みとして解釈される場合がある
                self.choice_names.add(name)
                if "checked" not in attributes:
                    return
            self.values[name] = attributes.get("value", "")
        elif tag in {"select", "textarea"}:
            self.values[name] = ""


@dataclass
class OcctoFormState:
    """トークンを含む画面状態と、選択時だけ送る項目名を保持する"""

    values: dict[str, str]
    choice_names: frozenset[str]

    @classmethod
    def from_html(cls, payload: bytes) -> OcctoFormState:
        """UTF-8の公開画面から初期フォーム状態を作る"""
        try:
            text = payload.decode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise DataError("OCCTO form cannot be decoded as UTF-8.") from exc
        parser = _FormParser()
        parser.feed(text)
        required = {"ajaxToken", "requestToken", "transitionContextKey"}
        if not required <= parser.values.keys():
            raise DataError("OCCTO form is missing required state fields.")
        return cls(parser.values, frozenset(parser.choice_names))

    def merge_json(self, payload: bytes) -> None:
        """Ajax応答の業務項目と更新済みトークンを同じ状態へ反映する"""
        try:
            response: object = json.loads(payload.decode("utf-8", errors="strict"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise DataError("OCCTO returned malformed JSON.") from exc
        if not isinstance(response, dict) or not isinstance(response.get("root"), dict):
            raise DataError("OCCTO JSON has no root object.")
        root = response["root"]
        errors = root.get("errMessage")
        if isinstance(errors, list) and errors:
            messages = [
                str(error.get("msgFormat", "unknown error"))
                for error in errors
                if isinstance(error, dict)
            ]
            raise DataError("OCCTO rejected the request: " + "; ".join(messages))
        # Ajax応答は画面部品を深くネストするため、階層ではなくname/value契約で更新する
        self._merge_fields(response)
        token = response.get("ajaxToken")
        if isinstance(token, str):
            self.values["ajaxToken"] = token

    def _merge_fields(self, value: Any) -> None:
        """`name`と`value`を持つ画面項目だけを再帰的に取り込む"""
        if isinstance(value, dict):
            name = value.get("name")
            if isinstance(name, str) and "value" in value:
                field_value = value["value"]
                self.values[name] = "" if field_value is None else str(field_value)
            for child in value.values():
                self._merge_fields(child)
        elif isinstance(value, list):
            for child in value:
                self._merge_fields(child)

    def select(self, selected: dict[str, str]) -> None:
        """未選択項目を除き、画面上で選んだradio・checkboxだけを加える"""
        # 前回選択を残すと月や設備が意図せず複数指定になるため、選択項目だけ先に消す
        for name in self.choice_names:
            self.values.pop(name, None)
        self.values.update(selected)

    def set_action(self, action: str, sub_action: str) -> None:
        """公開画面が使う業務処理名をフォームへ設定する"""
        self.values["fwExtention.actionType"] = action
        self.values["fwExtention.actionSubType"] = sub_action

    def encode(self) -> bytes:
        """フォームをapplication/x-www-form-urlencodedへ変換する"""
        return urlencode(self.values).encode("ascii")
