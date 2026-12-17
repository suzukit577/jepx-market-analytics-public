"""公開データと同じ形式で、外部接続に依存しないテスト用データを作る"""

import csv
import hashlib
import io
import math
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest

from jepx_market_analytics.data.config import JepxDataConfig
from jepx_market_analytics.data.contracts import JST
from jepx_market_analytics.data.price import SOURCE_COLUMNS, PriceSlot, PriceTable
from tests.area_energy_helpers import make_area_energy_zip
from tests.outage_helpers import make_outage_csv
from tests.price_sensitivity_helpers import make_price_sensitivity_csv

pytest_plugins = (
    "tests.interconnector_fixtures",
    "tests.market_fixtures",
    "tests.risk_fixtures",
)


@pytest.fixture(scope="session")
def annual_csv() -> bytes:
    """市場観測値を使わず、閏日を含む完全年度を生成する"""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(SOURCE_COLUMNS)
    day = date(2023, 4, 1)
    end = date(2024, 4, 1)
    while day < end:
        day_index = (day - date(2023, 4, 1)).days
        for code in range(1, 49):
            # 決定論的なtrendとcycleで、元市場データなしに時系列契約を検査する
            price = 8 + day_index * 0.004 + 2 * math.sin(2 * math.pi * (code - 1) / 48)
            price += 0.3 * day.weekday()
            values = ["1.00"] * 17
            values[3] = f"{price:.2f}"
            writer.writerow([day.strftime("%Y/%m/%d"), str(code), *values])
        day += timedelta(days=1)
    return output.getvalue().encode("cp932")


@pytest.fixture(scope="session")
def price_sensitivity_csv(annual_csv: bytes) -> bytes:
    """市場CSVと同じ時刻軸を持つ価格感応度CSVを生成する"""
    return make_price_sensitivity_csv(annual_csv)


@pytest.fixture(scope="session")
def outage_csv() -> bytes:
    """公表改訂行1件を含む3つのlogical停止を生成する"""
    return make_outage_csv()


@pytest.fixture(scope="session")
def area_energy_zip() -> bytes:
    """閏月の各日について実績・予測・BG計画を生成する"""
    return make_area_energy_zip()


@pytest.fixture
def jepx_source_config_path(tmp_path: Path, annual_csv: bytes) -> Path:
    """1年度の合成CSVを固定するJEPX入力設定を作る"""
    project = tmp_path / "project"
    config = project / "configs" / "sources" / "jepx-test.toml"
    config.parent.mkdir(parents=True)
    raw = project / "data" / "raw" / "jepx"
    raw.mkdir(parents=True)
    (raw / "spot_summary_2023.csv").write_bytes(annual_csv)
    digest = hashlib.sha256(annual_csv).hexdigest()
    config.write_text(
        "\n".join(
            (
                'source_id = "jepx-test"',
                "",
                "[data]",
                'raw_dir = "../../data/raw/jepx"',
                'file_template = "spot_summary_{fiscal_year}.csv"',
                "fiscal_years = [2023]",
                'encoding = "cp932"',
                'source_end = "2024-03-31"',
                "",
                "[data.expected_sha256]",
                f'"2023" = "{digest}"',
            )
        )
        + "\n",
        encoding="utf-8",
    )
    return config


@pytest.fixture
def price_sensitivity_source_config_path(
    jepx_source_config_path: Path,
    price_sensitivity_csv: bytes,
) -> Path:
    """1年度の合成価格感応度CSVと固定設定を同じテストprojectへ置く"""
    config = jepx_source_config_path.with_name("jepx-price-sensitivity-test.toml")
    raw = jepx_source_config_path.parents[2] / "data" / "raw" / "jepx" / "price_sensitivity"
    raw.mkdir(parents=True)
    filename = "virtualprice_2023.csv"
    (raw / filename).write_bytes(price_sensitivity_csv)
    digest = hashlib.sha256(price_sensitivity_csv).hexdigest()
    config.write_text(
        "\n".join(
            (
                'source_id = "jepx-price-sensitivity-test"',
                "",
                "[data]",
                'raw_dir = "../../data/raw/jepx/price_sensitivity"',
                'file_template = "virtualprice_{fiscal_year}.csv"',
                "fiscal_years = [2023]",
                'encoding = "cp932"',
                'source_end = "2024-03-31"',
                "",
                "[data.expected_sha256]",
                f'"2023" = "{digest}"',
            )
        )
        + "\n",
        encoding="utf-8",
    )
    return config


@pytest.fixture
def partial_jepx_config(annual_csv: bytes, tmp_path: Path) -> JepxDataConfig:
    """年度末まで追記されたCSVから、初日だけを固定する設定を作る"""
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    (raw_dir / "spot_summary_2023.csv").write_bytes(annual_csv)
    # ヘッダーと初日48コマは、年度途中の取得時点で存在した元バイト列に相当する
    snapshot = b"".join(annual_csv.splitlines(keepends=True)[:49])
    return JepxDataConfig(
        raw_dir=raw_dir,
        file_template="spot_summary_{fiscal_year}.csv",
        fiscal_years=[2023],
        encoding="cp932",
        expected_sha256={"2023": hashlib.sha256(snapshot).hexdigest()},
        source_end=date(2023, 4, 1),
    )


@pytest.fixture
def price_table() -> PriceTable:
    """同コマlagと母集団統計が既知の12日分を作る"""
    days = {}
    for index in range(12):
        day = date(2024, 1, 1) + timedelta(days=index)
        midnight = datetime.combine(day, time(), JST)
        days[day] = tuple(
            PriceSlot(midnight + timedelta(minutes=30 * slot), index * 100.0 + slot, midnight)
            for slot in range(48)
        )
    return PriceTable(days)
