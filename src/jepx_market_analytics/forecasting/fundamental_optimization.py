"""Optunaを内側時系列評価だけへ閉じ込めてモデル条件を探索する"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

import numpy as np
import optuna
from optuna.trial import Trial

from jepx_market_analytics.forecasting.fundamental_study_config import (
    FundamentalStudySelection,
    LightgbmCandidate,
    MlpCandidate,
    StudyModelName,
)

type CandidateEvaluator = Callable[[object], tuple[float, ...]]


@dataclass(frozen=True)
class CandidateScore:
    """1候補の設定、実体、内側起点別MAEを保持する"""

    name: str
    parameters: dict[str, object]
    candidate: object
    fold_scores: tuple[float, ...]


def _lightgbm_candidate(
    trial: Trial,
    selection: FundamentalStudySelection,
) -> LightgbmCandidate:
    """事前固定した探索空間からLightGBM候補を1つ生成する"""
    if selection.optuna is None:
        raise ValueError("Optuna settings are required for LightGBM optimization.")
    space = selection.optuna.lightgbm
    return LightgbmCandidate(
        name=f"optuna_trial_{trial.number:03d}",
        n_estimators=trial.suggest_int(
            "n_estimators",
            space.n_estimators_min,
            space.n_estimators_max,
            step=space.n_estimators_step,
        ),
        learning_rate=trial.suggest_float(
            "learning_rate",
            space.learning_rate_min,
            space.learning_rate_max,
            log=True,
        ),
        num_leaves=trial.suggest_int(
            "num_leaves",
            space.num_leaves_min,
            space.num_leaves_max,
        ),
        min_child_samples=trial.suggest_int(
            "min_child_samples",
            space.min_child_samples_min,
            space.min_child_samples_max,
            step=space.min_child_samples_step,
        ),
        feature_fraction=trial.suggest_float(
            "feature_fraction",
            space.feature_fraction_min,
            space.feature_fraction_max,
        ),
        reg_lambda=trial.suggest_float(
            "reg_lambda",
            space.reg_lambda_min,
            space.reg_lambda_max,
            log=True,
        ),
    )


def _mlp_candidate(trial: Trial, selection: FundamentalStudySelection) -> MlpCandidate:
    """固定した2層構造の幅、学習率、weight decayだけを探索する"""
    if selection.optuna is None:
        raise ValueError("Optuna settings are required for MLP optimization.")
    space = selection.optuna.mlp
    return MlpCandidate(
        name=f"optuna_trial_{trial.number:03d}",
        hidden_size=trial.suggest_categorical("hidden_size", space.hidden_sizes),
        learning_rate=trial.suggest_float(
            "learning_rate",
            space.learning_rate_min,
            space.learning_rate_max,
            log=True,
        ),
        weight_decay=trial.suggest_float(
            "weight_decay",
            space.weight_decay_min,
            space.weight_decay_max,
            log=True,
        ),
    )


def _parameters(candidate: LightgbmCandidate | MlpCandidate) -> dict[str, object]:
    """候補名を除き、Optunaが扱う探索変数だけを返す"""
    return cast(dict[str, object], candidate.model_dump(exclude={"name"}))


def _enqueue_manual_candidates(
    study: optuna.Study,
    model_name: StudyModelName,
    selection: FundamentalStudySelection,
) -> None:
    """手動基準を先頭試行へ含め、探索結果を既存比較より悪くしない"""
    candidates: list[LightgbmCandidate | MlpCandidate]
    if model_name == "lightgbm":
        candidates = list(selection.lightgbm_candidates)
    else:
        candidates = list(selection.mlp_candidates)
    for candidate in candidates:
        study.enqueue_trial(
            _parameters(candidate),
            user_attrs={"candidate_name": candidate.name},
            skip_if_exists=True,
        )


def optimize_candidates(
    model_name: StudyModelName,
    selection: FundamentalStudySelection,
    evaluate: CandidateEvaluator,
) -> tuple[CandidateScore, ...]:
    """TPEを直列実行し、全試行と各時系列起点の損失を返す"""
    if model_name == "ridge":
        raise ValueError("Ridge uses an explicit logarithmic grid instead of Optuna.")
    if selection.optuna is None:
        raise ValueError("Optuna settings are required when method=optuna.")
    settings = selection.optuna
    sampler = optuna.samplers.TPESampler(
        seed=settings.sampler_seed,
        n_startup_trials=settings.startup_trials,
    )
    # 時系列foldは同じ学習量の反復ではないため、fold途中の枝刈りは比較を歪める
    study = optuna.create_study(
        direction="minimize",
        sampler=sampler,
        pruner=optuna.pruners.NopPruner(),
    )
    _enqueue_manual_candidates(study, model_name, selection)
    evaluated: dict[int, tuple[object, tuple[float, ...]]] = {}

    def objective(trial: Trial) -> float:
        """外側評価を参照せず、内側複数起点の平均MAEを最小化する"""
        candidate: object
        if model_name == "lightgbm":
            candidate = _lightgbm_candidate(trial, selection)
        else:
            candidate = _mlp_candidate(trial, selection)
        fold_scores = evaluate(candidate)
        if not fold_scores or not np.all(np.isfinite(fold_scores)):
            raise ValueError("Optuna objective produced no finite inner-fold scores.")
        evaluated[trial.number] = (candidate, fold_scores)
        trial.set_user_attr("fold_mae_yen_per_kwh", list(fold_scores))
        return float(np.mean(fold_scores))

    trial_budget = settings.lightgbm_trials if model_name == "lightgbm" else settings.mlp_trials
    # 並列TPEは試行順と提案値を変えるため、再現性を優先して直列に固定する
    study.optimize(objective, n_trials=trial_budget, n_jobs=1, gc_after_trial=True)
    scores: list[CandidateScore] = []
    for trial in study.trials:
        candidate, fold_scores = evaluated[trial.number]
        name = str(trial.user_attrs.get("candidate_name", f"optuna_trial_{trial.number:03d}"))
        scores.append(
            CandidateScore(
                name=name,
                parameters=dict(trial.params),
                candidate=candidate,
                fold_scores=fold_scores,
            )
        )
    return tuple(scores)
