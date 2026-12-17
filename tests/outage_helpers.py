"""単体テストと統合テストで共有する小さなHJKS形式CSVを作る"""

import csv
import io

from jepx_market_analytics.data.outage import OUTAGE_COLUMNS


def make_outage_csv() -> bytes:
    """新しい改訂1件を含む3つの停止情報を返す"""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(OUTAGE_COLUMNS)
    base = [
        "東京",
        "発電事業者A",
        "10001",
        "発電所A",
        "火力（ガス）",
        "1号機",
        "100000",
        "計画停止",
        "停止・定期検査等",
        "",
        "2023/05/01 00:00",
        "あり",
        "2023/05/02",
        "定期点検",
    ]
    # 先頭2行で、形式変換後も残すべき同じ停止情報の改訂を表現する
    writer.writerow([*base, "2023/04/01 10:00", ""])
    writer.writerow([*base, "2023/04/02 10:00", ""])
    writer.writerow(
        [
            "九州",
            "発電事業者B",
            "90001",
            "発電所B",
            "火力（石炭）",
            "2号機",
            "200000",
            "計画外停止",
            "停止・設備故障",
            "",
            "2023/06/01 12:30",
            "なし",
            "",
            "設備故障",
            "2023/06/01 13:00",
            "",
        ]
    )
    writer.writerow(
        [
            "四国",
            "発電事業者C",
            "80001",
            "発電所C",
            "水力",
            "3号機",
            "300000",
            "出力低下",
            "低下・その他",
            "50000",
            "2023/07/01 09:00",
            "あり",
            "2023/07/03",
            "出力制約",
            "2023/07/01 09:30",
            "",
        ]
    )
    return output.getvalue().encode("cp932")
