"""検査済みDuckDBをDelta公開前のParquet受け渡し版へ変換する"""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import uuid4

import duckdb

from jepx_market_analytics.core.artifacts import sha256_file, write_json
from jepx_market_analytics.warehouse.market_catalog_relations import MARKET_RELATIONS
from jepx_market_analytics.warehouse.publisher import load_market_catalog

STAGING_SCHEMA_VERSION = 1
_SAFE_RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


@dataclass(frozen=True)
class DeltaStagingRelation:
    """1つのDuckDB relationから作ったParquetの検査情報を表す"""

    schema: str
    name: str
    kind: str
    row_count: int
    relative_path: str
    sha256: str


@dataclass(frozen=True)
class DeltaStagingManifest:
    """Delta公開前の受け渡し版と元warehouseの対応を表す"""

    schema_version: int
    warehouse_contract_version: int
    warehouse_run_id: str
    source_database_sha256: str
    source_database_fingerprint: str
    relations: tuple[DeltaStagingRelation, ...]

    def to_dict(self) -> dict[str, object]:
        """JSONへ保存できる辞書へ変換する"""
        return {
            "schema_version": self.schema_version,
            "warehouse_contract_version": self.warehouse_contract_version,
            "warehouse_run_id": self.warehouse_run_id,
            "source_database_sha256": self.source_database_sha256,
            "source_database_fingerprint": self.source_database_fingerprint,
            "relations": [asdict(relation) for relation in self.relations],
        }


def _quoted_identifier(value: str) -> str:
    """正本のrelation名をDuckDB識別子として安全に引用する"""
    return '"' + value.replace('"', '""') + '"'


def _load_manifest(path: Path) -> DeltaStagingManifest:
    """既存の受け渡し版を厳密に読み、再実行時の上書きを避ける"""
    try:
        raw: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read Delta staging manifest: {exc}") from exc
    if not isinstance(raw, dict) or not isinstance(raw.get("relations"), list):
        raise ValueError("Delta staging manifest must contain a relation list.")
    try:
        relations = tuple(DeltaStagingRelation(**record) for record in raw["relations"])
        return DeltaStagingManifest(
            schema_version=int(raw["schema_version"]),
            warehouse_contract_version=int(raw["warehouse_contract_version"]),
            warehouse_run_id=str(raw["warehouse_run_id"]),
            source_database_sha256=str(raw["source_database_sha256"]),
            source_database_fingerprint=str(raw["source_database_fingerprint"]),
            relations=relations,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Delta staging manifest has an invalid contract.") from exc


def validate_delta_staging(directory: Path) -> DeltaStagingManifest:
    """manifestと全Parquetのパス、hash、件数を再検査する"""
    root = directory.resolve()
    manifest = _load_manifest(root / "manifest.json")
    if manifest.schema_version != STAGING_SCHEMA_VERSION:
        raise ValueError("Delta staging schema version is unsupported.")
    if not _SAFE_RUN_ID.fullmatch(manifest.warehouse_run_id):
        raise ValueError("Delta staging run ID is invalid.")
    seen: set[tuple[str, str]] = set()
    for relation in manifest.relations:
        key = (relation.schema, relation.name)
        if key in seen:
            raise ValueError(
                f"Delta staging relation is duplicated: {relation.schema}.{relation.name}"
            )
        seen.add(key)
        path = (root / relation.relative_path).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"Delta staging path is invalid: {relation.relative_path}")
        if sha256_file(path) != relation.sha256:
            raise ValueError(f"Delta staging hash mismatch: {relation.relative_path}")
        query_count = "SELECT count(*) FROM read_parquet(?);"
        with duckdb.connect() as connection:
            row = connection.execute(query_count, (str(path),)).fetchone()
        if row is None:
            raise ValueError(f"Delta staging row count is unavailable: {relation.relative_path}")
        observed = int(row[0])
        if observed != relation.row_count:
            raise ValueError(f"Delta staging row count mismatch: {relation.relative_path}")
    return manifest


def export_delta_staging(warehouse_dir: Path, output_root: Path) -> Path:
    """検査済みwarehouseの全公開relationを不変のParquet版へ書き出す"""
    catalog = load_market_catalog(warehouse_dir)
    if not _SAFE_RUN_ID.fullmatch(catalog.run_id):
        raise ValueError("Warehouse run ID cannot be used as a staging directory name.")
    output_root.mkdir(parents=True, exist_ok=True)
    destination = output_root / catalog.run_id
    if destination.exists():
        manifest = validate_delta_staging(destination)
        if manifest.source_database_fingerprint != catalog.database_fingerprint:
            raise ValueError("Existing Delta staging directory belongs to another warehouse.")
        return destination

    temporary = output_root / f".{catalog.run_id}-{uuid4().hex}"
    relations: list[DeltaStagingRelation] = []
    try:
        with duckdb.connect(str(catalog.database), read_only=True) as connection:
            for spec in MARKET_RELATIONS:
                relative_path = Path("relations") / spec.schema / f"{spec.name}.parquet"
                target = temporary / relative_path
                target.parent.mkdir(parents=True, exist_ok=True)
                qualified_relation_sql_literal = (
                    f"{_quoted_identifier(spec.schema)}.{_quoted_identifier(spec.name)}"
                )
                query_count = f"SELECT count(*) FROM {qualified_relation_sql_literal};"  # nosec B608 # 正本relation名を引用済み識別子だけに限定
                query_copy = (
                    f"COPY {qualified_relation_sql_literal} TO ? "
                    "(FORMAT PARQUET, COMPRESSION ZSTD);"
                )
                row = connection.execute(query_count).fetchone()
                if row is None:
                    raise ValueError(f"Cannot count warehouse relation {spec.qualified_name}.")
                connection.execute(query_copy, (str(target),))
                relations.append(
                    DeltaStagingRelation(
                        schema=spec.schema,
                        name=spec.name,
                        kind=spec.kind,
                        row_count=int(row[0]),
                        relative_path=relative_path.as_posix(),
                        sha256=sha256_file(target),
                    )
                )
        manifest = DeltaStagingManifest(
            schema_version=STAGING_SCHEMA_VERSION,
            warehouse_contract_version=catalog.warehouse_contract_version,
            warehouse_run_id=catalog.run_id,
            source_database_sha256=catalog.database_sha256,
            source_database_fingerprint=catalog.database_fingerprint,
            relations=tuple(relations),
        )
        write_json(temporary / "manifest.json", manifest.to_dict())
        validate_delta_staging(temporary)
        temporary.replace(destination)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return destination
