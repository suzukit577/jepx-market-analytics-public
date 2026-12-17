"""JEPX公式フォームから価格感応度CSVの固定版を取得する"""

from __future__ import annotations

import hashlib
from dataclasses import asdict
from datetime import datetime
from urllib.parse import urlencode
from urllib.request import Request

from jepx_market_analytics.data.contracts import JST, SourceRecord
from jepx_market_analytics.data.http import fetch, public_data_headers
from jepx_market_analytics.data.jepx_snapshot import verify_jepx_payload
from jepx_market_analytics.data.price_sensitivity import (
    SOURCE_COLUMNS,
    load_price_sensitivity,
    parse_price_sensitivity_csv,
)
from jepx_market_analytics.data.raw_snapshot import write_exclusive_bytes, write_exclusive_json
from jepx_market_analytics.data.sensitivity_config import PriceSensitivityDataConfig

SOURCE_PAGE = "https://www.jepx.jp/electricpower/market-data/spot/virtualprice.html"
DOWNLOAD_URL = "https://www.jepx.jp/_download.php"


def download_price_sensitivity(config: PriceSensitivityDataConfig) -> list[SourceRecord]:
    """未取得の年度CSVだけを公式フォームから取得して版を記録する"""
    config.raw_dir.mkdir(parents=True, exist_ok=True)
    for year in config.fiscal_years:
        filename = config.file_template.format(fiscal_year=year)
        target = config.raw_dir / filename
        if target.exists():
            verify_jepx_payload(target.read_bytes(), config, year, filename)
            continue
        form = {"dir": "virtualprice", "file": filename}
        request = Request(
            DOWNLOAD_URL,
            data=urlencode(form).encode("ascii"),
            headers={
                **public_data_headers("text/csv,application/octet-stream;q=0.9,*/*;q=0.8"),
                "Referer": SOURCE_PAGE,
                "Content-Type": "application/x-www-form-urlencoded",
            },
            method="POST",
        )
        response = fetch(request, timeout=30, min_interval=1.0)
        payload = response.payload
        response_headers = response.headers
        snapshot, digest = verify_jepx_payload(payload, config, year, filename)
        end = config.source_end if year == config.fiscal_years[-1] else None
        table = parse_price_sensitivity_csv(snapshot, year, config.encoding, end)
        record = SourceRecord(year, filename, digest, len(snapshot), len(table.intervals))
        # 応答検証が終わるまで保存せず、空本文や別形式を元データ領域へ残さない
        write_exclusive_bytes(target, payload)
        manifest = {
            **asdict(record),
            "source": "Japan Electric Power Exchange (JEPX)",
            "dataset": "price_sensitivity",
            "request_url": DOWNLOAD_URL,
            "method": "POST",
            "form": form,
            "referer": SOURCE_PAGE,
            "downloaded_at": datetime.now(JST).isoformat(),
            "response_headers": response_headers,
            "encoding": config.encoding,
            "columns": list(SOURCE_COLUMNS),
            "download_sha256": hashlib.sha256(payload).hexdigest(),
            "download_bytes": len(payload),
            "snapshot_end": end.isoformat() if end is not None else None,
        }
        write_exclusive_json(target.with_suffix(".download.json"), manifest)
    return load_price_sensitivity(config)[1]
