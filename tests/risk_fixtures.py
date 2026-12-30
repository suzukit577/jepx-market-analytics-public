"""Prepare synthetic risk backtest and public warehouse settings."""

import hashlib
from pathlib import Path

import pytest


@pytest.fixture
def risk_backtest_config_path(jepx_source_config_path: Path) -> Path:
    """Configure a one-day synthetic backtest with a 364-day window."""
    template = Path(__file__).resolve().parents[1] / "configs" / "risk-backtest.toml"
    text = template.read_text(encoding="utf-8")
    # Omit only the trailing optional diagnostics because the fixture lacks an interconnector state
    # database.
    text = text.split("\n[market_state]\n", maxsplit=1)[0] + "\n"
    old_hash = next(
        line.split('"')[1] for line in text.splitlines() if line.startswith("source_config_sha256")
    )
    replacements = {
        old_hash: hashlib.sha256(jepx_source_config_path.read_bytes()).hexdigest(),
        'jepx_source_config = "sources/jepx-20261003.toml"': (
            'jepx_source_config = "sources/jepx-test.toml"'
        ),
        'delivery_end = "2026-10-03"': 'delivery_end = "2024-03-31"',
        "estimation_window_days = 365": "estimation_window_days = 364",
        'evaluation_start = "2024-04-01"': 'evaluation_start = "2024-03-31"',
        'evaluation_end = "2026-10-03"': 'evaluation_end = "2024-03-31"',
        "monte_carlo_simulations = 100000": "monte_carlo_simulations = 2000",
    }
    for before, after in replacements.items():
        text = text.replace(before, after)
    target = jepx_source_config_path.parent.parent / "risk-backtest.toml"
    target.write_text(text, encoding="utf-8")
    return target


@pytest.fixture
def public_warehouse_config_path(
    jepx_source_config_path: Path,
    price_sensitivity_source_config_path: Path,
    interconnector_source_config_path: Path,
) -> Path:
    """Configure a warehouse using only the three publishable datasets."""
    template = Path(__file__).resolve().parents[1] / "configs" / "public-market.toml"
    text = template.read_text(encoding="utf-8")
    config_dir = jepx_source_config_path.parent.parent
    mapping = template.parent / "interconnector-boundaries.toml"
    (config_dir / "interconnector-boundaries.toml").write_bytes(mapping.read_bytes())
    source_replacements = {
        'jepx_source_config = "sources/jepx-20261003.toml"': (
            'jepx_source_config = "sources/jepx-test.toml"'
        ),
        'price_sensitivity_source_config = "sources/jepx-price-sensitivity-20261003.toml"': (
            'price_sensitivity_source_config = "sources/jepx-price-sensitivity-test.toml"'
        ),
        'interconnector_source_config = "sources/occto-interconnector-20261003.toml"': (
            'interconnector_source_config = "sources/occto-interconnector-test.toml"'
        ),
        'delivery_end = "2026-10-03"': 'delivery_end = "2024-03-31"',
    }
    for before, after in source_replacements.items():
        text = text.replace(before, after)
    hash_replacements = {
        next(
            line.split('"')[1]
            for line in text.splitlines()
            if line.startswith("source_config_sha256")
        ): hashlib.sha256(jepx_source_config_path.read_bytes()).hexdigest(),
        next(
            line.split('"')[1]
            for line in text.splitlines()
            if line.startswith("price_sensitivity_source_config_sha256")
        ): hashlib.sha256(price_sensitivity_source_config_path.read_bytes()).hexdigest(),
        next(
            line.split('"')[1]
            for line in text.splitlines()
            if line.startswith("interconnector_source_config_sha256")
        ): hashlib.sha256(interconnector_source_config_path.read_bytes()).hexdigest(),
    }
    for before, after in hash_replacements.items():
        text = text.replace(before, after)
    target = config_dir / "public-market.toml"
    target.write_text(text, encoding="utf-8")
    return target
