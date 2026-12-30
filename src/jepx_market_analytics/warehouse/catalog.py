"""Convert public DuckDB schemas and counts to a GitHub-readable catalog."""

from __future__ import annotations

from pathlib import Path

import duckdb

from jepx_market_analytics.warehouse.catalog_contracts import RelationProfile, RelationSpec
from jepx_market_analytics.warehouse.market_catalog_relations import MARKET_RELATIONS
from jepx_market_analytics.warehouse.publisher import load_market_catalog


def _relation_counts(connection: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Count all public catalog relations with one static SQL statement."""
    query_counts = """
        SELECT
            (SELECT count(*) FROM bronze.source_snapshot) AS bronze_source_snapshot
            , (SELECT count(*) FROM silver.market_interval) AS silver_market_interval
            , (
                SELECT count(*)
                FROM silver.price_sensitivity_interval
            ) AS silver_price_sensitivity_interval
            , (
                SELECT count(*)
                FROM silver.interconnector_flow_interval
            ) AS silver_interconnector_flow_interval
            , (SELECT count(*) FROM gold.area_price) AS gold_area_price
            , (SELECT count(*) FROM gold.daily_market) AS gold_daily_market
            , (
                SELECT count(*)
                FROM gold.daily_price_sensitivity
            ) AS gold_daily_price_sensitivity
            , (SELECT count(*) FROM gold.price_sensitivity) AS gold_price_sensitivity
            , (
                SELECT count(*)
                FROM reference.interconnector_boundary
            ) AS reference_interconnector_boundary
            , (
                SELECT count(*)
                FROM reference.interconnector_boundary_area
            ) AS reference_interconnector_boundary_area
            , (
                SELECT count(*)
                FROM gold.interconnector_market_interval
            ) AS gold_interconnector_market_interval
            , (
                SELECT count(*)
                FROM reference.interconnector_market_parameter
            ) AS reference_interconnector_market_parameter
            , (
                SELECT count(*)
                FROM gold.interconnector_market_state
            ) AS gold_interconnector_market_state
        ;
    """
    row = connection.execute(query_counts).fetchone()
    if row is None:
        raise ValueError("Public warehouse returned no relation counts.")
    # Align SQL columns with MARKET_RELATIONS and reject mismatched counts.
    return {
        spec.qualified_name: int(value) for spec, value in zip(MARKET_RELATIONS, row, strict=True)
    }


def _warehouse_periods(
    connection: duckdb.DuckDBPyConnection,
) -> tuple[tuple[str, str], tuple[str, str]]:
    """Return separate periods for market and interconnector records."""
    query_periods = """
        SELECT
            (SELECT min(delivery_date) FROM silver.market_interval) AS market_start
            , (SELECT max(delivery_date) FROM silver.market_interval) AS market_end
            , (
                SELECT min(delivery_date)
                FROM silver.interconnector_flow_interval
            ) AS interconnector_start
            , (
                SELECT max(delivery_date)
                FROM silver.interconnector_flow_interval
            ) AS interconnector_end
        ;
    """
    row = connection.execute(query_periods).fetchone()
    if row is None or any(value is None for value in row):
        raise ValueError("Public warehouse returned an incomplete period.")
    return (str(row[0]), str(row[1])), (str(row[2]), str(row[3]))


def _period_for(
    spec: RelationSpec,
    market_period: tuple[str, str],
    interconnector_period: tuple[str, str],
) -> tuple[str, str] | None:
    """Select the period corresponding to the relation's input source."""
    # Reference data have no date range. Gold uses a separate period for interconnectors only.
    if spec.schema in {"silver", "gold"} and "interconnector" in spec.name:
        return interconnector_period
    if spec.name in {
        "market_interval",
        "price_sensitivity_interval",
        "area_price",
        "daily_market",
        "daily_price_sensitivity",
        "price_sensitivity",
    }:
        return market_period
    return None


def _columns(
    connection: duckdb.DuckDBPyConnection,
    schema: str,
    relation: str,
) -> tuple[tuple[str, str], ...]:
    """
    Read column order and DuckDB types directly from information_schema to match the implementation.
    """
    query_columns = """
        SELECT
            column_name
            , data_type
        FROM
            information_schema.columns
        WHERE
            table_schema = ?
            AND table_name = ?
        ORDER BY
            ordinal_position ASC
        ;
    """
    return tuple(
        (str(row[0]), str(row[1]))
        for row in connection.execute(query_columns, (schema, relation)).fetchall()
    )


def load_relation_profiles(database: Path) -> tuple[RelationProfile, ...]:
    """Retrieve only GitHub display metadata through a read-only connection."""
    # Use a read-only connection to protect the verified database during catalog generation.
    with duckdb.connect(str(database), read_only=True) as connection:
        counts = _relation_counts(connection)
        market_period, interconnector_period = _warehouse_periods(connection)
        profiles = []
        for spec in MARKET_RELATIONS:
            period = _period_for(spec, market_period, interconnector_period)
            profiles.append(
                RelationProfile(
                    spec=spec,
                    row_count=counts[spec.qualified_name],
                    period_start=period[0] if period else None,
                    period_end=period[1] if period else None,
                    columns=_columns(connection, spec.schema, spec.name),
                )
            )
    return tuple(profiles)


def render_data_catalog(
    run_id: str,
    database_sha256: str,
    database_fingerprint: str,
    warehouse_contract_version: int,
    profiles: tuple[RelationProfile, ...],
) -> str:
    """Document structure, granularity and coverage in Markdown without reproducing source data."""
    # Enable rebuild checks from structure, counts and periods without publishing raw data.
    lines = [
        "# 公開ウェアハウス・データカタログ",
        "",
        "[English](data-catalog-v1.en.md) · [文書一覧](../ja/index.md)",
        "",
        "このページは、JEPXとOCCTOの公開データからローカルに再構築するDuckDBの構造を示す。データベース本体と元データはGit管理に含めない。件数と期間は固定した構築版から生成している。",
        "",
        f"- 構築版：`{run_id}`",
        f"- DuckDB SHA-256：`{database_sha256}`",
        f"- DB論理フィンガープリント：`{database_fingerprint}`",
        f"- Warehouse contract version：`{warehouse_contract_version}`",
        (
            "- 出典：日本卸電力取引所（JEPX）および電力広域的運営推進機関"
            "（OCCTO）の公表データを加工して作成"
        ),
        "",
        "層間の変換、品質検査、公開手順は[メダリオンアーキテクチャ](../ja/design/medallion-architecture.md)で確認できる。",
        "",
        "## 全体構造",
        "",
        "```mermaid",
        "flowchart LR",
        "  B[Bronze: 入力版台帳] --> S[Silver: 検査済み明細]",
        "  R[Reference: 方向・対応・閾値] --> G[Gold: 分析用集計・結合]",
        "  S --> G",
        "  G --> A[EDA・予測・リスク分析]",
        "```",
        "",
        "## Relation一覧",
        "",
        "| Relation | 種別 | 1行の粒度 | 行数 | 対象期間 | 用途 |",
        "| --- | --- | --- | ---: | --- | --- |",
    ]
    for profile in profiles:
        period = (
            f"{profile.period_start}〜{profile.period_end}"
            if profile.period_start is not None
            else "—"
        )
        lines.append(
            f"| `{profile.spec.qualified_name}` | {profile.spec.kind} | "
            f"{profile.spec.grain} | {profile.row_count:,} | {period} | {profile.spec.purpose} |"
        )
    lines.extend(("", "## 列定義", ""))
    for profile in profiles:
        lines.extend(
            (
                f"### `{profile.spec.qualified_name}`",
                "",
                "| 列 | DuckDB型 |",
                "| --- | --- |",
            )
        )
        lines.extend(f"| `{name}` | `{data_type}` |" for name, data_type in profile.columns)
        lines.append("")
    lines.extend(
        (
            "## 参照方法",
            "",
            (
                "ローカルでは `make db-preview` で公式DuckDB UIを起動する。市場DBは"
                "読み取り専用で接続し、UIのノートブック情報はGit管理外の別DBへ保存する。"
                "代表的なSQLは[実行ガイド](../ja/guides/getting-started.md)に記載している。"
            ),
            "",
        )
    )
    return "\n".join(lines)


def build_data_catalog(warehouse_dir: Path, output: Path) -> Path:
    """Generate a traceable Markdown catalog from the verified working DuckDB."""
    catalog = load_market_catalog(warehouse_dir)
    profiles = load_relation_profiles(catalog.database)
    text = render_data_catalog(
        catalog.run_id,
        catalog.database_sha256,
        catalog.database_fingerprint,
        catalog.warehouse_contract_version,
        profiles,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    return output
