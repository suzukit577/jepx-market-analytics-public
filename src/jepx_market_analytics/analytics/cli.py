"""市場EDAの設定検証と実行コマンドをCLIへ登録する"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.analytics.eda import run_market_eda
from jepx_market_analytics.analytics.eda_config import load_market_eda_config
from jepx_market_analytics.analytics.fundamentals_eda import run_fundamentals_eda
from jepx_market_analytics.analytics.fundamentals_eda_config import (
    load_fundamentals_eda_config,
)

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """市場EDAの検証と成果物生成コマンドを登録する"""
    validate = commands.add_parser(
        "validate-eda",
        help="市場EDAの入力版、期間、対象エリアを検証する",
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate)

    run = commands.add_parser(
        "run-eda",
        help="公開DuckDBから市場価格の分布・季節性・依存を集計する",
    )
    run.add_argument("config", type=Path)
    run.set_defaults(handler=_run)

    validate_fundamentals = commands.add_parser(
        "validate-fundamentals-eda",
        help="ファンダメンタルズEDAの入力版と対象期間を検証する",
    )
    validate_fundamentals.add_argument("config", type=Path)
    validate_fundamentals.set_defaults(handler=_validate_fundamentals)

    run_fundamentals = commands.add_parser(
        "run-fundamentals-eda",
        help="需要・気象・発電・燃料と価格の記述的な関係を集計する",
    )
    run_fundamentals.add_argument("config", type=Path)
    run_fundamentals.set_defaults(handler=_run_fundamentals)


def _validate(args: argparse.Namespace) -> int:
    """EDA設定を検証し、DuckDBが存在する環境では入力版も照合する"""
    config = load_market_eda_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        # CIにはGit管理外のDuckDBを置かないため、存在する環境だけ入力版まで照合する
        config = load_market_eda_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "設定を確認しました: analysis=%s, period=%s/%s, area=%s, database=%s",
        config.analysis_id,
        config.delivery_start,
        config.delivery_end,
        config.target_area,
        database_status,
    )
    return 0


def _run(args: argparse.Namespace) -> int:
    """固定した公開DuckDBから市場EDA成果物を生成する"""
    run_market_eda(args.config)
    return 0


def _validate_fundamentals(args: argparse.Namespace) -> int:
    """ファンダメンタルズEDA設定と、存在する環境ではDuckDB版を検証する"""
    config = load_fundamentals_eda_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        config = load_fundamentals_eda_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "設定を確認しました: analysis=%s, period=%s/%s, database=%s",
        config.analysis_id,
        config.delivery_start,
        config.delivery_end,
        database_status,
    )
    return 0


def _run_fundamentals(args: argparse.Namespace) -> int:
    """固定した拡張DuckDBからファンダメンタルズEDAを生成する"""
    run_fundamentals_eda(args.config)
    return 0
