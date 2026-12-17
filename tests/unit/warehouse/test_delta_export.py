"""DuckDBからDelta受け渡し版を作る境界を検証する"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pytest

from jepx_market_analytics.warehouse import delta_export
from jepx_market_analytics.warehouse.catalog_contracts import RelationSpec
from jepx_market_analytics.warehouse.databricks_publish import load_staging_manifest
from jepx_market_analytics.warehouse.delta_export import (
    export_delta_staging,
    validate_delta_staging,
)
from jepx_market_analytics.warehouse.publisher import MarketWarehouseCatalog


def _catalog(database: Path) -> MarketWarehouseCatalog:
    """最小DuckDBを検査済みwarehouseとして扱うテスト台帳を作る"""
    return MarketWarehouseCatalog(
        run_id="public-market-v1-test",
        database=database,
        database_sha256="1" * 64,
        database_fingerprint="2" * 64,
        selected_at="2026-10-16T00:00:00+00:00",
        source_run="../artifacts/test",
        warehouse_contract_version=1,
    )


def test_exports_immutable_parquet_staging(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """正本relationをParquet化し、同じrunの再実行では既存版を再利用する"""
    database = tmp_path / "market.duckdb"
    with duckdb.connect(str(database)) as connection:
        query_schema = "CREATE SCHEMA silver;"
        query_table = "CREATE TABLE silver.market_interval AS SELECT 1 AS value;"
        query_view = (
            "CREATE VIEW silver.market_interval_copy AS SELECT value FROM silver.market_interval;"
        )
        connection.execute(query_schema)
        connection.execute(query_table)
        connection.execute(query_view)
    monkeypatch.setattr(delta_export, "load_market_catalog", lambda _: _catalog(database))
    monkeypatch.setattr(
        delta_export,
        "MARKET_RELATIONS",
        (
            RelationSpec(
                "silver",
                "market_interval",
                "table",
                "受渡30分コマ",
                "テスト用の原子市場データ",
            ),
            RelationSpec(
                "silver",
                "market_interval_copy",
                "view",
                "受渡30分コマ",
                "view物理化のテスト",
            ),
        ),
    )

    output = export_delta_staging(tmp_path / "warehouse", tmp_path / "staging")
    manifest = validate_delta_staging(output)

    assert export_delta_staging(tmp_path / "warehouse", tmp_path / "staging") == output
    assert manifest.warehouse_run_id == "public-market-v1-test"
    assert manifest.relations[0].row_count == 1
    assert manifest.relations[1].kind == "view"
    assert manifest.relations[0].relative_path == "relations/silver/market_interval.parquet"
    assert load_staging_manifest(output).source_database_fingerprint == "2" * 64


def test_rejects_tampered_staging_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Volume転送前後にParquetが変わった場合はDelta公開へ進ませない"""
    database = tmp_path / "market.duckdb"
    with duckdb.connect(str(database)) as connection:
        query_schema = "CREATE SCHEMA bronze;"
        query_table = "CREATE TABLE bronze.source_snapshot AS SELECT 1 AS value;"
        connection.execute(query_schema)
        connection.execute(query_table)
    monkeypatch.setattr(delta_export, "load_market_catalog", lambda _: _catalog(database))
    monkeypatch.setattr(
        delta_export,
        "MARKET_RELATIONS",
        (RelationSpec("bronze", "source_snapshot", "table", "入力版", "テスト"),),
    )
    output = export_delta_staging(tmp_path / "warehouse", tmp_path / "staging")
    parquet = output / "relations" / "bronze" / "source_snapshot.parquet"
    parquet.write_bytes(parquet.read_bytes() + b"changed")

    with pytest.raises(ValueError, match="hash mismatch"):
        validate_delta_staging(output)


def test_databricks_loader_rejects_path_traversal(tmp_path: Path) -> None:
    """manifestを改変してVolume外のfileを読ませる経路を拒否する"""
    staging = tmp_path / "staging"
    staging.mkdir()
    outside = tmp_path / "outside.parquet"
    outside.write_bytes(b"outside")
    (staging / "manifest.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "warehouse_contract_version": 1,
                "warehouse_run_id": "test-run",
                "source_database_sha256": "a" * 64,
                "source_database_fingerprint": "b" * 64,
                "relations": [
                    {
                        "schema": "silver",
                        "name": "market_interval",
                        "kind": "table",
                        "row_count": 1,
                        "relative_path": "../outside.parquet",
                        "sha256": "c" * 64,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="path is invalid"):
        load_staging_manifest(staging)
