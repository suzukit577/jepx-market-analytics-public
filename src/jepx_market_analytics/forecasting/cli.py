"""翌日価格予測の設定検証と比較実行をCLIへ登録する"""

from __future__ import annotations

import argparse
import logging
from datetime import date
from pathlib import Path

from jepx_market_analytics.forecasting.config import load_forecast_config
from jepx_market_analytics.forecasting.fundamental_study_config import (
    load_fundamental_study_config,
)
from jepx_market_analytics.forecasting.rolling_config import load_rolling_forecast_config

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """予測設定の検証と実行コマンドを登録する"""
    validate = commands.add_parser(
        "validate-forecast",
        help="翌日価格予測の入力版、期間、モデル条件を検証する",
    )
    validate.add_argument("config", type=Path)
    validate.set_defaults(handler=_validate)

    run = commands.add_parser(
        "run-forecast",
        help="翌日価格を同じ時間順条件で予測しモデルを比較する",
    )
    run.add_argument("config", type=Path)
    run.set_defaults(handler=_run)

    validate_rolling = commands.add_parser(
        "validate-rolling-forecast",
        help="複数起点の予測分割、モデル範囲、推論条件を検証する",
    )
    validate_rolling.add_argument("config", type=Path)
    validate_rolling.set_defaults(handler=_validate_rolling)

    run_rolling = commands.add_parser(
        "run-rolling-forecast",
        help="主要予測モデルを複数の時間順起点で比較する",
    )
    run_rolling.add_argument("config", type=Path)
    run_rolling.set_defaults(handler=_run_rolling)

    validate_fundamental_study = commands.add_parser(
        "validate-fundamental-study",
        help="外生特徴の複数起点、モデル選択、推論条件を検証する",
    )
    validate_fundamental_study.add_argument("config", type=Path)
    validate_fundamental_study.set_defaults(handler=_validate_fundamental_study)

    run_fundamental_study = commands.add_parser(
        "run-fundamental-study",
        help="外生特徴の情報価値を特徴群、モデル条件、局面別に分析する",
    )
    run_fundamental_study.add_argument("config", type=Path)
    run_fundamental_study.set_defaults(handler=_run_fundamental_study)

    freeze = commands.add_parser(
        "freeze-forecast-spec",
        help="前向き評価の設定、入力履歴、code、seed集合をlockへ固定する",
    )
    freeze.add_argument("config", type=Path)
    freeze.add_argument("lock", type=Path)
    freeze.add_argument("--evaluation-start", required=True, type=date.fromisoformat)
    freeze.set_defaults(handler=_freeze_forward)

    score = commands.add_parser(
        "score-forward-forecast",
        help="凍結済みの未観測90日以上を1回だけ採点する",
    )
    score.add_argument("config", type=Path)
    score.add_argument("lock", type=Path)
    score.set_defaults(handler=_score_forward)


def _validate(args: argparse.Namespace) -> int:
    """予測設定を検証し、DuckDBが存在する環境では入力版も照合する"""
    config = load_forecast_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        # CIにはGit管理外のDuckDBを置かないため、存在する環境だけ入力版まで照合する
        config = load_forecast_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "設定を確認しました: analysis=%s, period=%s/%s, area=%s, database=%s",
        config.analysis_id,
        config.window.delivery_start,
        config.window.evaluation_end,
        config.features.target_area,
        database_status,
    )
    return 0


def _run(args: argparse.Namespace) -> int:
    """固定した公開DuckDBから全予測モデルの比較成果物を生成する"""
    # 重いML依存は学習時だけ読み込み、データ取得や設定検証を巻き添えにしない
    from jepx_market_analytics.forecasting.pipeline import run_forecast_comparison

    run_forecast_comparison(args.config)
    return 0


def _validate_rolling(args: argparse.Namespace) -> int:
    """複数起点の設定を検査し、存在するDuckDBは入力版まで照合する"""
    config = load_rolling_forecast_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        config = load_rolling_forecast_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "設定を確認しました: analysis=%s, origins=%s, window=%s, database=%s",
        config.analysis_id,
        config.window.origin_count,
        config.window.training_window,
        database_status,
    )
    return 0


def _run_rolling(args: argparse.Namespace) -> int:
    """固定した公開DuckDBから複数起点の予測比較成果物を生成する"""
    from jepx_market_analytics.forecasting.rolling_pipeline import (
        run_rolling_forecast_comparison,
    )

    run_rolling_forecast_comparison(args.config)
    return 0


def _validate_fundamental_study(args: argparse.Namespace) -> int:
    """増分価値分析の設定と、存在するDuckDBの入力版を検査する"""
    config = load_fundamental_study_config(args.config, verify_database=False)
    database_status = "not-present"
    if config.database.is_file():
        config = load_fundamental_study_config(args.config, verify_database=True)
        database_status = "content-fingerprint-verified"
    logger.info(
        "設定を確認しました: analysis=%s, origins=%s, recipes=%s, database=%s",
        config.analysis_id,
        config.window.origin_count,
        len(config.study.recipes),
        database_status,
    )
    return 0


def _run_fundamental_study(args: argparse.Namespace) -> int:
    """拡張DuckDBから外生特徴の増分価値分析を生成する"""
    from jepx_market_analytics.forecasting.fundamental_study_pipeline import (
        run_fundamental_predictive_value_study,
    )

    run_fundamental_predictive_value_study(args.config)
    return 0


def _freeze_forward(args: argparse.Namespace) -> int:
    """前向き評価仕様をcleanなGit commitへ固定する"""
    from jepx_market_analytics.forecasting.forward import freeze_forecast_spec

    lock = freeze_forecast_spec(args.config, args.lock, args.evaluation_start)
    logger.info(
        "前向き評価仕様を固定しました: commit=%s, evaluation_start=%s",
        lock.git_commit,
        lock.evaluation_start,
    )
    return 0


def _score_forward(args: argparse.Namespace) -> int:
    """凍結仕様との一致を検査して前向き評価を1回だけ実行する"""
    from jepx_market_analytics.forecasting.forward import score_forward_forecast

    score_forward_forecast(args.config, args.lock)
    return 0
