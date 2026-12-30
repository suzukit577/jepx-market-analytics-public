"""Check Tokyo supply and demand ZIP integrity, units and information times."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from jepx_market_analytics.data.area_energy import (
    load_area_energy_snapshot,
    parse_area_energy_archive,
)
from jepx_market_analytics.data.config import AreaEnergySourceConfig
from jepx_market_analytics.data.contracts import JST, DataError
from jepx_market_analytics.warehouse.area_energy_metrics import summarize_area_energy
from tests.area_energy_helpers import make_area_energy_zip


def _config(path: Path, payload: bytes) -> AreaEnergySourceConfig:
    """Pin one synthetic ZIP for strict validation."""
    return AreaEnergySourceConfig(
        source_id="local-area-202402",
        provider="Authorized Local Fixture",
        dataset="area_demand_generation",
        area_id="tokyo",
        year_month="202402",
        raw_file=path,
        expected_sha256=hashlib.sha256(payload).hexdigest(),
        encoding="cp932",
    )


def test_archive_preserves_three_series_and_rejects_unknown_availability(
    area_energy_zip: bytes,
) -> None:
    rows = parse_area_energy_archive(area_energy_zip, "202402")
    assert len(rows) == 29 * 3 * 48
    first = rows[0]
    assert first.series == "actual"
    assert first.delivery_start == datetime(2024, 2, 1, tzinfo=JST)
    assert first.demand_mwh == pytest.approx(10.001)
    assert first.source_updated_at == datetime(2024, 2, 2, 0, 5, tzinfo=JST)
    assert first.available_at is None
    assert first.availability_basis == "unavailable_in_historical_archive"


@pytest.mark.parametrize(
    "payload",
    [
        b"not-a-zip",
        make_area_energy_zip(missing_member=True),
        make_area_energy_zip(bad_clock=True),
    ],
)
def test_invalid_archive_fails_without_repair(payload: bytes) -> None:
    with pytest.raises(DataError):
        parse_area_energy_archive(payload, "202402")


def test_snapshot_requires_matching_acquisition_record(
    area_energy_zip: bytes, tmp_path: Path
) -> None:
    archive = tmp_path / "AREA_202402.zip"
    archive.write_bytes(area_energy_zip)
    config = _config(archive, area_energy_zip)
    with pytest.raises(DataError, match="acquisition record"):
        load_area_energy_snapshot(config)
    archive.with_suffix(".download.json").write_text(
        json.dumps(
            {
                "filename": archive.name,
                "sha256": config.expected_sha256,
                "downloaded_at": "2024-03-01T00:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )
    snapshot = load_area_energy_snapshot(config)
    summary = summarize_area_energy(snapshot)
    # Without ZIP publication history, update time alone cannot establish forecast availability.
    assert summary.verified_available_intervals == 0
    assert summary.dayahead_origin_eligible_intervals == 0
    assert summary.actual_intervals == 29 * 48


def test_source_config_rejects_mismatched_filename(tmp_path: Path) -> None:
    payload = make_area_energy_zip()
    with pytest.raises(ValueError, match="raw_file"):
        _config(tmp_path / "unexpected.zip", payload)
