"""外部データの設定検証と取得コマンドを定義する"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.data.config import load_jepx_source_config
from jepx_market_analytics.data.fundamentals_acquisition import acquire_fundamentals
from jepx_market_analytics.data.fundamentals_config import load_fundamentals_config
from jepx_market_analytics.data.hjks import download_outage_snapshot
from jepx_market_analytics.data.interconnector_config import (
    load_interconnector_source_config,
)
from jepx_market_analytics.data.jepx import download_data
from jepx_market_analytics.data.jepx_sensitivity import download_price_sensitivity
from jepx_market_analytics.data.occto_download import download_interconnector_flow
from jepx_market_analytics.data.public_archive import acquire_public_archive
from jepx_market_analytics.data.public_archive_config import load_public_archive_config
from jepx_market_analytics.data.sensitivity_config import (
    load_price_sensitivity_source_config,
)

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """データ取得のサブコマンドと処理関数を登録する"""
    # 入力を固定する条件だけを先に確認できるよう、設定検証と実際の取得を別コマンドにする
    validate = commands.add_parser(
        "validate-jepx-source", help="JEPX入力ファイルの固定条件を検証する"
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate_jepx)

    download = commands.add_parser("download-jepx", help="未取得のJEPX年度CSVを取得する")
    download.add_argument("config", type=Path)
    download.set_defaults(handler=_download_jepx)

    sensitivity_validate = commands.add_parser(
        "validate-price-sensitivity-source",
        help="JEPX価格感応度の固定条件を検証する",
    )
    sensitivity_validate.add_argument("config", type=Path)
    sensitivity_validate.set_defaults(handler=_validate_price_sensitivity)

    sensitivity_download = commands.add_parser(
        "download-price-sensitivity",
        help="未取得のJEPX価格感応度年度CSVを取得する",
    )
    sensitivity_download.add_argument("config", type=Path)
    sensitivity_download.set_defaults(handler=_download_price_sensitivity)

    hjks = commands.add_parser("download-hjks", help="HJKSから現在の停止情報CSVを取得する")
    hjks.add_argument("output_dir", type=Path)
    hjks.set_defaults(handler=_download_hjks)

    interconnector_validate = commands.add_parser(
        "validate-interconnector-source", help="OCCTO連系線潮流の固定条件を検証する"
    )
    interconnector_validate.add_argument("config", type=Path)
    interconnector_validate.set_defaults(handler=_validate_interconnector)

    interconnector_download = commands.add_parser(
        "download-interconnector", help="未取得のOCCTO連系線潮流月次CSVを取得する"
    )
    interconnector_download.add_argument("config", type=Path)
    interconnector_download.set_defaults(handler=_download_interconnector)

    validate_fundamentals = commands.add_parser(
        "validate-fundamentals", help="公開ファンダメンタルズの取得・構築設定を検証する"
    )
    validate_fundamentals.add_argument("config", type=Path)
    validate_fundamentals.set_defaults(handler=_validate_fundamentals)

    acquire = commands.add_parser(
        "acquire-fundamentals", help="需要・発電・気象・燃料の公式Raw版を取得する"
    )
    acquire.add_argument("config", type=Path)
    acquire.set_defaults(handler=_acquire_fundamentals)

    validate_public_archive = commands.add_parser(
        "validate-public-archive",
        help="目的別公開データアーカイブの取得範囲と保存先を検証する",
    )
    validate_public_archive.add_argument("config", type=Path)
    validate_public_archive.set_defaults(handler=_validate_public_archive)

    public_archive = commands.add_parser(
        "acquire-public-archive",
        help="価格形成・翌日予測・市場リスク・先渡構造に必要な公式Raw版を取得する",
    )
    public_archive.add_argument("config", type=Path)
    public_archive.add_argument(
        "--group",
        choices=(
            "all",
            "jepx-annual",
            "jepx-daily",
            "occto",
            "jma-observation",
            "jma-forecast",
        ),
        default="all",
    )
    public_archive.set_defaults(handler=_acquire_public_archive)


def _validate_jepx(args: argparse.Namespace) -> int:
    """元データを読まず、固定したJEPX入力設定を検証する"""
    config = load_jepx_source_config(args.config)
    logger.info(
        "設定を確認しました: source=%s, fiscal_years=%s, source_end=%s",
        config.source_id,
        ",".join(str(year) for year in config.data.fiscal_years),
        config.data.source_end,
    )
    return 0


def _download_jepx(args: argparse.Namespace) -> int:
    """入力設定で指定したJEPXファイルのうち、未取得のものだけを取得する"""
    config = load_jepx_source_config(args.config)
    records = download_data(config.data)
    logger.info("入力ファイルを確認しました: source=%s, files=%d", config.source_id, len(records))
    return 0


def _validate_price_sensitivity(args: argparse.Namespace) -> int:
    """元データを読まず、価格感応度の固定条件を検証する"""
    config = load_price_sensitivity_source_config(args.config)
    logger.info(
        "設定を確認しました: source=%s, fiscal_years=%s, source_end=%s",
        config.source_id,
        ",".join(str(year) for year in config.data.fiscal_years),
        config.data.source_end,
    )
    return 0


def _download_price_sensitivity(args: argparse.Namespace) -> int:
    """入力設定に固定した価格感応度CSVを取得または再検査する"""
    config = load_price_sensitivity_source_config(args.config)
    records = download_price_sensitivity(config.data)
    logger.info("入力ファイルを確認しました: source=%s, files=%d", config.source_id, len(records))
    return 0


def _download_hjks(args: argparse.Namespace) -> int:
    """公開フォームから現在のHJKS停止情報を1つ取得する"""
    snapshot = download_outage_snapshot(args.output_dir)
    logger.info(
        "保存しました: file=%s, rows=%d, sha256=%s",
        snapshot.filename,
        len(snapshot.events),
        snapshot.sha256,
    )
    return 0


def _validate_interconnector(args: argparse.Namespace) -> int:
    """元データを読まず、月次連系線潮流の固定条件を検証する"""
    config = load_interconnector_source_config(args.config)
    logger.info(
        "設定を確認しました: source=%s, period=%s/%s, months=%d",
        config.source_id,
        config.data.start_date,
        config.data.end_date,
        len(config.data.expected_sha256),
    )
    return 0


def _download_interconnector(args: argparse.Namespace) -> int:
    """公式一括画面から未取得月を取得し、全月の入力版を再検査する"""
    config = load_interconnector_source_config(args.config)
    records = download_interconnector_flow(config.data)
    logger.info("入力ファイルを確認しました: source=%s, files=%d", config.source_id, len(records))
    return 0


def _validate_fundamentals(args: argparse.Namespace) -> int:
    """設定を検査し、基準DuckDBが存在する環境では入力版まで照合する"""
    config = load_fundamentals_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.base_database.is_file():
        # CIへ市場DBを複製せず、ローカル実行時だけ固定hashまで照合する
        config = load_fundamentals_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "設定を確認しました: analysis=%s, period=%s/%s, database=%s",
        config.analysis_id,
        config.window.delivery_start,
        config.window.delivery_end,
        database_status,
    )
    return 0


def _acquire_fundamentals(args: argparse.Namespace) -> int:
    """公式画面から4つのファンダメンタルズRaw版を取得する"""
    acquire_fundamentals(args.config)
    return 0


def _validate_public_archive(args: argparse.Namespace) -> int:
    """外部接続せず、全提供元の取得範囲と保存先を検証する"""
    config = load_public_archive_config(args.config)
    logger.info(
        "設定を確認しました: archive=%s, jepx-daily=%s/%s, occto=%s/%s, jma=%s/%s",
        config.archive_id,
        config.jepx.daily_start,
        config.jepx.daily_end,
        config.occto.start_date,
        config.occto.end_date,
        config.jma_observation.start_date,
        config.jma_observation.end_date,
    )
    return 0


def _acquire_public_archive(args: argparse.Namespace) -> int:
    """目的別に固定した全公開データ群を取得または再検査する"""
    config = load_public_archive_config(args.config)
    results = acquire_public_archive(config, args.group)
    logger.info(
        "公開データを確認しました: archive=%s, files=%s",
        config.archive_id,
        ",".join(f"{group}:{count}" for group, count in results.items()),
    )
    return 0
