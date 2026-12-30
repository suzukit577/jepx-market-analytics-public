"""Create a deterministic ZIP mimicking Tokyo area supply and demand."""

import csv
import io
from calendar import monthrange
from datetime import date, timedelta
from zipfile import ZIP_DEFLATED, ZipFile

TOKENS = ("BGKEI", "JISEKI", "YOSOKU")


def _daily_csv(day: date, token: str, *, bad_clock: bool = False) -> bytes:
    """Reproduce two official header formats without real records."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    if token == "JISEKI":
        writer.writerow(("ファイル更新日", "ファイル更新時間", "対象年月日"))
        writer.writerow(((day + timedelta(days=1)).strftime("%Y%m%d"), "00:05:00", f"{day:%Y%m%d}"))
        writer.writerow(
            (
                "日付",
                "時間コマ",
                "時間帯＿自",
                "時間帯＿至",
                "エリア総需要量",
                "エリア総発電量",
                "エリア風力・太陽光発電量",
            )
        )
    else:
        writer.writerow(
            (
                "ファイル更新日(yyyymmdd)",
                "ファイル更新時間(HH:MI:SS)",
                "対象年月日(yyyymmdd)",
            )
        )
        writer.writerow((f"{day:%Y%m%d}", "23:39:00", f"{day:%Y%m%d}"))
        writer.writerow(
            (
                "日付(yyyymmdd)",
                "時間コマ(1時～48時)",
                "時間帯_自(HH:MI)",
                "時間帯_至(HH:MI)",
                "エリア総需要量[30分kWh]",
                "エリア総発電量[30分kWh]",
                "エリア風力・太陽光発電量[30分kWh]",
            )
        )
    for slot in range(1, 49):
        start = 30 * (slot - 1)
        end = 30 * slot
        if token == "JISEKI":
            start_text = f"{start // 60}:{start % 60:02d}"
            end_text = "0:00" if slot == 48 else f"{end // 60}:{end % 60:02d}"
        else:
            start_text = f"{start // 60:02d}{start % 60:02d}"
            end_text = "2400" if slot == 48 else f"{end // 60:02d}{end % 60:02d}"
        if bad_clock and token == "JISEKI" and day.day == 1 and slot == 1:
            start_text = "0:30"
        writer.writerow(
            (f"{day:%Y%m%d}", slot, start_text, end_text, 10_000 + slot, 9_000 + slot, 1_000)
        )
    return output.getvalue().encode("cp932")


def make_area_energy_zip(
    year_month: str = "202402", *, missing_member: bool = False, bad_clock: bool = False
) -> bytes:
    """Generate a ZIP with all three series for each day of the month."""
    year, month = int(year_month[:4]), int(year_month[4:])
    output = io.BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for number in range(1, monthrange(year, month)[1] + 1):
            day = date(year, month, number)
            for token in TOKENS:
                if missing_member and number == 1 and token == "JISEKI":
                    continue
                archive.writestr(
                    f"AREA_{token}_{day:%Y%m%d}.csv",
                    _daily_csv(day, token, bad_clock=bad_clock),
                )
    return output.getvalue()
