"""エリア比較と東京の予測・購入費評価のコマンドを定義する"""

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
    for action in ("backtest", "freeze", "record", "score", "daily"):
        parser = commands.add_parser(
            f"{action}-forecast-risk", help="東京の点予測と購入費を比較する"
        )
        parser.add_argument("config", type=Path)
        if action != "backtest":
            parser.add_argument("lock", type=Path)
        if action in {"record", "score", "daily"}:
            parser.add_argument("archive", type=Path)
            if action == "record":
                parser.add_argument(
                    "--csv", type=Path, help="当日までの2026年度CSV。省略時は公式から取得"
                )
            elif action == "score":
                parser.add_argument("csv", type=Path, help="2026年度の確定CSV")
        parser.set_defaults(handler=_forecast_risk, action=action)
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


def _forecast_risk(args: argparse.Namespace) -> int:
    """過去の再分析と前向き評価を別々の入口で実行する"""
    from jepx_market_analytics.studies.forecast_risk_run import (
        backtest,
        freeze,
        record,
        scheduled_run,
        score_forward,
    )

    if args.action == "backtest":
        logger.info("再分析の保存先 %s", backtest(args.config).name)
    elif args.action == "freeze":
        freeze(args.config, args.lock)
    elif args.action == "daily":
        logger.info("%s", scheduled_run(args.config, args.lock, args.archive))
    elif args.action == "record":
        logger.info(
            "予測を保存した受渡日 %s", record(args.config, args.lock, args.archive, args.csv)
        )
    else:
        logger.info(
            "前向き評価の保存先 %s",
            score_forward(args.config, args.lock, args.archive, args.csv).name,
        )
    return 0
