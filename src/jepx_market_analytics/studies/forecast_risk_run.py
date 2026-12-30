"""Reanalyze Tokyo forecasts on pinned inputs and record future predictions before the cutoff."""

import hashlib
import json
from datetime import UTC, date, datetime, time
from pathlib import Path

import numpy as np
from pydantic import Field

from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    code_reference,
    repository_root,
    sha256_file,
    write_json,
    write_rows,
)
from jepx_market_analytics.core.config import ConfigSection, IsoDatetime, Sha256
from jepx_market_analytics.data.contracts import JST
from jepx_market_analytics.data.jepx import fetch_spot_csv
from jepx_market_analytics.data.market import parse_market_csv
from jepx_market_analytics.data.raw_snapshot import write_exclusive_bytes, write_exclusive_json
from jepx_market_analytics.studies.forecast_risk import (
    DAY,
    Array,
    Forecast,
    Score,
    Study,
    calibrate,
    history,
    read_study,
    score_day,
    summarize,
)


def _now() -> datetime:
    """Read a timezone-aware clock for deadline and save-time comparisons."""
    return datetime.now(UTC)


def _save(config: Path, spec: Study, rows: list[Score], metadata: dict[str, object]) -> Path:
    """Record completion after saving input versions, daily values and aggregates."""
    run = begin_artifact_run(config.resolve().parent.parent / "artifacts", spec.analysis_id)
    provenance = run.capture_provenance(config)
    write_rows(run.output / "daily.csv", rows)
    write_json(
        run.output / "summary.json",
        {
            "analysis_id": spec.analysis_id,
            "database_fingerprint": spec.database_fingerprint,
            "config_sha256": sha256_file(config),
            **metadata,
            **summarize(rows, spec),
        },
    )
    run.complete({"analysis_id": spec.analysis_id, **provenance, **metadata, **code_reference()})
    return run.output


def backtest(config: Path) -> Path:
    """Advance one historical day at a time and forecast before comparing with observations."""
    spec = read_study(config)
    data = history(spec)
    fitted = calibrate(data, spec)
    rows = []
    for i in range(fitted.origin, len(data)):
        forecasts = fitted.predict(data[:i])
        rows.extend(score_day(spec.history_start + i * DAY, forecasts, data[i - 1], data[i]))
    return _save(config, spec, rows, {"evaluation": "retrospective"})


class Registration(ConfigSection):
    """Store the preregistration time and public file versions needed for reproduction."""

    commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    frozen_at: IsoDatetime
    config_sha256: Sha256
    uv_lock_sha256: Sha256
    database_fingerprint: Sha256


def deadline(delivery: date) -> datetime:
    """Return the usual 10 a.m. JST bidding deadline on the preceding day."""
    return datetime.combine(delivery - DAY, time(10), JST)


def _reference(config: Path, spec: Study, frozen: datetime) -> Registration:
    """Apply identical version and deadline constraints at freeze and reuse."""
    reference = code_reference()
    commit = reference["git_commit"]
    if not isinstance(commit, str) or reference["git_dirty"] is not False:
        raise ValueError("A clean Git checkout is required.")
    if frozen.utcoffset() is None or frozen >= deadline(spec.forward_start):
        raise ValueError("Registration must precede the first delivery bid deadline.")
    return Registration(
        commit=commit,
        frozen_at=frozen,
        config_sha256=sha256_file(config),
        uv_lock_sha256=sha256_file(repository_root() / "uv.lock"),
        database_fingerprint=spec.database_fingerprint,
    )


def freeze(config: Path, lock: Path) -> None:
    """Verify historical inputs and create a reusable preregistration file."""
    spec = read_study(config)
    calibrate(history(spec), spec)
    registration = _reference(config, spec, _now())
    write_exclusive_json(lock, registration.model_dump(mode="json"))


def _load(config: Path, lock: Path) -> tuple[Study, Registration, Array]:
    """Compare the published registration with the working environment."""
    spec = read_study(config)
    registration = Registration.model_validate_json(lock.read_bytes())
    if registration != _reference(config, spec, registration.frozen_at):
        raise ValueError("Frozen commit, configuration or dependency lock changed.")
    return spec, registration, history(spec)


def _updated(data: Array, spec: Study, payload: bytes, end: date) -> Array:
    """
    Verify overlapping Tokyo prices before extending pinned history from the fiscal 2026 release.
    """
    table = parse_market_csv(payload, 2026, source_end=end)
    observed = np.asarray([r.tokyo_price_yen_per_kwh for r in table.intervals]).reshape(-1, 48)
    start = (date(2026, 4, 1) - spec.history_start).days
    if not np.array_equal(data[start:], observed[: len(data) - start]):
        raise ValueError("The FY2026 archive differs from the pinned Tokyo history.")
    return np.concatenate((data[:start], observed))


def _prediction_digest(forecasts: dict[str, Forecast]) -> str:
    """Compare slot and scenario order allowing only minor floating-point differences."""
    digest = hashlib.sha256()
    for name, f in sorted(forecasts.items()):
        digest.update(name.encode("ascii"))
        for values in (f.point, f.paths):
            digest.update(np.round(values, 8).astype(">f8").tobytes())
    return digest.hexdigest()


def check_time(delivery: date, stamp: datetime, registration: Registration, spec: Study) -> None:
    """Accept only records completed the preceding day before the deadline."""
    if not spec.forward_start <= delivery <= spec.forward_end:
        raise ValueError("Outside the registered delivery period.")
    if (
        stamp.utcoffset() is None
        or stamp < registration.frozen_at
        or stamp.astimezone(JST).date() != delivery - DAY
        or stamp >= deadline(delivery)
    ):
        raise ValueError("Forecast must finish on the previous day before 10:00 JST.")


def _record_values(forecasts: dict[str, Forecast], payload: bytes, lock: Path) -> dict[str, object]:
    """Store point forecasts at prediction time and a hash covering all reproducible paths."""
    return {
        "lock_sha256": sha256_file(lock),
        "csv_sha256": hashlib.sha256(payload).hexdigest(),
        "forecast_sha256": _prediction_digest(forecasts),
        "points": {name: np.round(f.point, 8).tolist() for name, f in forecasts.items()},
    }


def record(config: Path, lock: Path, archive: Path, csv: Path | None) -> date:
    """
    Record the fiscal-year CSV through today and tomorrow's predictions once. Reject backfills.
    """
    spec, registration, data = _load(config, lock)
    delivery = _now().astimezone(JST).date() + DAY
    check_time(delivery, _now(), registration, spec)
    if (archive / f"{delivery}.json").exists():
        raise ValueError("This delivery day has already been recorded.")
    payload = csv.read_bytes() if csv else fetch_spot_csv("spot_summary_2026.csv").payload
    past = _updated(data, spec, payload, delivery - DAY)
    values = _record_values(calibrate(data, spec).predict(past), payload, lock)
    destination = archive / f"{delivery}.csv"
    if destination.exists():
        if destination.read_bytes() != payload:
            raise ValueError("The stored CSV cannot be replaced.")
    else:
        write_exclusive_bytes(destination, payload)
    stamp = _now()
    check_time(delivery, stamp, registration, spec)
    write_exclusive_json(
        archive / f"{delivery}.json", {"delivery": delivery, "recorded_at": stamp, **values}
    )
    return delivery


def score_forward(config: Path, lock: Path, archive: Path, csv: Path | None) -> Path:
    """
    Recheck all timestamps, inputs and forecasts after the period and score once against the final
    release.
    """
    spec, registration, data = _load(config, lock)
    if _now().astimezone(JST).date() <= spec.forward_end:
        raise ValueError("Wait until the full delivery period has ended.")
    marker = archive / "scored.json"
    if marker.exists():
        raise ValueError("The archive has already been scored.")
    payload = csv.read_bytes() if csv else fetch_spot_csv("spot_summary_2026.csv").payload
    actual = _updated(data, spec, payload, spec.forward_end)
    fitted = calibrate(data, spec)
    rows = []
    for index in range((spec.forward_end - spec.forward_start).days + 1):
        day = spec.forward_start + index * DAY
        saved = json.loads((archive / f"{day}.json").read_bytes())
        if not isinstance(saved, dict) or not isinstance(saved.get("recorded_at"), str):
            raise ValueError("Missing record timestamp.")
        check_time(day, datetime.fromisoformat(saved.pop("recorded_at")), registration, spec)
        raw = (archive / f"{day}.csv").read_bytes()
        past = _updated(data, spec, raw, day - DAY)
        forecasts = fitted.predict(past)
        if saved != {"delivery": day.isoformat(), **_record_values(forecasts, raw, lock)}:
            raise ValueError(f"Archive mismatch on {day}.")
        if not np.array_equal(actual[: len(past)], past):
            raise ValueError(f"Revised Tokyo prices on {day} require separate analysis.")
        rows.extend(score_day(day, forecasts, past[-1], actual[len(past)]))
    final_csv = archive / "actual.csv"
    if final_csv.exists():
        if final_csv.read_bytes() != payload:
            raise ValueError("The recorded final CSV has changed.")
    else:
        write_exclusive_bytes(final_csv, payload)
    result = _save(
        config,
        spec,
        rows,
        {
            "evaluation": "prospective",
            "lock_sha256": sha256_file(lock),
            "actual_sha256": hashlib.sha256(payload).hexdigest(),
        },
    )
    write_exclusive_json(marker, {"run_id": result.name})
    return result


def scheduled_run(config: Path, lock: Path, archive: Path) -> str:
    """
    Fetch only on forecast or scoring dates and avoid repeat downloads after restarts or retries.
    """
    spec = read_study(config)
    now = _now().astimezone(JST)
    day = now.date() + DAY
    if spec.forward_start <= day <= spec.forward_end:
        if (archive / f"{day}.json").exists():
            return f"{day} already recorded"
        if now >= deadline(day):
            raise ValueError(f"Missed deadline for {day}. Do not backfill.")
        return f"Recorded {record(config, lock, archive, None)}"
    if now.date() == spec.forward_end + DAY and not (archive / "scored.json").exists():
        if any(
            not (archive / f"{spec.forward_start + i * DAY}.json").is_file()
            for i in range((spec.forward_end - spec.forward_start).days + 1)
        ):
            raise ValueError("Cannot score a period with missing forecast days.")
        return f"Scored {score_forward(config, lock, archive, None).name}"
    return "Outside collection window or already scored"
