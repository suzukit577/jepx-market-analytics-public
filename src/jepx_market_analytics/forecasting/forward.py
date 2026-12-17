"""前向き予測評価の仕様を凍結し、未観測期間を1回だけ採点する"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Literal, Self
from zoneinfo import ZoneInfo

import numpy as np
from pydantic import Field, model_validator

from jepx_market_analytics.analytics.market_frame import DailyMarketData, load_daily_market_data
from jepx_market_analytics.core.artifacts import code_reference, sha256_file, write_json
from jepx_market_analytics.core.calendar import (
    HOLIDAY_SNAPSHOT_SHA256,
    JEPX_CALENDAR_SNAPSHOT_SHA256,
    MARKET_CALENDAR_VERSION,
)
from jepx_market_analytics.core.config import (
    ConfigError,
    ConfigSection,
    IsoDate,
    IsoDatetime,
    PositiveInt,
    Sha256,
)
from jepx_market_analytics.core.database_fingerprint import database_content_fingerprint
from jepx_market_analytics.forecasting.config import ForecastConfig, load_forecast_config
from jepx_market_analytics.forecasting.features import build_forecast_dataset
from jepx_market_analytics.forecasting.splits import selected_dates, split_forecast_dataset


class ForwardForecastLock(ConfigSection):
    """結果を見る前に固定する設定、入力履歴、コード、seed集合を表す"""

    schema_version: Literal[3]
    analysis_id: Literal["price-forecast-forward-v1"]
    config_sha256: Sha256
    training_database_fingerprint: Sha256
    training_data_sha256: Sha256
    git_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    git_dirty: Literal[False]
    random_seeds: list[PositiveInt] = Field(min_length=3)
    market_calendar_version: str = Field(min_length=1)
    holiday_snapshot_sha256: Sha256
    jepx_calendar_snapshot_sha256: Sha256
    evaluation_start: IsoDate
    minimum_evaluation_days: Literal[90]
    frozen_at: IsoDatetime

    @model_validator(mode="after")
    def validate_freeze(self) -> Self:
        """seedの一意性と、初日の入札締切より前に仕様を固定したことを検査する"""
        if self.random_seeds != sorted(set(self.random_seeds)):
            raise ValueError("Forward forecast seeds must be unique and sorted.")
        if self.frozen_at.utcoffset() is None:
            raise ValueError("Forward forecast freeze time must include a UTC offset.")
        # JEPX取引規程第16条の通常締切を使い、臨時延長でも評価期限は動かさない
        bid_deadline = datetime.combine(
            self.evaluation_start - timedelta(days=1), time(10), ZoneInfo("Asia/Tokyo")
        )
        if self.frozen_at >= bid_deadline:
            raise ValueError(
                f"Freeze the forecast before the first bid deadline ({bid_deadline.isoformat()})."
            )
        return self


def _market_digest(market: DailyMarketData) -> str:
    """凍結時までの日付と市場入力を決定的なSHA-256へ要約する"""
    digest = hashlib.sha256()
    for delivery_date in market.dates:
        digest.update(delivery_date.isoformat().encode("ascii"))
        digest.update(b"\0")
    for values in (market.target_price, market.system_price, market.matched_mwh):
        normalized = np.asarray(values, dtype=">f8", order="C")
        digest.update(normalized.tobytes(order="C"))
        digest.update(b"\0")
    return digest.hexdigest()


def _training_market(config: ForecastConfig) -> DailyMarketData:
    """前向き評価開始前までの再学習可能な市場履歴だけを読む"""
    return load_daily_market_data(
        config.database,
        config.features.target_area,
        config.window.delivery_start,
        config.window.validation_end,
    )


def _load_lock(path: Path) -> ForwardForecastLock:
    """凍結JSONを厳密に読み、破損や未知fieldを拒否する"""
    try:
        value: object = json.loads(path.read_text(encoding="utf-8"))
        return ForwardForecastLock.model_validate(value)
    except (OSError, ValueError) as exc:
        raise ConfigError(f"Cannot read forward forecast lock {path.name}: {exc}") from exc


def _require_clean_reference(expected_commit: str | None = None) -> str:
    """Git管理下のcleanなcommitだけを確認評価のコード参照として許可する"""
    reference = code_reference()
    commit = reference["git_commit"]
    if not isinstance(commit, str) or reference["git_dirty"] is not False:
        raise ConfigError("Forward forecast freeze and scoring require a clean Git worktree.")
    if expected_commit is not None and commit != expected_commit:
        raise ConfigError("Current Git commit does not match the frozen forecast specification.")
    return commit


def freeze_forecast_spec(
    config_path: Path,
    lock_path: Path,
    evaluation_start: date,
    *,
    frozen_at: datetime | None = None,
) -> ForwardForecastLock:
    """cleanなコード、設定、学習入力、seed集合を新規lockへ変更不能な前提として保存する"""
    if lock_path.exists():
        raise ConfigError(f"Forward forecast lock already exists: {lock_path.name}.")
    commit = _require_clean_reference()
    config = load_forecast_config(config_path)
    if config.analysis_id != "price-forecast-forward-v1":
        raise ConfigError("Forward freeze requires the price-forecast-forward-v1 configuration.")
    expected_start = config.window.validation_end + timedelta(days=1)
    if evaluation_start != expected_start:
        raise ConfigError("Forward evaluation must start on the day after validation_end.")
    if config.window.evaluation_end - evaluation_start < timedelta(days=89):
        raise ConfigError("Forward evaluation configuration must reserve at least 90 days.")
    lock = ForwardForecastLock(
        schema_version=3,
        analysis_id=config.analysis_id,
        config_sha256=sha256_file(config_path.resolve()),
        training_database_fingerprint=config.database_fingerprint,
        training_data_sha256=_market_digest(_training_market(config)),
        git_commit=commit,
        git_dirty=False,
        random_seeds=config.models.random_seeds,
        market_calendar_version=MARKET_CALENDAR_VERSION,
        holiday_snapshot_sha256=HOLIDAY_SNAPSHOT_SHA256,
        jepx_calendar_snapshot_sha256=JEPX_CALENDAR_SNAPSHOT_SHA256,
        evaluation_start=evaluation_start,
        minimum_evaluation_days=90,
        frozen_at=frozen_at or datetime.now(UTC),
    )
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    write_json(lock_path, lock.model_dump(mode="json"))
    return lock


def _require_unscored(artifact_root: Path, lock_sha256: str) -> None:
    """同じlockを記録した完了runが既にあれば再採点を拒否する"""
    if not artifact_root.is_dir():
        return
    for run_directory in artifact_root.iterdir():
        manifest_path = run_directory / "run.json"
        if not run_directory.is_dir() or not manifest_path.is_file():
            continue
        try:
            manifest: object = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ConfigError("Cannot verify previous forward scoring records.") from exc
        if not isinstance(manifest, dict):
            raise ConfigError("Cannot verify previous forward scoring records.")
        if manifest.get("forward_lock_sha256") == lock_sha256:
            raise ConfigError("This forward forecast lock has already been scored.")


def _validate_scoring_data(config: ForecastConfig, lock: ForwardForecastLock) -> int:
    """学習履歴の不変性と90日以上の完全な未観測評価期間を確認する"""
    if _market_digest(_training_market(config)) != lock.training_data_sha256:
        raise ConfigError("Training market data no longer matches the frozen forecast input.")
    market = load_daily_market_data(
        config.database,
        config.features.target_area,
        config.window.delivery_start,
        config.window.evaluation_end,
    )
    dataset = build_forecast_dataset(market, config.features)
    _, _, evaluation_mask = split_forecast_dataset(
        dataset,
        config.window.training_end,
        config.window.validation_end,
        config.window.evaluation_end,
    )
    evaluation_dates = selected_dates(dataset.dates, evaluation_mask)
    if not evaluation_dates or evaluation_dates[0] != lock.evaluation_start:
        raise ConfigError("Forward evaluation period overlaps or starts after the frozen boundary.")
    if len(evaluation_dates) < lock.minimum_evaluation_days:
        raise ConfigError(
            "Forward evaluation requires at least 90 complete 48-interval delivery days."
        )
    if evaluation_dates[-1] != config.window.evaluation_end:
        raise ConfigError("Forward evaluation must include the frozen evaluation_end.")
    return len(evaluation_dates)


def score_forward_forecast(config_path: Path, lock_path: Path) -> Path:
    """凍結仕様と一致する90日以上の未観測期間を1回だけ採点する"""
    lock = _load_lock(lock_path)
    _require_clean_reference(lock.git_commit)
    if sha256_file(config_path.resolve()) != lock.config_sha256:
        raise ConfigError("Forecast configuration does not match the frozen specification.")
    config = load_forecast_config(config_path, verify_database=False)
    if config.analysis_id != lock.analysis_id or config.models.random_seeds != lock.random_seeds:
        raise ConfigError("Forecast model or seed set does not match the frozen specification.")
    if (
        lock.market_calendar_version != MARKET_CALENDAR_VERSION
        or lock.holiday_snapshot_sha256 != HOLIDAY_SNAPSHOT_SHA256
        or lock.jepx_calendar_snapshot_sha256 != JEPX_CALENDAR_SNAPSHOT_SHA256
    ):
        raise ConfigError("Market calendar does not match the frozen forecast specification.")
    lock_sha256 = sha256_file(lock_path.resolve())
    _require_unscored(config.output.run_dir, lock_sha256)
    evaluation_days = _validate_scoring_data(config, lock)
    scoring_fingerprint = database_content_fingerprint(config.database)

    # 重い学習は全ての凍結検査が通った後にだけ起動する
    from jepx_market_analytics.forecasting.pipeline import run_forecast_comparison

    return run_forecast_comparison(
        config_path,
        verify_database=False,
        completion_metadata={
            "forward_lock_sha256": lock_sha256,
            "training_database_fingerprint": lock.training_database_fingerprint,
            "scoring_database_fingerprint": scoring_fingerprint,
            "forward_evaluation_start": lock.evaluation_start,
            "forward_evaluation_days": evaluation_days,
        },
    )
