"""Verify time boundaries, storage and replay for point and cost forecasts."""

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from jepx_market_analytics.data.contracts import JST
from jepx_market_analytics.risk.path_scoring import empirical_energy_score
from jepx_market_analytics.studies import forecast_risk_run as run
from jepx_market_analytics.studies.forecast_risk import (
    DAY,
    Array,
    Forecast,
    Score,
    Study,
    calibrate,
    read_study,
    score_day,
    summarize,
)

CONFIG = Path(__file__).parents[3] / "configs/forecast-risk-v1.toml"
SPEC = read_study(CONFIG)


def _prices() -> Array:
    """Generate a synthetic price matrix longer than the pinned period."""
    return np.random.default_rng(577).uniform(8, 13, (1461, 48))


def test_out_of_sample_residuals_and_daily_lags() -> None:
    data = _prices()
    fitted = calibrate(data, SPEC)
    first = fitted.origin
    before = fitted.predict(data[:first])
    data[first:] += 25.0
    after = calibrate(data, SPEC).predict(data[:first])
    assert before["ridge"].paths.shape == (365, 48)
    for key in before:
        np.testing.assert_array_equal(before[key].paths, after[key].paths)
    np.testing.assert_allclose(
        before["previous_day"].paths - data[first - 1], np.diff(data[first - 366 : first], axis=0)
    )
    np.testing.assert_allclose(
        before["ridge_additive"].paths - before["ridge"].point, fitted.errors["previous_day"]
    )
    np.testing.assert_allclose(before["previous_week"].point, data[first - 7])
    with pytest.raises(ValueError):
        fitted.predict(data[: first - 1])


def test_exact_energy_and_purchase_loss_units() -> None:
    paths = np.array([[0.0, 0.0], [2.0, 2.0], [1.0, 1.0]])
    for order in (paths, paths[[1, 0, 2]]):
        assert empirical_energy_score(order, np.ones(2)) == pytest.approx(2 / 9)
    prices = np.full(48, 10.0)
    forecasts = {"base": Forecast(prices, np.tile(prices, (100, 1)))}
    result = score_day(date(2026, 1, 1), forecasts, prices, prices + 1)[0]
    assert result.realized_yen == 48000
    assert result.pinball95_yen == 45600
    assert result.excess95
    assert not score_day(date(2026, 1, 1), forecasts, prices, prices)[0].excess95


def test_precommit_and_record_deadlines(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    data = _prices()
    lock = tmp_path / "lock.json"
    first = SPEC.forward_start
    cutoff = run.deadline(first)
    now = cutoff - timedelta(seconds=1)
    monkeypatch.setattr(run, "_now", lambda: now)
    monkeypatch.setattr(run, "history", lambda spec: data)
    monkeypatch.setattr(run, "code_reference", lambda: {"git_commit": "a" * 40, "git_dirty": False})
    run.freeze(CONFIG, lock)
    registration = run.Registration.model_validate_json(lock.read_bytes())
    run.check_time(first, now, registration, SPEC)
    for now in (cutoff, cutoff + timedelta(seconds=1)):
        with pytest.raises(ValueError, match="deadline"):
            run.freeze(CONFIG, tmp_path / "late.json")
        with pytest.raises(ValueError, match="10:00"):
            run.check_time(first, now, registration, SPEC)
    monkeypatch.setattr(run, "code_reference", lambda: {"git_commit": "b" * 40, "git_dirty": False})
    with pytest.raises(ValueError, match="changed"):
        run.record(CONFIG, lock, tmp_path, None)


def test_missing_or_modified_day_rejected_before_scoring(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    data = _prices()
    lock = tmp_path / "lock.json"
    archive = tmp_path / "archive"
    csv = tmp_path / "input.csv"
    csv.write_bytes(b"synthetic")
    now = datetime(2026, 12, 31, 8, tzinfo=JST)
    monkeypatch.setattr(run, "_now", lambda: now)
    monkeypatch.setattr(run, "history", lambda spec: data)
    monkeypatch.setattr(run, "code_reference", lambda: {"git_commit": "a" * 40, "git_dirty": False})
    monkeypatch.setattr(
        run,
        "_updated",
        lambda data, spec, payload, end: data[: (end - spec.history_start).days + 1],
    )
    run.freeze(CONFIG, lock)
    assert run.record(CONFIG, lock, archive, csv) == SPEC.forward_start
    assert "already recorded" in run.scheduled_run(CONFIG, lock, archive)
    with pytest.raises(ValueError, match="already"):
        run.record(CONFIG, lock, archive, csv)
    with pytest.raises(ValueError, match="Wait"):
        run.score_forward(CONFIG, lock, archive, csv)
    record = archive / "2027-01-01.json"
    values = json.loads(record.read_text())
    values["forecast_sha256"] = "9" * 64
    record.write_text(json.dumps(values))
    now = datetime(2027, 4, 1, 8, tzinfo=JST)
    with pytest.raises(ValueError, match="missing"):
        run.scheduled_run(CONFIG, lock, archive)
    with pytest.raises(ValueError, match="mismatch"):
        run.score_forward(CONFIG, lock, archive, csv)
    assert not (archive / "scored.json").exists()
    now += DAY
    assert "Outside" in run.scheduled_run(CONFIG, lock, archive)


def test_complete_archive_replays_all_90_days_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Reproduce all forecasts and ensure post-scoring reruns neither download nor save data."""
    data = _prices()
    archive = tmp_path / "days"
    lock = tmp_path / "registration.json"
    now = datetime(2026, 12, 30, 8, tzinfo=JST)
    monkeypatch.setattr(run, "_now", lambda: now)
    monkeypatch.setattr(run, "history", lambda spec: data)
    monkeypatch.setattr(run, "code_reference", lambda: {"git_commit": "a" * 40, "git_dirty": False})
    monkeypatch.setattr(
        run,
        "_updated",
        lambda data, spec, payload, end: data[: (end - spec.history_start).days + 1],
    )
    downloads: list[str] = []

    def fetch(name: str) -> SimpleNamespace:
        downloads.append(name)
        return SimpleNamespace(payload=now.date().isoformat().encode())

    monkeypatch.setattr(run, "fetch_spot_csv", fetch)

    def save(config: Path, spec: Study, rows: list[Score], metadata: dict[str, object]) -> Path:
        assert len(rows) == 450
        assert rows[0].day == SPEC.forward_start
        assert rows[-1].day == SPEC.forward_end
        assert metadata["evaluation"] == "prospective"
        assert summarize(rows, spec)["end"] == SPEC.forward_end
        return tmp_path / "result"

    monkeypatch.setattr(run, "_save", save)
    run.freeze(CONFIG, lock)
    assert "Outside" in run.scheduled_run(CONFIG, lock, archive)
    for i in range(90):
        now += DAY
        assert (
            run.scheduled_run(CONFIG, lock, archive) == f"Recorded {SPEC.forward_start + i * DAY}"
        )
        assert "already recorded" in run.scheduled_run(CONFIG, lock, archive)
    now = datetime(2027, 4, 1, 8, tzinfo=JST)
    assert run.scheduled_run(CONFIG, lock, archive) == "Scored result"
    assert "already scored" in run.scheduled_run(CONFIG, lock, archive)
    assert downloads == ["spot_summary_2026.csv"] * 91


def test_equal_slot_distributions_can_reverse_daily_cost_warnings() -> None:
    """Keep every slot's prices fixed and change only which shocks occur together."""
    previous = np.full(48, 10.0)
    realized = previous + 1.0
    signs = np.repeat([-1.0, 1.0], 50)[:, None]
    together = previous + signs * 2.0
    offset = together.copy()
    offset[:, 1::2] = together[::-1, 1::2]
    np.testing.assert_array_equal(np.sort(together, axis=0), np.sort(offset, axis=0))

    forecasts = {
        "synchronous": Forecast(previous, together),
        "offsetting": Forecast(previous, offset),
    }
    joint, balanced = score_day(date(2026, 1, 1), forecasts, previous, realized)
    for result in (joint, balanced):
        assert result.mae == result.crps == 1.0
        assert result.realized_yen == 48_000
    # At 1 MWh per slot, 48 equal shocks of 2 JPY/kWh add 96,000 yen.
    assert joint.var95_yen == joint.es95_yen == 96_000
    assert balanced.var95_yen == balanced.es95_yen == 0
    assert not joint.excess95 and balanced.excess95
    assert joint.pinball95_yen == 2_400
    assert balanced.pinball95_yen == 45_600
    assert joint.variogram == 0 < balanced.variogram


def test_equal_slot_marginals_separate_the_threshold_from_the_tail_mean() -> None:
    """Replace one alternating pair at a time with one all-high day and one all-low day."""
    previous = np.full(48, 10.0)
    alternating = np.tile([8.0, 12.0], 24)
    paths = np.tile(np.stack([alternating, alternating[::-1]]), (50, 1))
    for k in range(51):
        if k:
            paths[2 * k - 2] = 8.0
            paths[2 * k - 1] = 12.0
        np.testing.assert_array_equal((paths == 12.0).sum(axis=0), np.full(48, 50))
        (result,) = score_day(
            date(2026, 1, 1), {"mixed": Forecast(previous, paths)}, previous, previous + 1.0
        )
        # k days have a positive increase. Rank 95 enters that group at k = 6.
        assert result.var95_yen == (96_000 if k >= 6 else 0)
        assert result.es95_yen == min(k, 5) * 96_000 / 5
        assert result.excess95 == (k < 6)
        assert result.mae == result.crps == 1.0
