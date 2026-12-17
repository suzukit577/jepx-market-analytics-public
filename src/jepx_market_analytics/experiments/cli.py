"""実験台帳の索引作成、検索、run間比較をCLIへ登録する"""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict
from pathlib import Path

from jepx_market_analytics.experiments.contracts import RunStatus
from jepx_market_analytics.experiments.pruning import apply_prune_plan, plan_prune_runs
from jepx_market_analytics.experiments.registry import (
    compare_registered_runs,
    index_artifact_runs,
    list_registered_runs,
)

logger = logging.getLogger(__name__)
type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]


def register_commands(commands: Subparsers) -> None:
    """実験台帳の再構築、検索、比較と成果物整理を登録する"""
    index = commands.add_parser(
        "index-experiments",
        help="成果物runを検査し検索用DuckDBを再構築する",
    )
    index.add_argument("artifact_root", type=Path)
    index.add_argument("database", type=Path)
    index.set_defaults(handler=_index)

    listing = commands.add_parser(
        "list-experiments",
        help="実験台帳のrunを状態または種別で絞り込む",
    )
    listing.add_argument("database", type=Path)
    listing.add_argument("--status", choices=tuple(status.value for status in RunStatus))
    listing.add_argument("--run-type")
    listing.set_defaults(handler=_list)

    compare = commands.add_parser(
        "compare-experiments",
        help="2つのrunで定義が一致する指標だけを比較する",
    )
    compare.add_argument("database", type=Path)
    compare.add_argument("left_run_id")
    compare.add_argument("right_run_id")
    compare.set_defaults(handler=_compare)

    prune = commands.add_parser(
        "prune-runs",
        help="公開文書が参照せず各分析の最新でもない完了runを列挙する",
    )
    prune.add_argument("artifact_root", type=Path, nargs="?", default=Path("artifacts"))
    prune.add_argument("--document-root", type=Path, default=Path("."))
    prune.add_argument(
        "--apply",
        action="store_true",
        help="dry-run表示した候補を実際に削除する",
    )
    prune.set_defaults(handler=_prune)


def _print_json(value: object) -> None:
    """日付と列挙型を文字列化し、端末とパイプで再利用できるJSONを出力する"""
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str, allow_nan=False))


def _index(args: argparse.Namespace) -> int:
    """全runをhash検証し、台帳を1トランザクションで置換する"""
    summary = index_artifact_runs(args.artifact_root, args.database)
    _print_json(asdict(summary))
    logger.info("実験台帳を更新しました: runs=%s, metrics=%s", summary.runs, summary.metrics)
    return 0


def _list(args: argparse.Namespace) -> int:
    """検索条件に合うrunを完了時刻の新しい順で出力する"""
    status = RunStatus(args.status) if args.status is not None else None
    runs = list_registered_runs(args.database, status=status, run_type=args.run_type)
    _print_json([asdict(run) for run in runs])
    return 0


def _compare(args: argparse.Namespace) -> int:
    """共通の出所、指標名、次元を持つ指標差を出力する"""
    comparisons = compare_registered_runs(
        args.database,
        args.left_run_id,
        args.right_run_id,
    )
    _print_json([asdict(comparison) for comparison in comparisons])
    return 0


def _prune(args: argparse.Namespace) -> int:
    """既定では削除候補だけを表示し、明示指定時だけ同じ計画を適用する"""
    plan = plan_prune_runs(args.artifact_root, args.document_root)
    _print_json(
        {
            "mode": "apply" if args.apply else "dry-run",
            "referenced": plan.referenced,
            "latest": plan.latest,
            "candidates": [asdict(candidate) for candidate in plan.candidates],
            "reclaimable_bytes": plan.reclaimable_bytes,
        }
    )
    if args.apply:
        apply_prune_plan(args.artifact_root, plan)
        logger.info("古い完了runを削除しました: runs=%s", len(plan.candidates))
    return 0
