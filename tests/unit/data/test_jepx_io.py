"""Test preservation of official form bytes and retrieval records."""

import hashlib
import json
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request

import pytest

from jepx_market_analytics.data import jepx as jepx_io
from jepx_market_analytics.data.config import JepxDataConfig, load_jepx_source_config
from jepx_market_analytics.data.contracts import DataError
from jepx_market_analytics.data.http import USER_AGENT, FetchResponse
from jepx_market_analytics.data.jepx import download_data


def test_download_official_form_and_reuse(
    jepx_source_config_path: Path, annual_csv: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = load_jepx_source_config(jepx_source_config_path)
    raw = config.data.raw_dir / "spot_summary_2023.csv"
    # Remove the fixture file to exercise form submission because existing files skip network
    # access.
    raw.unlink()
    calls = []

    def request_csv(request: Request, *, timeout: float, min_interval: float) -> FetchResponse:
        calls.append(request)
        assert request.full_url == jepx_io.DOWNLOAD_URL
        assert request.method == "POST"
        assert request.data == b"dir=spot_summary&file=spot_summary_2023.csv"
        assert request.get_header("Referer") == jepx_io.SOURCE_PAGE
        assert request.get_header("User-agent") == USER_AGENT
        assert timeout == 30
        assert min_interval == 1.0
        return FetchResponse(annual_csv, {"Content-Type": "application/octet-stream"})

    monkeypatch.setattr(jepx_io, "fetch", request_csv)
    records = download_data(config.data)
    assert raw.read_bytes() == annual_csv
    manifest = json.loads(raw.with_suffix(".download.json").read_text(encoding="utf-8"))
    assert manifest["sha256"] == hashlib.sha256(annual_csv).hexdigest()
    assert manifest["rows"] == 17568
    assert manifest["downloaded_at"].endswith("+09:00")
    assert records == download_data(config.data)
    assert len(calls) == 1


def test_download_recovers_manifest_after_completed_raw_write(
    jepx_source_config_path: Path,
    annual_csv: bytes,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Recover the manifest after raw publication without downloading again."""
    config = load_jepx_source_config(jepx_source_config_path)
    raw = config.data.raw_dir / "spot_summary_2023.csv"
    manifest_path = raw.with_suffix(".download.json")
    raw.write_bytes(annual_csv)
    manifest_path.unlink(missing_ok=True)

    def fail_fetch(*args: object, **kwargs: object) -> FetchResponse:
        raise AssertionError("existing verified raw must not be downloaded again")

    monkeypatch.setattr(jepx_io, "fetch", fail_fetch)
    records = download_data(config.data)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert records
    assert manifest["downloaded_at"] is None
    assert manifest["manifest_recovered_at"] is not None


def test_download_accepts_rows_appended_after_snapshot(
    partial_jepx_config: JepxDataConfig,
    annual_csv: bytes,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep the later fiscal-year CSV and analyze only rows through the pinned cutoff."""
    raw = partial_jepx_config.raw_dir / "spot_summary_2023.csv"
    raw.unlink()
    monkeypatch.setattr(
        jepx_io,
        "fetch",
        lambda _request, **options: FetchResponse(
            annual_csv, {"Content-Type": "application/octet-stream"}
        ),
    )
    records = download_data(partial_jepx_config)
    manifest = json.loads(raw.with_suffix(".download.json").read_text(encoding="utf-8"))
    assert raw.read_bytes() == annual_csv
    assert records[0].rows == 48
    assert manifest["sha256"] == partial_jepx_config.expected_sha256["2023"]
    assert manifest["download_sha256"] == hashlib.sha256(annual_csv).hexdigest()
    assert manifest["snapshot_end"] == "2023-04-01"


@pytest.mark.parametrize("payload", [b"", b"<html>Server error</html>"])
def test_bad_download_is_not_saved(
    jepx_source_config_path: Path, payload: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = load_jepx_source_config(jepx_source_config_path)
    raw = config.data.raw_dir / "spot_summary_2023.csv"
    raw.unlink()

    def request_csv(request: Request, **options: float) -> FetchResponse:
        return FetchResponse(payload, {"Content-Type": "application/octet-stream"})

    monkeypatch.setattr(jepx_io, "fetch", request_csv)
    with pytest.raises(DataError, match="SHA-256"):
        download_data(config.data)
    # Verify the hash before file creation because HTTP success alone cannot establish validity.
    assert not raw.exists()


def test_network_failure_does_not_create_csv(
    jepx_source_config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = load_jepx_source_config(jepx_source_config_path)
    raw = config.data.raw_dir / "spot_summary_2023.csv"
    raw.unlink()

    def request_csv(request: Request, **options: float) -> FetchResponse:
        raise URLError("offline")

    monkeypatch.setattr(jepx_io, "fetch", request_csv)
    with pytest.raises(URLError):
        download_data(config.data)
    assert not raw.exists()
