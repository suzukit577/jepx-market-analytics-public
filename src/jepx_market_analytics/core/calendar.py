"""Combine official holidays with the JEPX trading calendar."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from hashlib import sha256
from importlib import resources

import numpy as np

HOLIDAY_COVERAGE_START = date(2023, 1, 1)
HOLIDAY_COVERAGE_END = date(2027, 12, 31)
HOLIDAY_SOURCE_URL = "https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv"
HOLIDAY_TERMS_URL = "https://www.cao.go.jp/notice/rule.html"
JEPX_CALENDAR_INDEX_URL = "https://www.jepx.jp/"
MARKET_CALENDAR_VERSION = "2026-10-12.1"
HOLIDAY_SNAPSHOT_SHA256 = "eb3fd1a8386f5add2bc22bf131d18559f3a83f4391a3199686ded6efb260e0c3"
JEPX_CALENDAR_SNAPSHOT_SHA256 = "a3b10cd80e680e8a8c785e08a01e3472c5dfc67d45c0989029f9eda52f479d23"

CALENDAR_FEATURE_NAMES = (
    "weekday_sin",
    "weekday_cos",
    "year_sin",
    "year_cos",
    "is_weekend",
    "is_holiday",
    "is_weekend_or_holiday",
)

_HOLIDAY_RESOURCE = "resources/cabinet-office-holidays-2023-2027.csv"
_JEPX_FORWARD_RESOURCE = "resources/jepx-forward-daytime-exclusions-2023-2027.csv"
_JEPX_EXCLUSION_TYPES = frozenset({"holiday_or_substitute", "other"})


@dataclass(frozen=True)
class MarketCalendarDay:
    """Store demand and JEPX calendar classifications for one day."""

    calendar_date: date
    iso_weekday: int
    holiday_name: str | None
    is_weekend: bool
    is_holiday: bool
    is_weekend_or_holiday: bool
    jepx_forward_daytime_exclusion_type: str | None
    is_jepx_forward_daytime_delivery_day: bool
    spot_auction_date: date
    calendar_version: str


@lru_cache(maxsize=1)
def _holiday_names() -> dict[date, str]:
    """Validate the bundled Cabinet Office snapshot and extract holiday dates and names."""
    resource = resources.files("jepx_market_analytics").joinpath(_HOLIDAY_RESOURCE)
    raw = resource.read_bytes()
    observed_hash = sha256(raw).hexdigest()
    if observed_hash != HOLIDAY_SNAPSHOT_SHA256:
        raise ValueError("Bundled holiday snapshot hash does not match the calendar contract.")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    if reader.fieldnames != ["date", "holiday_name"]:
        raise ValueError("Bundled holiday snapshot has an unexpected header.")

    holidays: dict[date, str] = {}
    for row in reader:
        current = date.fromisoformat(row["date"])
        name = row["holiday_name"].strip()
        if not HOLIDAY_COVERAGE_START <= current <= HOLIDAY_COVERAGE_END:
            raise ValueError("Bundled holiday snapshot contains an out-of-contract date.")
        if not name or current in holidays:
            raise ValueError("Bundled holiday snapshot contains an invalid or duplicate row.")
        holidays[current] = name
    if not holidays:
        raise ValueError("Bundled holiday snapshot is empty.")
    return holidays


@lru_cache(maxsize=1)
def _jepx_forward_exclusions() -> dict[date, str]:
    """
    Validate the bundled delivery exclusions for JEPX daytime contracts and extract their dates.
    """
    resource = resources.files("jepx_market_analytics").joinpath(_JEPX_FORWARD_RESOURCE)
    raw = resource.read_bytes()
    observed_hash = sha256(raw).hexdigest()
    if observed_hash != JEPX_CALENDAR_SNAPSHOT_SHA256:
        raise ValueError("Bundled JEPX calendar snapshot hash does not match the contract.")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    if reader.fieldnames != ["date", "exclusion_type", "source_calendar_year"]:
        raise ValueError("Bundled JEPX calendar snapshot has an unexpected header.")

    exclusions: dict[date, str] = {}
    holidays = _holiday_names()
    for row in reader:
        current = date.fromisoformat(row["date"])
        exclusion_type = row["exclusion_type"].strip()
        source_year = int(row["source_calendar_year"])
        if not HOLIDAY_COVERAGE_START <= current <= HOLIDAY_COVERAGE_END:
            raise ValueError("Bundled JEPX calendar contains an out-of-contract date.")
        if current.weekday() >= 5:
            raise ValueError("JEPX non-weekend exclusions must not duplicate Saturdays or Sundays.")
        if exclusion_type not in _JEPX_EXCLUSION_TYPES or current in exclusions:
            raise ValueError("Bundled JEPX calendar contains an invalid or duplicate row.")
        if not 2022 <= source_year <= 2026:
            raise ValueError("Bundled JEPX calendar contains an unexpected source year.")
        if (exclusion_type == "holiday_or_substitute") != (current in holidays):
            raise ValueError(
                "JEPX holiday classification disagrees with the official holiday snapshot."
            )
        exclusions[current] = exclusion_type
    if not exclusions:
        raise ValueError("Bundled JEPX calendar snapshot is empty.")
    return exclusions


def market_calendar_day(current: date) -> MarketCalendarDay:
    """Build one daily record from official holidays and the JEPX calendar."""
    if not HOLIDAY_COVERAGE_START <= current <= HOLIDAY_COVERAGE_END:
        raise ValueError(
            "Calendar date is outside the fixed official holiday snapshot: "
            f"{HOLIDAY_COVERAGE_START}..{HOLIDAY_COVERAGE_END}."
        )
    holiday_name = _holiday_names().get(current)
    is_weekend = current.weekday() >= 5
    is_holiday = holiday_name is not None
    jepx_exclusion = "weekend" if is_weekend else _jepx_forward_exclusions().get(current)
    return MarketCalendarDay(
        calendar_date=current,
        iso_weekday=current.isoweekday(),
        holiday_name=holiday_name,
        is_weekend=is_weekend,
        is_holiday=is_holiday,
        is_weekend_or_holiday=is_weekend or is_holiday,
        jepx_forward_daytime_exclusion_type=jepx_exclusion,
        is_jepx_forward_daytime_delivery_day=jepx_exclusion is None,
        spot_auction_date=current - timedelta(days=1),
        calendar_version=MARKET_CALENDAR_VERSION,
    )


def market_calendar(start: date, end: date) -> tuple[MarketCalendarDay, ...]:
    """Return a complete daily market calendar including both endpoints."""
    if start > end:
        raise ValueError("Market calendar start must not be after end.")
    return tuple(
        market_calendar_day(start + timedelta(days=offset))
        for offset in range((end - start).days + 1)
    )


def calendar_provenance() -> dict[str, str]:
    """Return the calendar version for run artifacts and prospective locks."""
    return {
        "market_calendar_version": MARKET_CALENDAR_VERSION,
        "holiday_snapshot_sha256": HOLIDAY_SNAPSHOT_SHA256,
        "jepx_calendar_snapshot_sha256": JEPX_CALENDAR_SNAPSHOT_SHA256,
    }


def calendar_feature_values(current: date) -> tuple[float, ...]:
    """Return daily calendar features known before the forecast date in a fixed order."""
    calendar = market_calendar_day(current)
    weekday = float(current.weekday())
    year_day = float(current.timetuple().tm_yday - 1)
    return (
        float(np.sin(2.0 * np.pi * weekday / 7.0)),
        float(np.cos(2.0 * np.pi * weekday / 7.0)),
        float(np.sin(2.0 * np.pi * year_day / 365.2425)),
        float(np.cos(2.0 * np.pi * year_day / 365.2425)),
        float(calendar.is_weekend),
        float(calendar.is_holiday),
        float(calendar.is_weekend_or_holiday),
    )
