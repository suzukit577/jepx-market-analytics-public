"""Check JEPX sensitivity format, timestamps and assumed publication times."""

import csv
import hashlib
import io
import json
from datetime import datetime
from pathlib import Path
from urllib.request import Request

import pytest

from jepx_market_analytics.data import jepx_sensitivity as sensitivity_io
from jepx_market_analytics.data.contracts import JST, DataError
from jepx_market_analytics.data.http import USER_AGENT, FetchResponse
from jepx_market_analytics.data.jepx_sensitivity import download_price_sensitivity
from jepx_market_analytics.data.price_sensitivity import parse_price_sensitivity_csv
from jepx_market_analytics.data.sensitivity_config import load_price_sensitivity_source_config


def test_parses_full_grid_and_conservative_availability(price_sensitivity_csv: bytes) -> None:
    table = parse_price_sensitivity_csv(price_sensitivity_csv, 2023)

    assert len(table.intervals) == 366 * 48
    first = table.intervals[0]
    assert first.delivery_start == datetime(2023, 4, 1, tzinfo=JST)
    assert first.sell_1000_mw_price_yen_per_kwh == 9.3
    assert first.buy_1000_mw_price_yen_per_kwh == 9.7
    assert first.available_at_assumed == datetime(2023, 4, 2, tzinfo=JST)
    assert first.availability_basis == "assumed_delivery_day_end"


@pytest.mark.parametrize("mutation", ["header", "missing", "unordered", "nan", "out_of_range"])
def test_rejects_contract_violations(price_sensitivity_csv: bytes, mutation: str) -> None:
    rows = list(csv.reader(io.StringIO(price_sensitivity_csv.decode("cp932"))))
    if mutation == "header":
        rows[0][2] = "価格"
    elif mutation == "missing":
        del rows[24]
    elif mutation == "unordered":
        rows[1], rows[2] = rows[2], rows[1]
    elif mutation == "nan":
        rows[1][3] = "NaN"
    elif mutation == "out_of_range":
        rows[1][3] = "1000.00"
    output = io.StringIO(newline="")
    csv.writer(output).writerows(rows)

    with pytest.raises(DataError):
        parse_price_sensitivity_csv(output.getvalue().encode("cp932"), 2023)


def test_download_uses_official_form_and_reuses_file(
    price_sensitivity_source_config_path: Path,
    price_sensitivity_csv: bytes,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = load_price_sensitivity_source_config(price_sensitivity_source_config_path)
    raw = config.data.raw_dir / "virtualprice_2023.csv"
    raw.unlink()
    calls: list[Request] = []

    def request_csv(request: Request, *, timeout: float, min_interval: float) -> FetchResponse:
        calls.append(request)
        assert request.full_url == sensitivity_io.DOWNLOAD_URL
        assert request.data == b"dir=virtualprice&file=virtualprice_2023.csv"
        assert request.get_header("Referer") == sensitivity_io.SOURCE_PAGE
        assert request.get_header("User-agent") == USER_AGENT
        assert timeout == 30
        assert min_interval == 1.0
        return FetchResponse(
            price_sensitivity_csv,
            {"Content-Type": "application/octet-stream"},
        )

    monkeypatch.setattr(sensitivity_io, "fetch", request_csv)
    records = download_price_sensitivity(config.data)
    manifest = json.loads(raw.with_suffix(".download.json").read_text(encoding="utf-8"))

    assert raw.read_bytes() == price_sensitivity_csv
    assert manifest["sha256"] == hashlib.sha256(price_sensitivity_csv).hexdigest()
    assert manifest["rows"] == 366 * 48
    assert records == download_price_sensitivity(config.data)
    assert len(calls) == 1
