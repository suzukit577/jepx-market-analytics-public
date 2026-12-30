"""Update OCCTO form state without displaying sensitive values."""

from __future__ import annotations

import json
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlencode

from jepx_market_analytics.data.contracts import DataError

IGNORED_INPUT_TYPES = frozenset({"radio", "checkbox", "button", "submit", "reset"})


class _FormParser(HTMLParser):
    """Read initial browser form values and selectable field names."""

    def __init__(self) -> None:
        """Initialize empty form values and selection names."""
        super().__init__()
        self.values: dict[str, str] = {}
        self.choice_names: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Record fields without submitting unselected radio buttons or checkboxes."""
        attributes = {key: value or "" for key, value in attrs}
        name = attributes.get("name")
        if not name:
            return
        if tag == "input":
            input_type = attributes.get("type", "").lower()
            if input_type in IGNORED_INPUT_TYPES:
                # The server may interpret an empty field as a selection.
                self.choice_names.add(name)
                if "checked" not in attributes:
                    return
            self.values[name] = attributes.get("value", "")
        elif tag in {"select", "textarea"}:
            self.values[name] = ""


@dataclass
class OcctoFormState:
    """Store form state including tokens and the names sent only when selected."""

    values: dict[str, str]
    choice_names: frozenset[str]

    @classmethod
    def from_html(cls, payload: bytes) -> OcctoFormState:
        """Build initial form state from the UTF-8 page."""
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
        """Apply updated data fields and tokens from the same Ajax response."""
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
        # Ajax components nest deeply. Update by field name and value independently of nesting.
        self._merge_fields(response)
        token = response.get("ajaxToken")
        if isinstance(token, str):
            self.values["ajaxToken"] = token

    def _merge_fields(self, value: Any) -> None:
        """Recursively collect only form fields with both name and value."""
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
        """Add only selected radio buttons and checkboxes."""
        # Clear previous selections first to avoid requesting extra months or facilities.
        for name in self.choice_names:
            self.values.pop(name, None)
        self.values.update(selected)

    def set_action(self, action: str, sub_action: str) -> None:
        """Set the action name used by the public form."""
        self.values["fwExtention.actionType"] = action
        self.values["fwExtention.actionSubType"] = sub_action

    def encode(self) -> bytes:
        """Encode the form as application/x-www-form-urlencoded."""
        return urlencode(self.values).encode("ascii")
