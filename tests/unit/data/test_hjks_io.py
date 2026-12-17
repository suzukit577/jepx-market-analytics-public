"""HJKS公開フォームからの取得と、取得版を固定する記録を検証する"""

import hashlib
import io
import json
from datetime import UTC, datetime
from email.message import Message
from pathlib import Path
from urllib.request import Request

import pytest

from jepx_market_analytics.data import hjks as hjks_io
from jepx_market_analytics.data.contracts import DataError
from jepx_market_analytics.data.hjks import download_outage_snapshot


class DownloadResponse(io.BytesIO):
    """取得記録へ保存するヘッダーを持つ最小限のurllib応答を表す"""

    def __init__(self, payload: bytes, content_type: str) -> None:
        super().__init__(payload)
        self.headers = Message()
        self.headers["Content-Type"] = content_type


class FormOpener:
    """両requestを保持し、form pageとCSVを順に返す"""

    def __init__(self, csv_payload: bytes) -> None:
        self.csv_payload = csv_payload
        self.requests: list[Request] = []

    def open(self, request: Request, timeout: int) -> DownloadResponse:
        """HJKSが公開するsession紐付き2-request通信を表現する"""
        self.requests.append(request)
        assert timeout == 30
        if len(self.requests) == 1:
            html = b'<input type="hidden" name="_csrf" value="test-token" />'
            return DownloadResponse(html, "text/html;charset=UTF-8")
        return DownloadResponse(self.csv_payload, "text/csv;charset=MS932")


def test_downloads_public_form_and_writes_manifest(
    outage_csv: bytes, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opener = FormOpener(outage_csv)
    monkeypatch.setattr(hjks_io, "build_opener", lambda *handlers: opener)
    acquired_at = datetime(2026, 10, 3, 2, 23, 21, tzinfo=UTC)

    snapshot = download_outage_snapshot(tmp_path, downloaded_at=acquired_at)

    target = tmp_path / "outages_20261003T022321Z.csv"
    manifest = json.loads(target.with_suffix(".download.json").read_text(encoding="utf-8"))
    assert target.read_bytes() == outage_csv
    assert snapshot.sha256 == hashlib.sha256(outage_csv).hexdigest()
    assert manifest["rows"] == 4
    assert manifest["csrf_form_protection_used"] is True
    assert "certificate verification enabled" in manifest["tls_profile"]
    assert len(opener.requests) == 2
    assert opener.requests[0].method == "GET"
    assert opener.requests[1].method == "POST"
    assert opener.requests[1].get_header("Referer") == hjks_io.SOURCE_PAGE
    post_data = opener.requests[1].data
    assert isinstance(post_data, bytes)
    assert b"csv=csv" in post_data
    assert b"_csrf=test-token" in post_data


def test_rejects_non_csv_response_without_saving(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opener = FormOpener(b"<html>Server error</html>")
    monkeypatch.setattr(hjks_io, "build_opener", lambda *handlers: opener)

    with pytest.raises(DataError, match="HJKS CSV"):
        download_outage_snapshot(tmp_path, downloaded_at=datetime(2026, 10, 3, tzinfo=UTC))

    # Bronze層には、確認済みの列構成を満たす提供元のバイト列だけを保存する
    assert list(tmp_path.iterdir()) == []
