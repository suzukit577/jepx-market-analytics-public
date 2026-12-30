"""Pin the full JEPX market series and bid curve histories in raw storage."""

from __future__ import annotations

import csv
import io
import logging
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import urlencode
from urllib.request import Request

from jepx_market_analytics.data.contracts import DataError
from jepx_market_analytics.data.http import fetch, public_data_headers
from jepx_market_analytics.data.public_archive_config import JepxArchiveConfig
from jepx_market_analytics.data.raw_snapshot import raw_snapshot_exists, save_raw_snapshot

DOWNLOAD_URL = "https://www.jepx.jp/_download.php"
CSV_READ_URL = "https://www.jepx.jp/js/csv_read.php"
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AnnualJepxDataset:
    """Store fiscal-year CSV retrieval parameters and dataset definitions."""

    dataset_id: str
    first_fiscal_year: int
    source_page: str
    encoding: str
    grain: str
    definition: str
    minimum_columns: int


@dataclass(frozen=True)
class DailyJepxDataset:
    """Store daily CSV retrieval parameters and required leading columns."""

    dataset_id: str
    source_page: str
    grain: str
    definition: str
    columns: tuple[str, ...]


ANNUAL_DATASETS = (
    AnnualJepxDataset(
        "spot_summary",
        2005,
        "https://www.jepx.jp/electricpower/market-data/spot/",
        "cp932",
        "受渡日・30分コマ",
        "一日前市場のシステム価格、9エリア価格、入札量、約定量",
        19,
    ),
    AnnualJepxDataset(
        "spot_index",
        2005,
        "https://www.jepx.jp/electricpower/market-data/spot/bid_curves.html",
        "cp932",
        "受渡日",
        "一日前市場の24時間型・昼間型指数と日次約定電力量",
        5,
    ),
    AnnualJepxDataset(
        "virtualprice",
        2021,
        "https://www.jepx.jp/electricpower/market-data/spot/virtualprice.html",
        "cp932",
        "受渡日・30分コマ",
        "売買量を追加した再約定計算による仮想システム価格",
        9,
    ),
    AnnualJepxDataset(
        "intraday",
        2016,
        "https://www.jepx.jp/electricpower/market-data/intraday/",
        "cp932",
        "受渡日・30分コマ",
        "時間前市場の始値、高値、安値、終値、平均、約定量、件数",
        9,
    ),
    AnnualJepxDataset(
        "forward",
        2009,
        "https://www.jepx.jp/electricpower/market-data/forward/",
        "cp932",
        "商品・受渡期間",
        "先渡商品の受渡期間、取引価格、約定件数、約定量",
        10,
    ),
    AnnualJepxDataset(
        "transmission_rights",
        2019,
        "https://www.jepx.jp/electricpower/market-data/transmission_rights/",
        "cp932",
        "商品・対象期間",
        "間接送電権の対象方向、入札上限、約定価格、約定量",
        9,
    ),
    AnnualJepxDataset(
        "baseload",
        2020,
        "https://www.jepx.jp/electricpower/market-data/baseload/",
        "cp932",
        "商品・オークション",
        "ベースロード市場の基準エリア、約定価格、約定量",
        5,
    ),
    AnnualJepxDataset(
        "fit_fip",
        2016,
        "https://www.jepx.jp/electricpower/market-data/fit_fip/",
        "cp932",
        "受渡日・30分コマ",
        "全国・9エリアの回避可能原価とFIP参照価格",
        22,
    ),
    AnnualJepxDataset(
        "nf_summary",
        2017,
        "https://www.jepx.jp/nonfossil/market-data/",
        "cp932",
        "取引年度・開催回・商品",
        "非化石価値商品の価格、約定量、入札量、参加会員数",
        12,
    ),
)

BID_CURVE_PAGE = "https://www.jepx.jp/electricpower/market-data/spot/bid_curves.html"
DAILY_DATASETS = (
    DailyJepxDataset(
        "spot_bid_curves",
        BID_CURVE_PAGE,
        "受渡日・30分コマ・価格点・分断エリア",
        "一日前市場の価格別売買入札累積量",
        (
            "電力受渡日",
            "商品コード",
            "入札価格(円/kWh)",
            "売入札量累積(MW)",
            "買入札量累積(MW)",
            "分断エリア連番",
        ),
    ),
    DailyJepxDataset(
        "spot_splitting_areas",
        BID_CURVE_PAGE,
        "受渡日・30分コマ・分断エリア",
        "入札カーブの分断エリア連番とエリアグループ",
        ("電力受渡日", "商品コード", "エリアグループ", "分断エリア連番"),
    ),
)


def validate_csv_payload(
    payload: bytes,
    *,
    encoding: str,
    minimum_columns: int,
    expected_columns: tuple[str, ...] | None = None,
) -> tuple[tuple[str, ...], int]:
    """Reject HTML and empty responses and return the CSV header and data row count."""
    if not payload or payload.lstrip().lower().startswith((b"<html", b"<!doctype")):
        raise DataError("Official CSV response is empty or HTML.")
    try:
        text = payload.decode(encoding, errors="strict")
        reader = csv.reader(io.StringIO(text))
        header = tuple(next(reader))
        row_count = sum(1 for row in reader if any(cell.strip() for cell in row))
    except (UnicodeError, csv.Error, StopIteration) as exc:
        raise DataError("Official CSV response cannot be parsed.") from exc
    if len(header) < minimum_columns or row_count == 0:
        raise DataError("Official CSV response has an incomplete schema or no data rows.")
    if expected_columns is not None and header != expected_columns:
        raise DataError("Official CSV response columns differ from the fixed contract.")
    return header, row_count


def _annual_request(dataset: AnnualJepxDataset, fiscal_year: int) -> Request:
    """Construct a fiscal-year CSV request matching the official download form."""
    filename = f"{dataset.dataset_id}_{fiscal_year}.csv"
    return Request(
        DOWNLOAD_URL,
        data=urlencode({"dir": dataset.dataset_id, "file": filename}).encode("ascii"),
        headers={
            **public_data_headers("text/csv,application/octet-stream;q=0.9,*/*;q=0.8"),
            "Referer": dataset.source_page,
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )


def acquire_annual_jepx(config: JepxArchiveConfig) -> int:
    """Save all nine CSV series from their first publication years through the configured year."""
    completed = 0
    for dataset in ANNUAL_DATASETS:
        for fiscal_year in range(dataset.first_fiscal_year, config.annual_end_fiscal_year + 1):
            filename = f"{dataset.dataset_id}_{fiscal_year}.csv"
            target = config.raw_dir / "annual" / dataset.dataset_id / filename
            expected_scope = {
                "dataset": dataset.dataset_id,
                "fiscal_year": fiscal_year,
                "snapshot_date": config.snapshot_date.isoformat(),
            }
            if raw_snapshot_exists(target, expected_metadata=expected_scope):
                completed += 1
                continue
            response = fetch(
                _annual_request(dataset, fiscal_year),
                timeout=60,
                min_interval=config.request_delay_seconds,
            )
            header, row_count = validate_csv_payload(
                response.payload,
                encoding=dataset.encoding,
                minimum_columns=dataset.minimum_columns,
            )
            save_raw_snapshot(
                target,
                response.payload,
                metadata={
                    "provider": "Japan Electric Power Exchange (JEPX)",
                    "dataset": dataset.dataset_id,
                    "source_url": dataset.source_page,
                    "request_url": DOWNLOAD_URL,
                    "method": "POST",
                    "form": {"dir": dataset.dataset_id, "file": filename},
                    "fiscal_year": fiscal_year,
                    "snapshot_date": config.snapshot_date,
                    "encoding": dataset.encoding,
                    "grain": dataset.grain,
                    "definition": dataset.definition,
                    "columns": header,
                    "row_count": row_count,
                    "response_headers": response.headers,
                },
            )
            completed += 1
            logger.info(
                "Saved JEPX fiscal-year CSV: dataset=%s, year=%d",
                dataset.dataset_id,
                fiscal_year,
            )
    return completed


def _dates(start: date, end: date) -> list[date]:
    """Return dates including both endpoints."""
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def _daily_request(dataset: DailyJepxDataset, delivery_date: date) -> Request:
    """Build the daily CSV request used by the official page."""
    filename = f"{dataset.dataset_id}_{delivery_date:%Y%m%d}.csv"
    query = urlencode({"dir": dataset.dataset_id, "file": filename})
    return Request(
        f"{CSV_READ_URL}?{query}",
        headers={
            **public_data_headers("text/csv,*/*;q=0.8"),
            "Referer": dataset.source_page,
        },
        method="GET",
    )


def acquire_daily_jepx(config: JepxArchiveConfig) -> int:
    """Save daily bid curves and area splits from first publication through the configured date."""
    completed = 0
    dates = _dates(config.daily_start, config.daily_end)
    for dataset in DAILY_DATASETS:
        for index, delivery_date in enumerate(dates, start=1):
            filename = f"{dataset.dataset_id}_{delivery_date:%Y%m%d}.csv"
            target = (
                config.raw_dir / "daily" / dataset.dataset_id / f"{delivery_date:%Y}" / filename
            )
            if raw_snapshot_exists(
                target,
                expected_metadata={
                    "dataset": dataset.dataset_id,
                    "delivery_date": delivery_date.isoformat(),
                },
            ):
                completed += 1
                continue
            response = fetch(
                _daily_request(dataset, delivery_date),
                timeout=60,
                min_interval=config.request_delay_seconds,
            )
            header, row_count = validate_csv_payload(
                response.payload,
                encoding="utf-8",
                minimum_columns=len(dataset.columns),
                expected_columns=dataset.columns,
            )
            save_raw_snapshot(
                target,
                response.payload,
                metadata={
                    "provider": "Japan Electric Power Exchange (JEPX)",
                    "dataset": dataset.dataset_id,
                    "source_url": dataset.source_page,
                    "request_url": _daily_request(dataset, delivery_date).full_url,
                    "method": "GET",
                    "delivery_date": delivery_date,
                    "encoding": "utf-8",
                    "grain": dataset.grain,
                    "definition": dataset.definition,
                    "columns": header,
                    "row_count": row_count,
                    "response_headers": response.headers,
                },
            )
            completed += 1
            if index == 1 or index % 50 == 0 or index == len(dates):
                logger.info(
                    "JEPX daily CSV download: dataset=%s, completed=%d/%d",
                    dataset.dataset_id,
                    index,
                    len(dates),
                )
    return completed
