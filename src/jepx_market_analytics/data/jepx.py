"""固定したJEPX入力を取得し、再生成可能な正規化CSVを書き出す"""

from __future__ import annotations

import csv
import hashlib
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request

from jepx_market_analytics.data.config import JepxDataConfig
from jepx_market_analytics.data.contracts import JST, SourceRecord
from jepx_market_analytics.data.http import FetchResponse, fetch, public_data_headers
from jepx_market_analytics.data.jepx_snapshot import verify_jepx_payload
from jepx_market_analytics.data.price import (
    SOURCE_COLUMNS,
    PriceTable,
    load_prices,
    parse_annual_csv,
)
from jepx_market_analytics.data.raw_snapshot import write_exclusive_bytes, write_exclusive_json

SOURCE_PAGE = "https://www.jepx.jp/electricpower/market-data/spot/"
DOWNLOAD_URL = "https://www.jepx.jp/_download.php"
NORMALIZED_COLUMNS = (
    "delivery_start",
    "series_id",
    "price_yen_per_kwh",
    "available_at",
    "available_at_assumed",
    "availability_basis",
)


def _download_manifest(
    record: SourceRecord,
    config: JepxDataConfig,
    form: dict[str, str],
    payload: bytes,
    *,
    response_headers: dict[str, str | None],
    downloaded_at: str | None,
    recovered_at: str | None,
) -> dict[str, object]:
    """JEPX年度CSVの取得条件と検査済みbyte列の記録を組み立てる"""
    end = config.source_end if record.fiscal_year == config.fiscal_years[-1] else None
    return {
        **asdict(record),
        "source": "Japan Electric Power Exchange (JEPX)",
        "request_url": DOWNLOAD_URL,
        "method": "POST",
        "form": form,
        "referer": SOURCE_PAGE,
        "downloaded_at": downloaded_at,
        "manifest_recovered_at": recovered_at,
        "response_headers": response_headers,
        "encoding": config.encoding,
        "columns": list(SOURCE_COLUMNS),
        "download_sha256": hashlib.sha256(payload).hexdigest(),
        "download_bytes": len(payload),
        "snapshot_end": end.isoformat() if end is not None else None,
    }


def fetch_spot_csv(filename: str) -> FetchResponse:
    """公式の年度ダウンロードフォームから市場CSVを取得する"""
    form = {"dir": "spot_summary", "file": filename}
    # Refererがないと空の本文がHTTP 200で返ることがあるため、公式画面と同じ値を付ける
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
    return fetch(request, timeout=30, min_interval=1.0)


def download_data(config: JepxDataConfig) -> list[SourceRecord]:
    """既存ファイルを上書きせず、未取得の年度CSVだけを公式フォームから取得する"""
    config.raw_dir.mkdir(parents=True, exist_ok=True)
    for year in config.fiscal_years:
        filename = config.file_template.format(fiscal_year=year)
        target = config.raw_dir / filename
        manifest_path = target.with_suffix(".download.json")
        form = {"dir": "spot_summary", "file": filename}
        if target.exists():
            payload = target.read_bytes()
            snapshot, digest = verify_jepx_payload(payload, config, year, filename)
            end = config.source_end if year == config.fiscal_years[-1] else None
            table = parse_annual_csv(snapshot, year, config.encoding, end)
            record = SourceRecord(year, filename, digest, len(snapshot), len(table.days) * 48)
            # raw公開後に停止しても、次回実行で検査済みbyte列からmanifestだけを回復する
            if not manifest_path.exists():
                recovered_at = datetime.now(JST).isoformat()
                write_exclusive_json(
                    manifest_path,
                    _download_manifest(
                        record,
                        config,
                        form,
                        payload,
                        response_headers={},
                        downloaded_at=None,
                        recovered_at=recovered_at,
                    ),
                )
            continue
        response = fetch_spot_csv(filename)
        payload = response.payload
        response_headers = response.headers
        # HTTPが成功しても空ファイルの可能性があるため、保存前に内容とハッシュを検査する
        snapshot, digest = verify_jepx_payload(payload, config, year, filename)
        end = config.source_end if year == config.fiscal_years[-1] else None
        table = parse_annual_csv(snapshot, year, config.encoding, end)
        record = SourceRecord(year, filename, digest, len(snapshot), len(table.days) * 48)
        write_exclusive_bytes(target, payload)
        manifest = _download_manifest(
            record,
            config,
            form,
            payload,
            response_headers=response_headers,
            downloaded_at=datetime.now(JST).isoformat(),
            recovered_at=None,
        )
        write_exclusive_json(manifest_path, manifest)
    return load_prices(config)[1]


def write_normalized(table: PriceTable, path: Path) -> None:
    """実測・仮定の利用可能時刻を別列にしたUTF-8行を書き出す"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(NORMALIZED_COLUMNS)
        for day in sorted(table.days):
            for slot in table.days[day]:
                writer.writerow(
                    (
                        slot.delivery_start.isoformat(),
                        slot.series_id,
                        slot.price_yen_per_kwh,
                        slot.available_at.isoformat() if slot.available_at is not None else "",
                        slot.available_at_assumed.isoformat(),
                        slot.availability_basis,
                    )
                )
