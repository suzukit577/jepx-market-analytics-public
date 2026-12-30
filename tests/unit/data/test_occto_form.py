"""Test OCCTO form state offline."""

import json
from urllib.parse import parse_qs

import pytest

from jepx_market_analytics.data.contracts import DataError
from jepx_market_analytics.data.occto_form import OcctoFormState

HTML = b"""
<form>
<input name="ajaxToken" value="ajax-1">
<input name="requestToken" value="request-1">
<input name="transitionContextKey" value="context-1">
<input name="fwExtention.actionType" value="">
<input name="fwExtention.actionSubType" value="">
<input type="radio" name="rklDataKnd" value="01">
<input type="checkbox" name="rkl1" value="01">
<input type="button" name="csvBtn" value="CSV">
</form>
"""


def test_sends_only_selected_choice_controls_and_updates_tokens() -> None:
    state = OcctoFormState.from_html(HTML)
    state.select({"rklDataKnd": "11", "rkl1": "01"})
    state.set_action("reference", "initDisplay")
    response = {
        "ajaxToken": "ajax-2",
        "root": {
            "errMessage": None,
            "bizRoot": {
                "header": {
                    "requestToken": {"name": "requestToken", "value": "request-2"},
                    "rklNngpFrom": {"name": "rklNngpFrom", "value": "2025/04/01"},
                }
            },
        },
    }

    state.merge_json(json.dumps(response).encode())
    encoded = parse_qs(state.encode().decode("ascii"), keep_blank_values=True)

    assert encoded["rklDataKnd"] == ["11"]
    assert encoded["rkl1"] == ["01"]
    assert "csvBtn" not in encoded
    assert encoded["ajaxToken"] == ["ajax-2"]
    assert encoded["requestToken"] == ["request-2"]
    assert encoded["rklNngpFrom"] == ["2025/04/01"]


def test_rejects_server_validation_error() -> None:
    state = OcctoFormState.from_html(HTML)
    response = {
        "root": {
            "errMessage": [{"msgFormat": "ダウンロード可能な件数を超えました。"}],
        }
    }

    with pytest.raises(DataError, match="ダウンロード可能"):
        state.merge_json(json.dumps(response, ensure_ascii=False).encode())
