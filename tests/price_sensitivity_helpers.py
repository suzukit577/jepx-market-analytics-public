"""JEPX価格感応度の公開形式に合わせた合成CSVを作る"""

from __future__ import annotations

import csv
import io


def make_price_sensitivity_csv(annual_csv: bytes) -> bytes:
    """市場CSVの時刻軸と価格を使い、決定論的な仮想価格を作る"""
    source = csv.reader(io.StringIO(annual_csv.decode("cp932"), newline=""), strict=True)
    next(source)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        (
            "年月日",
            "時刻コード",
            "システムプライス",
            "売500MW",
            "買500MW",
            "売1000MW",
            "買1000MW",
            "売5000MW",
            "買5000MW",
        )
    )
    for row in source:
        price = float(row[5])
        writer.writerow(
            (
                row[0],
                row[1],
                f"{price:.2f}",
                f"{max(0.01, price - 0.10):.2f}",
                f"{price + 0.10:.2f}",
                f"{max(0.01, price - 0.20):.2f}",
                f"{price + 0.20:.2f}",
                f"{max(0.01, price - 1.00):.2f}",
                f"{price + 1.00:.2f}",
            )
        )
    return output.getvalue().encode("cp932")
