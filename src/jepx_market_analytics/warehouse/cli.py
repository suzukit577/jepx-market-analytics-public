"""市場DuckDBの構築、設定検証、状態確認コマンドを定義する"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.warehouse.catalog import build_data_catalog
from jepx_market_analytics.warehouse.config import (
    load_market_area_energy_source,
    load_market_interconnector_source,
    load_market_price_sensitivity_source,
    load_market_source,
    load_warehouse_config,
)
from jepx_market_analytics.warehouse.delta_export import export_delta_staging
from jepx_market_analytics.warehouse.fundamentals.catalog import build_fundamentals_catalog
from jepx_market_analytics.warehouse.fundamentals.pipeline import build_fundamentals_warehouse
from jepx_market_analytics.warehouse.pipeline import (
    build_market_warehouse,
    build_public_market_warehouse,
)
from jepx_market_analytics.warehouse.preview import start_market_preview
from jepx_market_analytics.warehouse.public_config import (
    load_public_sources,
    load_public_warehouse_config,
)
from jepx_market_analytics.warehouse.publisher import warehouse_dir_for
from jepx_market_analytics.warehouse.status import (
    format_market_warehouse_status,
    load_market_warehouse_status,
)

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """市場データベースのサブコマンドと処理関数を登録する"""
    validate = commands.add_parser("validate-market", help="全入力を含むDuckDB構築設定を検証する")
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate)

    run = commands.add_parser("run-market", help="全入力を集計してDuckDBを構築する")
    run.add_argument("config", type=Path)
    run.set_defaults(handler=_run)

    validate_public = commands.add_parser(
        "validate-public-market", help="JEPX・OCCTO公開入力だけの構築設定を検証する"
    )
    validate_public.add_argument("config", type=Path)
    validate_public.set_defaults(handler=_validate_public)

    run_public = commands.add_parser(
        "run-public-market", help="JEPX・OCCTO公開入力だけでDuckDBを構築する"
    )
    run_public.add_argument("config", type=Path)
    run_public.set_defaults(handler=_run_public)

    status = commands.add_parser("data-status", help="参照用DuckDBの整合性と件数を表示する")
    status.add_argument(
        "config",
        nargs="?",
        type=Path,
        default=Path("configs/warehouse.toml"),
        help="データと成果物の保存先を指定した市場分析設定",
    )
    status.set_defaults(handler=_status)

    catalog = commands.add_parser(
        "build-data-catalog",
        help="公開DuckDBの構造と件数をGitHub向けMarkdownへ書き出す",
    )
    catalog.add_argument(
        "warehouse_dir",
        nargs="?",
        type=Path,
        default=Path("data/public-warehouse"),
    )
    catalog.add_argument(
        "output",
        nargs="?",
        type=Path,
        default=Path("docs/results/data-catalog-v1.md"),
    )
    catalog.set_defaults(handler=_catalog)

    fundamentals_catalog = commands.add_parser(
        "build-fundamentals-data-catalog",
        help="ファンダメンタルズ拡張DuckDBの構造と件数をMarkdownへ書き出す",
    )
    fundamentals_catalog.add_argument(
        "database",
        nargs="?",
        type=Path,
        default=Path("data/fundamentals-warehouse/market.duckdb"),
    )
    fundamentals_catalog.add_argument(
        "output",
        nargs="?",
        type=Path,
        default=Path("docs/results/fundamentals-data-catalog-v1.md"),
    )
    fundamentals_catalog.set_defaults(handler=_fundamentals_catalog)

    preview = commands.add_parser(
        "preview-db",
        help="公開DuckDBを読み取り専用で接続して公式UIを開く",
    )
    preview.add_argument(
        "warehouse_dir",
        nargs="?",
        type=Path,
        default=Path("data/public-warehouse"),
    )
    preview.add_argument(
        "--ui-catalog",
        type=Path,
        default=Path("data/.preview/duckdb-ui.duckdb"),
    )
    preview.set_defaults(handler=_preview)

    run_fundamentals = commands.add_parser(
        "run-fundamentals", help="市場DBへ需要・発電・気象・燃料を加えたDuckDBを構築する"
    )
    run_fundamentals.add_argument("config", type=Path)
    run_fundamentals.set_defaults(handler=_run_fundamentals)

    delta_export = commands.add_parser(
        "export-delta-staging",
        help="検査済みDuckDBをDatabricks受け渡し用Parquetへ変換する",
    )
    delta_export.add_argument(
        "warehouse_dir",
        nargs="?",
        type=Path,
        default=Path("data/public-warehouse"),
    )
    delta_export.add_argument(
        "output_root",
        nargs="?",
        type=Path,
        default=Path("artifacts/databricks-staging"),
    )
    delta_export.set_defaults(handler=_export_delta_staging)


def _validate(args: argparse.Namespace) -> int:
    """ローカル限定データを含む全入力設定を検証する"""
    config = load_warehouse_config(args.config)
    source = load_market_source(config)
    sensitivity = load_market_price_sensitivity_source(config)
    interconnector = load_market_interconnector_source(config)
    source_ids = [source.source_id, sensitivity.source_id, interconnector.source_id]
    if config.area_energy_source_config is not None:
        source_ids.append(load_market_area_energy_source(config).source_id)
    logger.info(
        "設定を確認しました: build=%s, period=%s/%s, sources=%s",
        config.build_id,
        config.analysis.delivery_start,
        config.analysis.delivery_end,
        "/".join(source_ids),
    )
    return 0


def _run(args: argparse.Namespace) -> int:
    """固定した全入力から市場DuckDBと記述統計を構築する"""
    build_market_warehouse(args.config)
    return 0


def _validate_public(args: argparse.Namespace) -> int:
    """公開条件を確認済みの4つの入力設定と期間を検証する"""
    config = load_public_warehouse_config(args.config)
    market, sensitivity, interconnector, mapping = load_public_sources(config)
    logger.info(
        "設定を確認しました: build=%s, sources=%s/%s/%s, boundaries=%s",
        config.build_id,
        market.source_id,
        sensitivity.source_id,
        interconnector.source_id,
        len(mapping.boundaries),
    )
    return 0


def _run_public(args: argparse.Namespace) -> int:
    """JEPXとOCCTOだけから公開用市場DuckDBと記述統計を構築する"""
    build_public_market_warehouse(args.config)
    return 0


def _status(args: argparse.Namespace) -> int:
    """日常参照用DuckDBのハッシュと層ごとの件数を確認する"""
    config = load_warehouse_config(args.config)
    status = load_market_warehouse_status(warehouse_dir_for(config.output.run_dir))
    print(format_market_warehouse_status(status))
    return 0


def _catalog(args: argparse.Namespace) -> int:
    """検証済み公開DuckDBからGitHub向けのデータカタログを生成する"""
    output = build_data_catalog(args.warehouse_dir, args.output)
    logger.info("データカタログを保存しました: %s", output)
    return 0


def _fundamentals_catalog(args: argparse.Namespace) -> int:
    """拡張DuckDBからGitHub向けデータカタログを生成する"""
    output = build_fundamentals_catalog(args.database, args.output)
    logger.info("ファンダメンタルズ・データカタログを保存しました: %s", output)
    return 0


def _preview(args: argparse.Namespace) -> int:
    """書込み可能なUI用DBから公開DuckDBを読み取り専用で開く"""
    start_market_preview(args.warehouse_dir, args.ui_catalog)
    return 0


def _run_fundamentals(args: argparse.Namespace) -> int:
    """Raw版からファンダメンタルズ拡張warehouseを構築する"""
    build_fundamentals_warehouse(args.config)
    return 0


def _export_delta_staging(args: argparse.Namespace) -> int:
    """検査済み中核warehouseをクラウド公開用の不変な版へ変換する"""
    output = export_delta_staging(args.warehouse_dir, args.output_root)
    logger.info("Delta受け渡し版を保存しました: %s", output)
    return 0
