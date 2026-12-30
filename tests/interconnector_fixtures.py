"""Prepare an OCCTO flow snapshot for market DuckDB integration tests."""

import hashlib
import json
from datetime import date
from pathlib import Path

import pytest

from tests.interconnector_helpers import make_interconnector_csv


@pytest.fixture
def interconnector_source_config_path(jepx_source_config_path: Path) -> Path:
    """Pair synthetic five-minute readings on the final analysis day with monthly pins."""
    project = jepx_source_config_path.parents[2]
    raw = project / "data" / "raw" / "occto" / "interconnector_flow"
    raw.mkdir(parents=True)
    payload = make_interconnector_csv(date(2024, 3, 31))
    filename = "interconnector_flow_202403.csv"
    target = raw / filename
    target.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    target.with_suffix(".download.json").write_text(
        json.dumps({"downloaded_at": "2024-04-01T00:00:00+09:00"}),
        encoding="utf-8",
    )
    config = jepx_source_config_path.with_name("occto-interconnector-test.toml")
    config.write_text(
        "\n".join(
            (
                'source_id = "occto-interconnector-test"',
                "",
                "[data]",
                'raw_dir = "../../data/raw/occto/interconnector_flow"',
                'file_template = "interconnector_flow_{year_month}.csv"',
                'start_date = "2024-03-31"',
                'end_date = "2024-03-31"',
                'encoding = "cp932"',
                'interconnector_codes = ["01"]',
                "request_delay_seconds = 1.0",
                "",
                "[data.expected_sha256]",
                f'"2024-03" = "{digest}"',
            )
        )
        + "\n",
        encoding="utf-8",
    )
    return config
