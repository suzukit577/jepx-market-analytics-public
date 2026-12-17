"""9エリア比較の設定検証と実行コマンドを定義する"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.studies.config import (
    load_area_comparison_config,
    load_area_comparison_inputs,
)

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """全国比較の検証・実行コマンドをCLIへ登録する"""
    validate = commands.add_parser(
        "validate-area-comparison",
        help="9エリア比較の参照設定と対象範囲を検証する",
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate)

    run = commands.add_parser(
        "run-area-comparison",
        help="9エリアの分布、翌日予測、ローリングVaRを比較する",
    )
    run.add_argument("config", type=Path)
    run.set_defaults(handler=_run)


def _validate(args: argparse.Namespace) -> int:
    """参照設定を検査し、存在する環境ではDuckDBの版も照合する"""
    config = load_area_comparison_config(args.config)
    forecast, risk = load_area_comparison_inputs(config, verify_database=False)
    database_status = "not-present"
    if forecast.database.is_file():
        load_area_comparison_inputs(config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "設定を確認しました: analysis=%s, areas=%s, models=6, database=%s, risk=%s",
        config.analysis_id,
        len(config.areas),
        database_status,
        risk.analysis_id,
    )
    return 0


def _run(args: argparse.Namespace) -> int:
    """固定した公開市場データから9エリア比較成果物を生成する"""
    # 学習依存の読み込みを実行時まで遅らせ、設定検証を軽量に保つ
    from jepx_market_analytics.studies.pipeline import run_area_comparison

    run_area_comparison(args.config)
    return 0
