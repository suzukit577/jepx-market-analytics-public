"""Verify prospective locks, date boundaries and single-use scoring."""

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from jepx_market_analytics.analytics.market_frame import DailyMarketData
from jepx_market_analytics.core.config import ConfigError
from jepx_market_analytics.forecasting import forward
from jepx_market_analytics.forecasting.config import load_forecast_config
from jepx_market_analytics.forecasting.features import ForecastDataset

ROOT = Path(__file__).parents[3]
FORWARD_CONFIG = ROOT / "configs" / "forward" / "forecast-2026q4.toml"


def _market(dates: tuple[date, ...]) -> DailyMarketData:
    """Generate synthetic dates with 48 finite prices each."""
    shape = (len(dates), 48)
    return DailyMarketData(
        dates=dates,
        target_price=np.full(shape, 10.0),
        system_price=np.full(shape, 9.0),
        matched_mwh=np.full(shape, 100.0),
    )


def _dataset(dates: tuple[date, ...]) -> ForecastDataset:
    """Build a minimal forecast dataset for period checks."""
    return ForecastDataset(
        dates=dates,
        base_features=np.ones((len(dates), 48, 1)),
        topology_features=np.ones((len(dates), 1)),
        fundamental_features=np.ones((len(dates), 48, 1)),
        targets=np.ones((len(dates), 48)),
        base_feature_names=("base",),
        topology_feature_names=("topology",),
        fundamental_feature_names=("fundamental",),
    )


def test_freeze_records_inputs_only_before_first_bid_deadline(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Save settings immediately before the deadline and reject writes and reads at or after it."""
    config = load_forecast_config(FORWARD_CONFIG, verify_database=False)
    training_dates = tuple(
        config.window.delivery_start + timedelta(days=offset)
        for offset in range((config.window.validation_end - config.window.delivery_start).days + 1)
    )
    monkeypatch.setattr(forward, "_require_clean_reference", lambda expected=None: "a" * 40)
    monkeypatch.setattr(forward, "load_forecast_config", lambda path: config)
    monkeypatch.setattr(forward, "_training_market", lambda current: _market(training_dates))
    lock_path = tmp_path / "forecast.lock.json"

    lock = forward.freeze_forecast_spec(
        FORWARD_CONFIG,
        lock_path,
        date(2026, 10, 4),
        frozen_at=datetime(2026, 10, 3, 0, 59, 59, tzinfo=UTC),
    )

    saved = json.loads(lock_path.read_text(encoding="utf-8"))
    assert saved == lock.model_dump(mode="json")
    assert lock.git_commit == "a" * 40
    assert lock.random_seeds == [577, 578, 579, 580, 581]
    assert lock.evaluation_start == date(2026, 10, 4)
    assert lock.schema_version == 3
    assert lock.market_calendar_version == "2026-10-12.1"
    assert len(lock.holiday_snapshot_sha256) == 64
    assert len(lock.jepx_calendar_snapshot_sha256) == 64
    assert forward._load_lock(lock_path) == lock
    # The 10 a.m. JST deadline before first delivery corresponds to 01:00 UTC.
    for hour in (1, 2):
        late_path = tmp_path / f"late-{hour}.json"
        with pytest.raises(ValueError, match="bid deadline"):
            forward.freeze_forecast_spec(
                FORWARD_CONFIG,
                late_path,
                date(2026, 10, 4),
                frozen_at=datetime(2026, 10, 3, hour, tzinfo=UTC),
            )
        assert not late_path.exists()
    saved["frozen_at"] = "2026-10-03T10:00:00+09:00"
    late_lock = tmp_path / "late-saved.json"
    late_lock.write_text(json.dumps(saved), encoding="utf-8")
    with pytest.raises(ConfigError, match="bid deadline"):
        forward._load_lock(late_lock)
    with pytest.raises(ConfigError, match="already exists"):
        forward.freeze_forecast_spec(FORWARD_CONFIG, lock_path, date(2026, 10, 4))


@pytest.mark.parametrize(
    ("evaluation_days", "skip_first", "planned_end", "message"),
    [
        (89, False, date(2027, 1, 1), "at least 90"),
        (90, True, date(2027, 1, 2), "overlaps or starts after"),
        (90, False, date(2027, 1, 2), "evaluation_end"),
        (90, False, date(2027, 1, 1), None),
    ],
)
def test_scoring_requires_the_whole_frozen_evaluation_period(
    monkeypatch: pytest.MonkeyPatch,
    evaluation_days: int,
    skip_first: bool,
    planned_end: date,
    message: str | None,
) -> None:
    """Require at least 90 days including both preregistered endpoints."""
    config = load_forecast_config(FORWARD_CONFIG, verify_database=False)
    training_dates = tuple(
        config.window.delivery_start + timedelta(days=offset)
        for offset in range((config.window.validation_end - config.window.delivery_start).days + 1)
    )
    evaluation_start = date(2026, 10, 4) + timedelta(days=int(skip_first))
    evaluation_dates = tuple(
        evaluation_start + timedelta(days=offset) for offset in range(evaluation_days)
    )
    dataset_dates = (
        tuple(
            date(2026, 7, 1) + timedelta(days=offset)
            for offset in range((date(2026, 10, 3) - date(2026, 7, 1)).days + 1)
        )
        + evaluation_dates
    )
    training_market = _market(training_dates)
    lock = forward.ForwardForecastLock(
        schema_version=3,
        analysis_id="price-forecast-forward-v1",
        config_sha256="a" * 64,
        training_database_fingerprint="b" * 64,
        training_data_sha256=forward._market_digest(training_market),
        git_commit="c" * 40,
        git_dirty=False,
        random_seeds=[577, 578, 579, 580, 581],
        market_calendar_version="2026-10-12.1",
        holiday_snapshot_sha256="e" * 64,
        jepx_calendar_snapshot_sha256="f" * 64,
        evaluation_start=date(2026, 10, 4),
        minimum_evaluation_days=90,
        frozen_at=datetime(2026, 10, 3, 0, 59, 59, tzinfo=UTC),
    )
    monkeypatch.setattr(forward, "_training_market", lambda current: training_market)
    monkeypatch.setattr(forward, "load_daily_market_data", lambda *args: _market(dataset_dates))
    monkeypatch.setattr(forward, "build_forecast_dataset", lambda *args: _dataset(dataset_dates))

    config = config.model_copy(
        update={"window": config.window.model_copy(update={"evaluation_end": planned_end})}
    )
    if message is None:
        assert forward._validate_scoring_data(config, lock) == evaluation_days
    else:
        with pytest.raises(ConfigError, match=message):
            forward._validate_scoring_data(config, lock)


def test_scoring_rejects_a_lock_already_present_in_completed_run(tmp_path: Path) -> None:
    """Reject rescoring a completed run with the same lock hash."""
    run = tmp_path / "price-forecast-forward-v1-20270102T000000Z-12345678"
    run.mkdir()
    (run / "run.json").write_text(
        json.dumps({"forward_lock_sha256": "d" * 64}),
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="already been scored"):
        forward._require_unscored(tmp_path, "d" * 64)


@pytest.mark.parametrize("content", [b"{", b"[]", b"\xff"])
def test_unreadable_run_blocks_repeat_scoring_check(tmp_path: Path, content: bytes) -> None:
    """Stop when previous scoring status cannot be determined."""
    run = tmp_path / "previous"
    run.mkdir()
    (run / "run.json").write_bytes(content)
    with pytest.raises(ConfigError, match="Cannot verify previous"):
        forward._require_unscored(tmp_path, "d" * 64)


def test_forward_summary_uses_scoring_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Match the extended database fingerprint in both summary and completion record."""
    from jepx_market_analytics.forecasting import pipeline

    config = load_forecast_config(FORWARD_CONFIG, verify_database=False)
    output = config.output.model_copy(update={"run_dir": tmp_path})
    config = config.model_copy(update={"output": output})
    dates = tuple(date(2026, 5, 1) + timedelta(days=offset) for offset in range(246))
    monkeypatch.setattr(pipeline, "load_forecast_config", lambda *args, **kwargs: config)
    monkeypatch.setattr(pipeline, "load_daily_market_data", lambda *args: _market(dates))
    monkeypatch.setattr(pipeline, "fit_model_comparison", lambda *args: ())
    with pytest.raises(ValueError, match="scoring database fingerprint"):
        pipeline.run_forecast_comparison(FORWARD_CONFIG, verify_database=False)
    directory = pipeline.run_forecast_comparison(
        FORWARD_CONFIG,
        verify_database=False,
        completion_metadata={
            "scoring_database_fingerprint": "c" * 64,
            "training_database_fingerprint": config.database_fingerprint,
        },
    )
    summary = json.loads((directory / "forecast_summary.json").read_text(encoding="utf-8"))
    manifest = json.loads((directory / "run.json").read_text(encoding="utf-8"))
    assert summary["database_fingerprint"] == manifest["scoring_database_fingerprint"] == "c" * 64
    assert manifest["training_database_fingerprint"] == config.database_fingerprint
