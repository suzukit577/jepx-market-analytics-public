"""HJKSの公開フォームから発電停止CSVを1つ取得し、版を固定する"""

from __future__ import annotations

import hashlib
import ssl
from datetime import UTC, datetime
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, HTTPSHandler, Request, build_opener

from jepx_market_analytics.data.http import public_data_headers
from jepx_market_analytics.data.outage import OutageSnapshot, parse_outage_csv
from jepx_market_analytics.data.raw_snapshot import write_exclusive_bytes, write_exclusive_json

SOURCE_PAGE = "https://hjks.jepx.or.jp/hjks/outages"
FORM_FIELDS = (
    "area",
    "company",
    "plantcd",
    "name",
    "format",
    "unitname",
    "maintemode",
    "assortment",
    "startdtfrom",
    "startdtto",
)


class _CsrfParser(HTMLParser):
    """公開フォームが要求するセッション用トークンを抽出する"""

    def __init__(self) -> None:
        """標準のHTML解析器を初期化し、トークン未検出の状態から開始する"""
        super().__init__()
        self.token: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """画面の見た目に依存せず、非表示入力欄の値を保持する"""
        values = dict(attrs)
        if tag == "input" and values.get("name") == "_csrf":
            self.token = values.get("value")


def _csrf_token(payload: bytes) -> str:
    """公開フォームのトークンを返し、想定外のHTML応答は拒否する"""
    parser = _CsrfParser()
    try:
        parser.feed(payload.decode("utf-8", errors="strict"))
    except UnicodeError as exc:
        raise ValueError("HJKS form page is not valid UTF-8.") from exc
    if not parser.token:
        raise ValueError("HJKS form page does not contain a CSRF token.")
    return parser.token


def _request_headers() -> dict[str, str]:
    """取得元へ利用者を示し、ブラウザーのフォームと同じ応答形式を要求する"""
    return public_data_headers("text/html,text/csv;q=0.9,*/*;q=0.8")


def _tls_context() -> ssl.SSLContext:
    """証明書を検証したまま、提供元が受け付けるTLS 1.2の設定へ合わせる"""
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    # 提供元がPythonの既定暗号スイートとの交渉を拒否するため、互換性のある範囲へ限定する
    context.set_ciphers("ECDHE-RSA-AES128-SHA")
    return context


def download_outage_snapshot(
    raw_dir: Path, *, downloaded_at: datetime | None = None
) -> OutageSnapshot:
    """現在公開中のHJKS CSVを取得・検査し、新しいファイルとして保存する"""
    acquired_at = downloaded_at or datetime.now(UTC)
    if acquired_at.tzinfo is None:
        raise ValueError("HJKS download time must include a timezone.")
    opener = build_opener(HTTPSHandler(context=_tls_context()), HTTPCookieProcessor(CookieJar()))
    page_request = Request(SOURCE_PAGE, headers=_request_headers(), method="GET")
    with opener.open(page_request, timeout=30) as response:
        token = _csrf_token(response.read())

    form = {field: "" for field in FORM_FIELDS}
    form.update({"csv": "csv", "_csrf": token})
    request = Request(
        SOURCE_PAGE,
        data=urlencode(form).encode("ascii"),
        headers={
            **_request_headers(),
            "Referer": SOURCE_PAGE,
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    with opener.open(request, timeout=30) as response:
        payload = response.read()
        response_headers = {
            key: response.headers.get(key)
            for key in ("Content-Type", "Content-Disposition", "ETag", "Last-Modified", "Date")
        }

    # 保存前にCSVとして解析し、HTMLのエラー画面を取得データとして登録しないようにする
    events = parse_outage_csv(payload)
    digest = hashlib.sha256(payload).hexdigest()
    timestamp = acquired_at.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    filename = f"outages_{timestamp}.csv"
    snapshot = OutageSnapshot(filename, digest, len(payload), acquired_at, events)
    raw_dir.mkdir(parents=True, exist_ok=True)
    target = raw_dir / filename
    # 取得版は後から書き換えないため、同じ時刻のファイルがある場合は明示的に失敗させる
    write_exclusive_bytes(target, payload)
    manifest = {
        "source": "JEPX HJKS",
        "dataset": "outages",
        "filename": filename,
        "sha256": digest,
        "bytes": len(payload),
        "rows": len(events),
        "downloaded_at": acquired_at.isoformat(),
        "source_page": SOURCE_PAGE,
        "request_url": SOURCE_PAGE,
        "method": "POST",
        "form_fields": [*FORM_FIELDS, "csv"],
        # token自体ではなく、form保護を使用した事実だけを記録する真偽値
        "csrf_form_protection_used": True,
        "tls_profile": "TLSv1.2/ECDHE-RSA-AES128-SHA; certificate verification enabled",
        "response_headers": response_headers,
        "encoding": "cp932",
    }
    write_exclusive_json(target.with_suffix(".download.json"), manifest)
    return snapshot
