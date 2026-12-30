"""Build a GitHub catalog for the extended fundamentals DuckDB."""

from __future__ import annotations

from pathlib import Path

import duckdb

from jepx_market_analytics.core.artifacts import sha256_file
from jepx_market_analytics.core.database_fingerprint import database_content_fingerprint
from jepx_market_analytics.warehouse.catalog_contracts import RelationProfile, RelationSpec

RELATIONS = (
    RelationSpec("silver", "area_demand_hour", "table", "エリア・1時間", "OCCTO需要実績"),
    RelationSpec("silver", "unit_generation_interval", "table", "ユニット・30分", "OCCTO発電実績"),
    RelationSpec("silver", "weather_observation_hour", "table", "観測地点・1時間", "気象庁観測値"),
    RelationSpec("silver", "fuel_import_month", "table", "燃料・暦月", "全国輸入数量・金額・単価"),
    RelationSpec(
        "gold", "area_generation_mix_interval", "view", "エリア・30分", "燃種別の公開発電量"
    ),
    RelationSpec(
        "gold", "area_fundamentals_interval", "view", "エリア・30分", "価格・需要・気象・発電"
    ),
    RelationSpec("gold", "daily_area_fundamentals", "view", "エリア・受渡日", "市場要因の日次集計"),
    RelationSpec("gold", "monthly_fuel_market", "view", "暦月", "東京価格と全国燃料輸入単価"),
)


def _period_column(spec: RelationSpec) -> str:
    """Return period columns matching the relation's granularity."""
    if spec.name == "weather_observation_hour":
        return "observed_at"
    if spec.name in {"fuel_import_month", "monthly_fuel_market"}:
        return "month_start"
    if spec.name == "daily_area_fundamentals":
        return "delivery_date"
    return "delivery_start"


def load_fundamentals_profiles(database: Path) -> tuple[RelationProfile, ...]:
    """Read row counts, coverage and actual columns for extended relations in read-only mode."""
    profiles = []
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
    with duckdb.connect(str(database), read_only=True) as connection:
        for spec in RELATIONS:
            period_column_sql_literal = _period_column(spec)
            qualified_name_sql_literal = spec.qualified_name
            # Select identifiers only from fixed relation definitions in this module. Never
            # interpolate external input.
            query_profile = (
                "SELECT count(*), "  # nosec B608 # Use fixed relations only. # noqa: UP031
                "CAST(min(%s) AS VARCHAR), "
                "CAST(max(%s) AS VARCHAR) "
                "FROM %s;"
                % (
                    period_column_sql_literal,
                    period_column_sql_literal,
                    qualified_name_sql_literal,
                )
            )
            profile_row = connection.execute(query_profile).fetchone()
            # Fail on missing definitions to avoid generating a misleading empty catalog.
            if profile_row is None:
                raise ValueError(f"Failed to profile relation: {spec.qualified_name}")
            count, start, end = profile_row
            columns = tuple(
                (str(name), str(data_type))
                for name, data_type in connection.execute(
                    query_columns, (spec.schema, spec.name)
                ).fetchall()
            )
            profiles.append(RelationProfile(spec, int(count), str(start), str(end), columns))
    return tuple(profiles)


def render_fundamentals_catalog(database: Path, profiles: tuple[RelationProfile, ...]) -> str:
    """Report relation structure and coverage in Markdown without reproducing facility values."""
    lines = [
        "# 公開ファンダメンタルズ・データカタログ",
        "",
        "[English](fundamentals-data-catalog-v1.en.md) · [文書一覧](../ja/index.md)",
        "",
        "JEPX公開市場DBへ、OCCTO需要・ユニット別発電、気象庁観測、財務省貿易統計を追加したローカルDuckDBの構造を示す。DB本体とRaw明細はGit管理へ含めない。",
        "",
        f"- DuckDB SHA-256：`{sha256_file(database)}`",
        f"- DB論理フィンガープリント：`{database_content_fingerprint(database)}`",
        "- 出典：JEPX・OCCTOの公表データ、気象庁ホームページ（https://www.data.jma.go.jp/risk/obsdl/）の観測データ、「貿易統計」（財務省）を加工して作成。貿易統計の取得経路：政府統計の総合窓口(e-Stat)（https://www.e-stat.go.jp/）",
        "",
        "## Relation一覧",
        "",
        "| Relation | 種別 | 1行の粒度 | 行数 | 対象期間 | 用途 |",
        "| --- | --- | --- | ---: | --- | --- |",
    ]
    for profile in profiles:
        lines.append(
            f"| `{profile.spec.qualified_name}` | {profile.spec.kind} | "
            f"{profile.spec.grain} | {profile.row_count:,} | "
            f"{profile.period_start}〜{profile.period_end} | {profile.spec.purpose} |"
        )
    lines.extend(("", "## 列定義", ""))
    for profile in profiles:
        lines.extend(
            (
                f"### `{profile.spec.qualified_name}`",
                "",
                "| 列 | DuckDB型 |",
                "| --- | --- |",
                *(f"| `{name}` | `{kind}` |" for name, kind in profile.columns),
                "",
            )
        )
    lines.extend(
        (
            "## 読み方",
            "",
            "Silverは検査済みの公表値、Goldは複数分析で共有する結合・集計である。発電量の空欄は停止を意味する0と区別し、燃料輸入単価は全国CIF輸入額を数量で割った月次proxyである。層間処理は[メダリオンアーキテクチャ](../ja/design/medallion-architecture.md)を参照する。",
            "",
        )
    )
    return "\n".join(lines)


def build_fundamentals_catalog(database: Path, output: Path) -> Path:
    """Generate GitHub Markdown from the pinned extended DuckDB."""
    profiles = load_fundamentals_profiles(database)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_fundamentals_catalog(database, profiles), encoding="utf-8")
    return output
