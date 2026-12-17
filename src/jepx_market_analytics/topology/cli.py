"""TDA分析の設定検証と成果物生成コマンドをCLIへ登録する"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.topology.config import load_topology_config
from jepx_market_analytics.topology.pipeline import run_topology_analysis

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """TDA設定の検証と4用途の分析実行コマンドを登録する"""
    validate = commands.add_parser(
        "validate-topology",
        help="日次曲線、予測特徴、レジーム、市場構造のTDA設定を検証する",
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate)

    run = commands.add_parser(
        "run-topology",
        help="公開DuckDBから4用途のTDA成果物を生成する",
    )
    run.add_argument("config", type=Path)
    run.set_defaults(handler=_run)


def _validate(args: argparse.Namespace) -> int:
    """設定を検査し、DuckDBが存在する環境では入力版まで照合する"""
    config = load_topology_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        # CIにはDBを置かないため、ローカルに存在するときだけハッシュまで検証する
        config = load_topology_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "設定を確認しました: analysis=%s, period=%s/%s, area=%s, database=%s",
        config.analysis_id,
        config.window.delivery_start,
        config.window.delivery_end,
        config.window.target_area,
        database_status,
    )
    return 0


def _run(args: argparse.Namespace) -> int:
    """固定した公開DuckDBからTDA成果物を生成する"""
    run_topology_analysis(args.config)
    return 0
