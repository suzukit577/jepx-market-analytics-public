"""JEPX公式CSVの元データを保ち、30分単位の価格系列を検査する"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from jepx_market_analytics.data.config import JepxDataConfig
from jepx_market_analytics.data.contracts import JST, DataError, SourceRecord
from jepx_market_analytics.data.jepx_snapshot import verify_jepx_payload

SOURCE_COLUMNS = (
    "受渡日",
    "時刻コード",
    "売り入札量(kWh)",
    "買い入札量(kWh)",
    "約定総量(kWh)",
    "システムプライス(円/kWh)",
    *(
        f"エリアプライス{area}(円/kWh)"
        for area in ("北海道", "東北", "東京", "中部", "北陸", "関西", "中国", "四国", "九州")
    ),
    "売りブロック入札総量(kWh)",
    "売りブロック約定総量(kWh)",
    "買いブロック入札総量(kWh)",
    "買いブロック約定総量(kWh)",
)


@dataclass(frozen=True)
class PriceSlot:
    """受渡時刻と情報利用可能時刻を持つ1つのシステム価格観測を表す"""

    delivery_start: datetime
    price_yen_per_kwh: float
    available_at_assumed: datetime
    available_at: datetime | None = None
    series_id: str = "system"
    availability_basis: str = "assumed_delivery_day_start"

    def __post_init__(self) -> None:
        """タイムゾーンのない時刻、30分刻みでない受渡、無効な価格を拒否する"""
        timestamps = (self.delivery_start, self.available_at_assumed, self.available_at)
        if any(value is not None and value.utcoffset() is None for value in timestamps):
            raise DataError("Price timestamps must be timezone-aware.")
        local = self.delivery_start.astimezone(JST)
        if local.minute not in (0, 30) or local.second or local.microsecond:
            raise DataError("Delivery timestamps must lie on the 30-minute JST grid.")
        if self.series_id != "system" or not math.isfinite(self.price_yen_per_kwh):
            raise DataError("Prices must be finite and belong to the system series.")

    @property
    def effective_available_at(self) -> datetime:
        """実測の公開時刻がある場合は、明示して保持した仮定より優先する"""
        # 早い方の時刻を採用すると、実測された公表遅延を隠してしまう
        return self.available_at if self.available_at is not None else self.available_at_assumed


@dataclass(frozen=True)
class PriceTable:
    """JSTの各受渡日を00:00から23:30までの48コマへ対応付ける"""

    days: dict[date, tuple[PriceSlot, ...]]

    def __post_init__(self) -> None:
        """保持する全日について、順序も含めて正確な日本標準時の48コマを要求する"""
        for day, slots in self.days.items():
            start = datetime.combine(day, time(), JST)
            expected = tuple(start + timedelta(minutes=30 * slot) for slot in range(48))
            if tuple(slot.delivery_start for slot in slots) != expected:
                raise DataError(f"{day}: expected 48 unique, ordered delivery slots.")


def parse_annual_csv(
    payload: bytes, fiscal_year: int, encoding: str = "cp932", source_end: date | None = None
) -> PriceTable:
    """列構成の変化、非有限値、年度内の30分刻みからの逸脱を拒否する"""
    try:
        text = payload.decode(encoding, errors="strict")
    except UnicodeError as exc:
        raise DataError(f"FY{fiscal_year}: cannot decode CSV as {encoding}.") from exc
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    days: dict[date, list[PriceSlot]] = {}
    # JEPXのファイル名は暦年ではなく、4月1日から翌年3月31日までの年度を使う
    start = date(fiscal_year, 4, 1)
    # 未完了年度の末日は推測せず、固定値として明示させる
    end = source_end + timedelta(days=1) if source_end is not None else date(fiscal_year + 1, 4, 1)
    if not start < end <= date(fiscal_year + 1, 4, 1):
        raise DataError("source_end must lie inside the supplied fiscal year.")
    expected_rows = (end - start).days * 48
    row_count = 0
    try:
        if tuple(next(reader, ())) != SOURCE_COLUMNS:
            raise DataError(f"FY{fiscal_year}: CSV must have the audited 19-column schema.")
        for index, row in enumerate(reader):
            line = index + 2
            if len(row) != len(SOURCE_COLUMNS):
                raise DataError(f"FY{fiscal_year}, line {line}: wrong column count.")
            if index >= expected_rows:
                raise DataError(f"FY{fiscal_year}: extra rows or duplicate slots.")
            # 並べ替えや重複排除は欠落を隠し、同一コマの差分を変え得るため、
            # 期待する48コマと入力順序を直接照合する
            day = start + timedelta(days=index // 48)
            code = index % 48 + 1
            if row[0] != day.strftime("%Y/%m/%d") or row[1] != str(code):
                raise DataError(
                    f"FY{fiscal_year}, line {line}: missing, duplicate, unordered or invalid slot; "
                    f"expected {day} code {code}."
                )
            # 現時点で分析に使わない列も検査し、提供形式の変更を見落とさないようにする
            for column, value in zip(SOURCE_COLUMNS[2:], row[2:], strict=True):
                try:
                    number = float(value)
                except ValueError as exc:
                    raise DataError(f"FY{fiscal_year}, line {line}: invalid {column}.") from exc
                if not math.isfinite(number):
                    raise DataError(f"FY{fiscal_year}, line {line}: non-finite {column}.")
            # CSVに公表履歴がないため、00:00はモデリング上の仮定として別に保持し、
            # 実測の公表時刻を表す`available_at`はNoneのままにする
            midnight = datetime.combine(day, time(), JST)
            days.setdefault(day, []).append(
                PriceSlot(
                    delivery_start=midnight + timedelta(minutes=(code - 1) * 30),
                    price_yen_per_kwh=float(row[5]),
                    available_at_assumed=midnight,
                )
            )
            row_count += 1
    except csv.Error as exc:
        raise DataError(f"FY{fiscal_year}: malformed CSV.") from exc
    if row_count != expected_rows:
        raise DataError(f"FY{fiscal_year}: expected {expected_rows} rows, found {row_count}.")
    return PriceTable({day: tuple(slots) for day, slots in days.items()})


def load_prices(config: JepxDataConfig) -> tuple[PriceTable, list[SourceRecord]]:
    """元のバイト列を変更せず、取得済みの固定入力を読み込む"""
    days: dict[date, tuple[PriceSlot, ...]] = {}
    records: list[SourceRecord] = []
    for year in config.fiscal_years:
        filename = config.file_template.format(fiscal_year=year)
        try:
            payload = (config.raw_dir / filename).read_bytes()
        except OSError as exc:
            raise DataError(f"Cannot read {filename}; run the download command first.") from exc
        # 年度途中のファイルは追記後も同じ締切時点を再現し、締切以前の訂正は拒否する
        snapshot, digest = verify_jepx_payload(payload, config, year, filename)
        end = config.source_end if year == config.fiscal_years[-1] else None
        annual = parse_annual_csv(snapshot, year, config.encoding, end)
        days.update(annual.days)
        records.append(SourceRecord(year, filename, digest, len(snapshot), len(annual.days) * 48))
    return PriceTable(days), records
