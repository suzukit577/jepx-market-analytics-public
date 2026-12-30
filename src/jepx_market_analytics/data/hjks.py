"""Fetch and pin one outage CSV from the public HJKS form."""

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
    """Extract the session token required by the public form."""

    def __init__(self) -> None:
        """Initialize the standard HTML parser with no token found."""
        super().__init__()
        self.token: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Read the hidden input independently of page layout."""
        values = dict(attrs)
        if tag == "input" and values.get("name") == "_csrf":
            self.token = values.get("value")


def _csrf_token(payload: bytes) -> str:
    """Return the form token and reject unexpected HTML."""
    parser = _CsrfParser()
    try:
        parser.feed(payload.decode("utf-8", errors="strict"))
    except UnicodeError as exc:
        raise ValueError("HJKS form page is not valid UTF-8.") from exc
    if not parser.token:
        raise ValueError("HJKS form page does not contain a CSRF token.")
    return parser.token


def _request_headers() -> dict[str, str]:
    """Identify the client and request the same response format as the browser form."""
    return public_data_headers("text/html,text/csv;q=0.9,*/*;q=0.8")


def _tls_context() -> ssl.SSLContext:
    """Use the provider's TLS 1.2 settings with certificate verification enabled."""
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    # Limit negotiation to compatible suites because the provider rejects Python's defaults.
    context.set_ciphers("ECDHE-RSA-AES128-SHA")
    return context


def download_outage_snapshot(
    raw_dir: Path, *, downloaded_at: datetime | None = None
) -> OutageSnapshot:
    """Download, validate and save the current HJKS CSV as a new file."""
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

    # Parse CSV before saving to prevent HTML error pages from entering the dataset.
    events = parse_outage_csv(payload)
    digest = hashlib.sha256(payload).hexdigest()
    timestamp = acquired_at.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    filename = f"outages_{timestamp}.csv"
    snapshot = OutageSnapshot(filename, digest, len(payload), acquired_at, events)
    raw_dir.mkdir(parents=True, exist_ok=True)
    target = raw_dir / filename
    # Reject timestamp collisions to keep retrieved versions immutable.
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
        # Record only whether form protection was used. Never store the token.
        "csrf_form_protection_used": True,
        "tls_profile": "TLSv1.2/ECDHE-RSA-AES128-SHA; certificate verification enabled",
        "response_headers": response_headers,
        "encoding": "cp932",
    }
    write_exclusive_json(target.with_suffix(".download.json"), manifest)
    return snapshot
