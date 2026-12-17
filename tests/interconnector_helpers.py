"""OCCTOの実ファイルを使わず、16列・5分値の合成CSVを作る"""

import csv
import io
from datetime import date

from jepx_market_analytics.data.interconnector_contracts import SOURCE_COLUMNS


def make_interconnector_csv(
    day: date = date(2025, 4, 1),
    name: str = "北海道・本州間電力連系設備",
) -> bytes:
    """1つの連系線と受渡日について、欠けのない288点を生成する"""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(SOURCE_COLUMNS)
    for slot in range(1, 289):
        end_minute = slot * 5
        hour, minute = divmod(end_minute, 60)
        actual = -200.0 if slot % 2 else 300.0
        writer.writerow(
            (
                name,
                day.strftime("%Y/%m/%d"),
                f"{hour:02d}:{minute:02d}",
                "1000",
                "-900",
                "0",
                "0",
                "100",
                "-100",
                "400",
                "-400",
                "500",
                "500",
                f"{actual:.1f}",
                "0",
                "0",
            )
        )
    return output.getvalue().encode("cp932")
