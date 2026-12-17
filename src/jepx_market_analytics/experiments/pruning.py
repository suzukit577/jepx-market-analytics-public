"""公開文書から参照されない古い完了runの削除計画を安全に作る"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PruneCandidate:
    """削除候補のrun IDとディスク使用量を表す"""

    run_id: str
    bytes: int


@dataclass(frozen=True)
class PrunePlan:
    """参照済み・各種別の最新・削除候補へ分類した結果を表す"""

    referenced: tuple[str, ...]
    latest: tuple[str, ...]
    candidates: tuple[PruneCandidate, ...]

    @property
    def reclaimable_bytes(self) -> int:
        """候補を全て削除した場合に解放できるバイト数を返す"""
        return sum(candidate.bytes for candidate in self.candidates)


def _directory_bytes(path: Path) -> int:
    """symlinkをたどらずrunディレクトリ内の通常ファイル容量を合計する"""
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def _analysis_id(run_id: str) -> str:
    """末尾のUTC時刻と8桁IDを外してrun種別を返す"""
    parts = run_id.rsplit("-", maxsplit=2)
    if len(parts) != 3 or not parts[1].endswith("Z") or len(parts[2]) != 8:
        raise ValueError(f"Artifact directory does not follow the run ID contract: {run_id}.")
    return parts[0]


def referenced_run_ids(document_root: Path, run_ids: set[str]) -> set[str]:
    """READMEとMarkdown・JSON・CSVの固定結果に現れるrun IDだけを抽出する"""
    roots = [document_root / "README.md", document_root / "docs"]
    referenced: set[str] = set()
    for root in roots:
        paths = [root] if root.is_file() else sorted(root.rglob("*"))
        for path in paths:
            if not path.is_file() or path.suffix not in {".md", ".json", ".csv"}:
                continue
            text = path.read_text(encoding="utf-8")
            referenced.update(run_id for run_id in run_ids if run_id in text)
    return referenced


def plan_prune_runs(artifact_root: Path, document_root: Path) -> PrunePlan:
    """参照runと各分析の最新runを保持する保守的な削除計画を返す"""
    root = artifact_root.resolve()
    if not root.is_dir():
        raise ValueError("Artifact root must be an existing directory.")
    runs = tuple(
        path
        for path in sorted(root.iterdir())
        if path.is_dir() and not path.is_symlink() and (path / "run.json").is_file()
    )
    by_analysis: dict[str, list[Path]] = {}
    for run in runs:
        by_analysis.setdefault(_analysis_id(run.name), []).append(run)
    latest = {max(paths, key=lambda path: path.name).name for paths in by_analysis.values()}
    referenced = referenced_run_ids(document_root.resolve(), {run.name for run in runs})
    candidates = tuple(
        PruneCandidate(run.name, _directory_bytes(run))
        for run in runs
        if run.name not in referenced and run.name not in latest
    )
    return PrunePlan(tuple(sorted(referenced)), tuple(sorted(latest)), candidates)


def apply_prune_plan(artifact_root: Path, plan: PrunePlan) -> None:
    """再検査した直下の完了runだけを削除し、想定外のpathを拒否する"""
    root = artifact_root.resolve()
    for candidate in plan.candidates:
        target = root / candidate.run_id
        if (
            target.parent != root
            or target.is_symlink()
            or not target.is_dir()
            or not (target / "run.json").is_file()
        ):
            raise ValueError(
                f"Prune target is not a direct completed artifact run: {candidate.run_id}."
            )
        shutil.rmtree(target)
