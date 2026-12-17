"""市場リスク計測と時間順バックテストのコマンドを定義する"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from jepx_market_analytics.risk.backtest_config import (
    load_risk_backtest_config,
    load_risk_backtest_source,
)
from jepx_market_analytics.risk.backtest_pipeline import run_risk_backtest
from jepx_market_analytics.risk.config import load_risk_config, load_risk_source
from jepx_market_analytics.risk.path_config import load_path_risk_config
from jepx_market_analytics.risk.path_pipeline import run_path_risk
from jepx_market_analytics.risk.pipeline import run_risk_analysis

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """リスク計測とバックテストのサブコマンドを登録する"""
    validate = commands.add_parser(
        "validate-risk", help="リスク計測の設定と入力データの指定を検証する"
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate)

    run = commands.add_parser("run-risk", help="3方式でVaRとExpected Shortfallを計算する")
    run.add_argument("config", type=Path)
    run.set_defaults(handler=_run)

    validate_backtest = commands.add_parser(
        "validate-risk-backtest", help="時間順バックテストの設定を検証する"
    )
    validate_backtest.add_argument("config", type=Path)
    validate_backtest.set_defaults(handler=_validate_backtest)

    run_backtest = commands.add_parser(
        "run-risk-backtest", help="5方式のローリングVaRを時間順に検証する"
    )
    run_backtest.add_argument("config", type=Path)
    run_backtest.set_defaults(handler=_run_backtest)

    validate_path = commands.add_parser(
        "validate-path-risk", help="翌日価格曲線シナリオ比較の設定を検証する"
    )
    validate_path.add_argument("config", type=Path)
    validate_path.set_defaults(handler=_validate_path)

    run_path = commands.add_parser(
        "run-path-risk", help="5つの曲線生成方式で翌日累積コストのVaRとESを比較する"
    )
    run_path.add_argument("config", type=Path)
    run_path.set_defaults(handler=_run_path)


def _validate(args: argparse.Namespace) -> int:
    """元データを読まずに、入力の固定条件とリスク計算の設定を検証する"""
    config = load_risk_config(args.config)
    source = load_risk_source(config)
    logger.info(
        "設定を確認しました: analysis=%s, source=%s, exposure=%s, levels=%s",
        config.analysis_id,
        source.source_id,
        config.exposure.name,
        ",".join(str(level) for level in config.methods.confidence_levels),
    )
    return 0


def _run(args: argparse.Namespace) -> int:
    """固定した入力から3方式のリスク計測結果を生成する"""
    run_risk_analysis(args.config)
    return 0


def _validate_backtest(args: argparse.Namespace) -> int:
    """入力バイト列を読まずに、時間順評価の期間と入力版を検証する"""
    config = load_risk_backtest_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.market_state is not None and config.market_state.database.is_file():
        config = load_risk_backtest_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    source = load_risk_backtest_source(config)
    logger.info(
        "設定を確認しました: analysis=%s, source=%s, evaluation=%s/%s, window=%s days, database=%s",
        config.analysis_id,
        source.source_id,
        config.window.evaluation_start,
        config.window.evaluation_end,
        config.window.estimation_window_days,
        database_status,
    )
    return 0


def _run_backtest(args: argparse.Namespace) -> int:
    """固定した入力から5方式のローリングVaR検証結果を生成する"""
    run_risk_backtest(args.config)
    return 0


def _validate_path(args: argparse.Namespace) -> int:
    """設定を検査し、DuckDBが存在する環境では入力版まで照合する"""
    config = load_path_risk_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        # 公開GitにはDBを置かないため、ローカルに存在するときだけハッシュまで検証する
        config = load_path_risk_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "設定を確認しました: analysis=%s, processes=%s, simulations=%s, database=%s",
        config.analysis_id,
        ",".join(config.methods.processes),
        config.methods.simulations,
        database_status,
    )
    return 0


def _run_path(args: argparse.Namespace) -> int:
    """5つの曲線生成方式から翌日累積コストの裾リスクを生成する"""
    run_path_risk(args.config)
    return 0
