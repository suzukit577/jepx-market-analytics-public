"""Assemble input settings for market DuckDB integration tests."""

import hashlib
import json
from pathlib import Path

import pytest


def _write_area_source(config_dir: Path, payload: bytes) -> tuple[Path, str]:
    """Return settings for a synthetic monthly ZIP and their hash."""
    target = config_dir / "sources" / "local-area-202402.toml"
    target.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(payload).hexdigest()
    target.write_text(
        "\n".join(
            (
                'source_id = "local-area-202402"',
                'provider = "Authorized Local Fixture"',
                'dataset = "area_demand_generation"',
                'area_id = "tokyo"',
                'year_month = "202402"',
                'raw_file = "../../data/raw/local/area/AREA_202402.zip"',
                f'expected_sha256 = "{digest}"',
                'encoding = "cp932"',
            )
        )
        + "\n",
        encoding="utf-8",
    )
    return target, digest


def _write_area_raw(project: Path, payload: bytes, digest: str) -> None:
    """Store ZIP bytes and retrieval time in separate fixture files."""
    raw = project / "data" / "raw" / "local" / "area"
    raw.mkdir(parents=True)
    archive = raw / "AREA_202402.zip"
    archive.write_bytes(payload)
    archive.with_suffix(".download.json").write_text(
        json.dumps(
            {
                "filename": archive.name,
                "sha256": digest,
                "downloaded_at": "2024-03-01T00:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )


@pytest.fixture
def warehouse_config_path(
    jepx_source_config_path: Path,
    price_sensitivity_source_config_path: Path,
    interconnector_source_config_path: Path,
    outage_csv: bytes,
    area_energy_zip: bytes,
) -> Path:
    """Point DuckDB build settings to synthetic inputs and test destinations."""
    template = Path(__file__).resolve().parents[1] / "configs" / "warehouse.toml"
    text = template.read_text(encoding="utf-8")
    old_jepx_hash = next(
        line.split('"')[1] for line in text.splitlines() if line.startswith("source_config_sha256")
    )
    old_sensitivity_hash = next(
        line.split('"')[1]
        for line in text.splitlines()
        if line.startswith("price_sensitivity_source_config_sha256")
    )
    old_interconnector_hash = next(
        line.split('"')[1]
        for line in text.splitlines()
        if line.startswith("interconnector_source_config_sha256")
    )
    config_dir = jepx_source_config_path.parent.parent
    mapping_template = template.parent / "interconnector-boundaries.toml"
    (config_dir / "interconnector-boundaries.toml").write_bytes(mapping_template.read_bytes())
    area_source, area_digest = _write_area_source(config_dir, area_energy_zip)
    replacements = {
        old_jepx_hash: hashlib.sha256(jepx_source_config_path.read_bytes()).hexdigest(),
        'jepx_source_config = "sources/jepx-20261003.toml"': (
            'jepx_source_config = "sources/jepx-test.toml"'
        ),
        "ce5de1885e1d507abed5df69b2d313cd813fa96cf56cee9021d5284130381900": (
            hashlib.sha256(outage_csv).hexdigest()
        ),
        "outages_20261003T022321Z.csv": "outages.csv",
        'delivery_end = "2026-10-03"': 'delivery_end = "2024-03-31"',
        'price_sensitivity_source_config = "sources/jepx-price-sensitivity-20261003.toml"': (
            'price_sensitivity_source_config = "sources/jepx-price-sensitivity-test.toml"'
        ),
        old_sensitivity_hash: hashlib.sha256(
            price_sensitivity_source_config_path.read_bytes()
        ).hexdigest(),
        'interconnector_source_config = "sources/occto-interconnector-20261003.toml"': (
            'interconnector_source_config = "sources/occto-interconnector-test.toml"'
        ),
        old_interconnector_hash: hashlib.sha256(
            interconnector_source_config_path.read_bytes()
        ).hexdigest(),
    }
    for before, after in replacements.items():
        text = text.replace(before, after)
    area_section = (
        'area_energy_source_config = "sources/local-area-202402.toml"\n'
        "area_energy_source_config_sha256 = "
        f'"{hashlib.sha256(area_source.read_bytes()).hexdigest()}"\n\n'
    )
    text = text.replace("[hjks]\n", area_section + "[hjks]\n", 1)
    target = config_dir / "warehouse.toml"
    target.write_text(text, encoding="utf-8")
    project = config_dir.parent
    outage_raw = project / "data" / "raw" / "hjks"
    outage_raw.mkdir(parents=True)
    (outage_raw / "outages.csv").write_bytes(outage_csv)
    _write_area_raw(project, area_energy_zip, area_digest)
    return target


@pytest.fixture
def risk_config_path(jepx_source_config_path: Path) -> Path:
    """Point risk settings to synthetic JEPX inputs and test destinations."""
    template = Path(__file__).resolve().parents[1] / "configs" / "risk.toml"
    text = template.read_text(encoding="utf-8")
    old_hash = next(
        line.split('"')[1] for line in text.splitlines() if line.startswith("source_config_sha256")
    )
    replacements = {
        old_hash: hashlib.sha256(jepx_source_config_path.read_bytes()).hexdigest(),
        'jepx_source_config = "sources/jepx-20261003.toml"': (
            'jepx_source_config = "sources/jepx-test.toml"'
        ),
        'delivery_end = "2026-10-03"': 'delivery_end = "2024-03-31"',
        "monte_carlo_simulations = 100000": "monte_carlo_simulations = 2000",
    }
    for before, after in replacements.items():
        text = text.replace(before, after)
    target = jepx_source_config_path.parent.parent / "risk.toml"
    target.write_text(text, encoding="utf-8")
    return target
