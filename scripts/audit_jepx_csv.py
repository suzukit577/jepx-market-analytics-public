"""Python標準libraryだけを使い、JEPX公式年度CSVをofflineで監査する。

この調査utilityは価格分布の確認やモデル学習を行わず、構造とデータ品質を検査する。
将来の学習pipelineとは分離して扱う
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

EXPECTED_COLUMNS = (
    "受渡日",
    "時刻コード",
    "売り入札量(kWh)",
    "買い入札量(kWh)",
    "約定総量(kWh)",
    "システムプライス(円/kWh)",
    "エリアプライス北海道(円/kWh)",
    "エリアプライス東北(円/kWh)",
    "エリアプライス東京(円/kWh)",
    "エリアプライス中部(円/kWh)",
    "エリアプライス北陸(円/kWh)",
    "エリアプライス関西(円/kWh)",
    "エリアプライス中国(円/kWh)",
    "エリアプライス四国(円/kWh)",
    "エリアプライス九州(円/kWh)",
    "売りブロック入札総量(kWh)",
    "売りブロック約定総量(kWh)",
    "買いブロック入札総量(kWh)",
    "買いブロック約定総量(kWh)",
)


def audit_file(path: Path) -> dict[str, object]:
    """価格を変更・解釈せず、公式の年度CSV一件を監査する"""
    match = re.fullmatch(r"spot_summary_(\d{4})\.csv", path.name)
    if match is None:
        raise ValueError("Use official filenames: spot_summary_<fiscal_year>.csv.")
    year = int(match.group(1))
    payload = path.read_bytes()
    decoded = payload.decode("cp932", errors="strict")
    reader = csv.reader(io.StringIO(decoded, newline=""))
    header = next(reader, [])
    if tuple(header) != EXPECTED_COLUMNS:
        raise ValueError(f"{path.name}: CSV header differs from the audited 19-column schema.")

    keys: list[tuple[date, int]] = []
    missing: Counter[str] = Counter()
    invalid_numeric: Counter[str] = Counter()
    malformed = 0
    invalid_keys = 0
    rows = 0
    for row in reader:
        rows += 1
        if len(row) != len(header):
            malformed += 1
            continue
        for column, value in zip(header, row, strict=True):
            if not value.strip():
                missing[column] += 1
            elif column not in EXPECTED_COLUMNS[:2]:
                # Decimalで元文字列をfloat丸めせず、構文と有限性を検査する
                try:
                    if not Decimal(value).is_finite():
                        invalid_numeric[column] += 1
                except InvalidOperation:
                    invalid_numeric[column] += 1
        try:
            day = datetime.strptime(row[0], "%Y/%m/%d").date()
            slot = int(row[1])
        except ValueError:
            invalid_keys += 1
            continue
        keys.append((day, slot))

    first, last = date(year, 4, 1), date(year + 1, 3, 31)
    days = (last - first).days + 1
    # 行数だけでは重複と欠落の相殺を検出できないため、年度内の全コマを比較する
    expected = {
        (first + timedelta(days=offset), slot) for offset in range(days) for slot in range(1, 49)
    }
    counts = Counter(keys)
    duplicate_keys = sum(count - 1 for count in counts.values())
    missing_slots = len(expected - set(keys))
    unexpected_slots = len(set(keys) - expected)
    complete_grid = rows == len(expected) and missing_slots == 0 and unexpected_slots == 0
    ordered = keys == sorted(keys)
    passed = (
        complete_grid
        and ordered
        and duplicate_keys == 0
        and malformed == 0
        and invalid_keys == 0
        and not missing
        and not invalid_numeric
    )
    return {
        "file": path.name,
        "fiscal_year": year,
        "bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "decoder": "cp932",
        "columns": header,
        "rows": rows,
        "expected_rows": len(expected),
        "expected_days": days,
        "first_delivery_date": min(keys)[0].isoformat() if keys else None,
        "last_delivery_date": max(keys)[0].isoformat() if keys else None,
        "duplicate_keys": duplicate_keys,
        "missing_expected_slots": missing_slots,
        "unexpected_slots": unexpected_slots,
        "ordered": ordered,
        "malformed_rows": malformed,
        "invalid_keys": invalid_keys,
        "missing_cells": dict(missing),
        "invalid_numeric_cells": dict(invalid_numeric),
        "complete_48_slot_grid": complete_grid,
        "cp932_roundtrip": decoded.encode("cp932") == payload,
        "crlf_lines": payload.count(b"\r\n"),
        "lf_only_lines": payload.count(b"\n") - payload.count(b"\r\n"),
        "price_distribution_inspected": False,
        "passed": passed,
    }


def main() -> int:
    """監査結果を書き出すか表示し、プロセスの終了コードを返す"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, help="Save the quality report as JSON.")
    args = parser.parse_args()
    try:
        inputs = [path.resolve() for path in args.files]
        if len(set(inputs)) != len(inputs):
            raise ValueError("Input files must be distinct.")
        if args.output is not None and args.output.resolve() in inputs:
            raise ValueError("The report must not overwrite a source CSV.")
        files = [audit_file(path) for path in args.files]
        years = [item["fiscal_year"] for item in files]
        if len(set(years)) != len(years):
            raise ValueError("Only one file per fiscal year can be audited together.")
        report = {
            "audited_at": datetime.now(ZoneInfo("Asia/Tokyo")).isoformat(timespec="seconds"),
            "utility": "scripts/audit_jepx_csv.py",
            "scope": "structure and finite values only; no distribution or forecast metrics",
            "files": files,
            "passed": all(item["passed"] for item in files),
        }
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        for item in files:
            print(f"{item['file']}: {item['rows']} rows; passed={item['passed']}")
        return 0 if report["passed"] else 1
    except (OSError, ValueError) as exc:
        print(f"Audit failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
