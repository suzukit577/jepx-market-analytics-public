"""Parquet受け渡し版をUnity Catalogの版管理Delta表へ公開する"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pyspark.sql import SparkSession  # type: ignore[import-not-found]

_SAFE_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_SAFE_RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


@dataclass(frozen=True)
class StagedRelation:
    """Databricksへ公開する1つのParquet relationを表す"""

    schema: str
    name: str
    row_count: int
    relative_path: str
    sha256: str


@dataclass(frozen=True)
class StagingManifest:
    """ローカルwarehouseとDelta公開版の照合情報を表す"""

    warehouse_run_id: str
    warehouse_contract_version: int
    source_database_sha256: str
    source_database_fingerprint: str
    relations: tuple[StagedRelation, ...]


def _sha256_file(path: Path) -> str:
    """大きなParquetをメモリーへ載せずSHA-256で照合する"""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def _identifier(value: str) -> str:
    """動的なcatalogとschemaを安全な識別子へ限定する"""
    if not _SAFE_IDENTIFIER.fullmatch(value):
        raise ValueError(f"Invalid Unity Catalog identifier: {value!r}")
    return f"`{value}`"


def load_staging_manifest(directory: Path) -> StagingManifest:
    """Volume上のmanifestと全Parquetを公開前に再検査する"""
    root = directory.resolve()
    try:
        raw: object = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read staging manifest: {exc}") from exc
    if not isinstance(raw, dict) or raw.get("schema_version") != 1:
        raise ValueError("Staging manifest schema version is unsupported.")
    run_id = raw.get("warehouse_run_id")
    relation_records = raw.get("relations")
    if not isinstance(run_id, str) or not _SAFE_RUN_ID.fullmatch(run_id):
        raise ValueError("Staging manifest has an invalid warehouse run ID.")
    if not isinstance(relation_records, list) or not relation_records:
        raise ValueError("Staging manifest has no relations.")
    relations: list[StagedRelation] = []
    seen: set[tuple[str, str]] = set()
    for record in relation_records:
        if not isinstance(record, dict):
            raise ValueError("Staging relation must be an object.")
        try:
            relation = StagedRelation(
                schema=str(record["schema"]),
                name=str(record["name"]),
                row_count=int(record["row_count"]),
                relative_path=str(record["relative_path"]),
                sha256=str(record["sha256"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Staging relation has an invalid contract.") from exc
        _identifier(relation.schema)
        _identifier(relation.name)
        key = (relation.schema, relation.name)
        if key in seen or relation.row_count < 0:
            raise ValueError(f"Staging relation is duplicated or invalid: {key}")
        seen.add(key)
        path = (root / relation.relative_path).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"Staging relation path is invalid: {relation.relative_path}")
        if _sha256_file(path) != relation.sha256:
            raise ValueError(f"Staging relation hash mismatch: {relation.relative_path}")
        relations.append(relation)
    try:
        return StagingManifest(
            warehouse_run_id=run_id,
            warehouse_contract_version=int(raw["warehouse_contract_version"]),
            source_database_sha256=str(raw["source_database_sha256"]),
            source_database_fingerprint=str(raw["source_database_fingerprint"]),
            relations=tuple(relations),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Staging manifest has incomplete warehouse metadata.") from exc


def _ensure_release_table(spark: SparkSession, catalog: str) -> str:
    """公開版の切替点となるrelease台帳を先に用意する"""
    qualified_table_sql_literal = f"{_identifier(catalog)}.`operations`.`warehouse_release`"
    query = f"""  # nosec B608 # catalogとrelation名を許可文字だけに限定
        CREATE TABLE IF NOT EXISTS {qualified_table_sql_literal} (
            warehouse_run_id STRING NOT NULL
            , warehouse_contract_version BIGINT NOT NULL
            , source_database_sha256 STRING NOT NULL
            , source_database_fingerprint STRING NOT NULL
            , relation_count BIGINT NOT NULL
            , total_rows BIGINT NOT NULL
            , published_at TIMESTAMP NOT NULL
            , status STRING NOT NULL
        )
        USING DELTA
        ;
    """
    spark.sql(query)
    return qualified_table_sql_literal


def _create_current_view(
    spark: SparkSession,
    catalog: str,
    relation: StagedRelation,
    release_table: str,
) -> None:
    """完了releaseだけを元のrelation名で参照できるviewへ結ぶ"""
    schema = _identifier(relation.schema)
    name = _identifier(relation.name)
    history_table_sql_literal = (
        f"{_identifier(catalog)}.{schema}.{_identifier(relation.name + '_history')}"
    )
    current_view_sql_literal = f"{_identifier(catalog)}.{schema}.{name}"
    release_table_sql_literal = release_table
    # 補間する値は_identifierを通した識別子だけに限定し、外部入力をSQL断片として扱わない
    query = (
        """
        CREATE OR REPLACE VIEW %s AS
        SELECT
            history.* EXCEPT (warehouse_run_id)
        FROM
            %s AS history
        INNER JOIN (
            SELECT
                warehouse_run_id
            FROM
                %s
            WHERE
                status = 'complete'
            ORDER BY
                published_at DESC
            LIMIT 1
        ) AS release
            ON history.warehouse_run_id = release.warehouse_run_id
        ;
        """  # nosec B608 # 検査済み識別子だけを補間 # noqa: UP031
        % (
            current_view_sql_literal,
            history_table_sql_literal,
            release_table_sql_literal,
        )
    )
    spark.sql(query)


def publish_staging_to_delta(
    spark: SparkSession,
    staging_dir: Path,
    catalog: str,
) -> StagingManifest:
    """全relationを検査して履歴表へ保存し、最後に公開版を切り替える"""
    from pyspark.sql.functions import col, lit  # type: ignore[import-not-found]

    _identifier(catalog)
    manifest = load_staging_manifest(staging_dir)
    release_table = _ensure_release_table(spark, catalog)
    predicate = f"warehouse_run_id = '{manifest.warehouse_run_id}'"
    for relation in manifest.relations:
        path = staging_dir / relation.relative_path
        frame = spark.read.parquet(str(path))
        if frame.count() != relation.row_count:
            raise ValueError(f"Spark row count mismatch: {relation.schema}.{relation.name}")
        history = (
            f"{_identifier(catalog)}.{_identifier(relation.schema)}."
            f"{_identifier(relation.name + '_history')}"
        )
        # run単位で置換し、失敗後の再実行でも同じ行を重複させない
        (
            frame.withColumn("warehouse_run_id", lit(manifest.warehouse_run_id))
            .write.format("delta")
            .mode("overwrite")
            .option("replaceWhere", predicate)
            .saveAsTable(history)
        )
        observed = (
            spark.table(history).where(col("warehouse_run_id") == manifest.warehouse_run_id).count()
        )
        if observed != relation.row_count:
            raise ValueError(f"Delta row count mismatch: {relation.schema}.{relation.name}")
        _create_current_view(spark, catalog, relation, release_table)

    release = [
        {
            "warehouse_run_id": manifest.warehouse_run_id,
            "warehouse_contract_version": manifest.warehouse_contract_version,
            "source_database_sha256": manifest.source_database_sha256,
            "source_database_fingerprint": manifest.source_database_fingerprint,
            "relation_count": len(manifest.relations),
            "total_rows": sum(relation.row_count for relation in manifest.relations),
            "published_at": datetime.now(UTC),
            "status": "complete",
        }
    ]
    # 完了台帳を最後に書くため、途中まで保存されたrunをcurrent viewが参照しない
    (
        spark.createDataFrame(release)
        .write.format("delta")
        .mode("overwrite")
        .option("replaceWhere", predicate)
        .saveAsTable(release_table.replace("`", ""))
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    """Databricks Python taskの引数を検査してDelta公開を実行する"""
    parser = argparse.ArgumentParser()
    parser.add_argument("--staging-dir", required=True, type=Path)
    parser.add_argument("--catalog", required=True)
    args = parser.parse_args(argv)
    from pyspark.sql import SparkSession

    spark = SparkSession.builder.getOrCreate()
    publish_staging_to_delta(spark, args.staging_dir, args.catalog)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
