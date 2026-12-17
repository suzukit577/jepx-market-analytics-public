"""DuckDB構築設定が固定した入力と分析期間を結ぶことを検証する"""

from pathlib import Path

import pytest

from jepx_market_analytics.core.config import ConfigError
from jepx_market_analytics.warehouse.config import (
    load_market_area_energy_source,
    load_market_interconnector_mapping,
    load_market_interconnector_source,
    load_market_price_sensitivity_source,
    load_market_source,
    load_warehouse_config,
)


def test_loads_warehouse_config_and_sources(warehouse_config_path: Path) -> None:
    """設定ファイルを基準にJEPX、HJKS、需給データのパスを解決する"""
    config = load_warehouse_config(warehouse_config_path)
    source = load_market_source(config)
    area_source = load_market_area_energy_source(config)
    sensitivity = load_market_price_sensitivity_source(config)
    interconnector = load_market_interconnector_source(config)
    mapping = load_market_interconnector_mapping(config)
    assert config.build_id == "warehouse-baseline-v1"
    assert source.source_id == "jepx-test"
    assert area_source.source_id == "local-area-202402"
    assert sensitivity.source_id == "jepx-price-sensitivity-test"
    assert interconnector.source_id == "occto-interconnector-test"
    assert len(mapping.boundaries) == 13
    assert config.analysis.congestion_threshold == 0.99
    assert config.hjks.raw_file.name == "outages.csv"


def test_rejects_changed_source_config(warehouse_config_path: Path) -> None:
    """参照後に変更されたJEPX設定を、同じ入力版として受理しない"""
    source = warehouse_config_path.parent / "sources" / "jepx-test.toml"
    source.write_text(source.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="SHA-256 mismatch"):
        load_market_source(load_warehouse_config(warehouse_config_path))


def test_rejects_period_outside_source_snapshot(warehouse_config_path: Path) -> None:
    """元版の終端より後を記述分析期間に含めない"""
    text = warehouse_config_path.read_text(encoding="utf-8")
    warehouse_config_path.write_text(
        text.replace('delivery_end = "2024-03-31"', 'delivery_end = "2024-04-01"'),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="inside the source snapshot"):
        load_market_source(load_warehouse_config(warehouse_config_path))


def test_rejects_changed_price_sensitivity_config(warehouse_config_path: Path) -> None:
    """参照後に変わった価格感応度設定を同じ入力版として受理しない"""
    source = warehouse_config_path.parent / "sources" / "jepx-price-sensitivity-test.toml"
    source.write_text(source.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="SHA-256 mismatch"):
        load_market_price_sensitivity_source(load_warehouse_config(warehouse_config_path))


def test_rejects_changed_area_energy_source_config(warehouse_config_path: Path) -> None:
    """参照後に変更された需給設定を、同じ入力版として受理しない"""
    source = warehouse_config_path.parent / "sources" / "local-area-202402.toml"
    source.write_text(source.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="SHA-256 mismatch"):
        load_market_area_energy_source(load_warehouse_config(warehouse_config_path))


def test_rejects_area_energy_month_outside_analysis(warehouse_config_path: Path) -> None:
    """分析期間と重ならない需給月を組み合わせない"""
    text = warehouse_config_path.read_text(encoding="utf-8")
    text = text.replace('delivery_start = "2023-04-01"', 'delivery_start = "2023-04-01"')
    text = text.replace('delivery_end = "2024-03-31"', 'delivery_end = "2023-12-31"')
    warehouse_config_path.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError, match="must overlap"):
        load_market_area_energy_source(load_warehouse_config(warehouse_config_path))


def test_rejects_changed_interconnector_mapping(warehouse_config_path: Path) -> None:
    """方向定義の変更を同じ分析設定として受理しない"""
    mapping = warehouse_config_path.parent / "interconnector-boundaries.toml"
    mapping.write_text(mapping.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="SHA-256 mismatch"):
        load_market_interconnector_mapping(load_warehouse_config(warehouse_config_path))
