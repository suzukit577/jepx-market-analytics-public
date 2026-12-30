"""Test the combined holiday and JEPX calendar."""

from datetime import date

import pytest

from jepx_market_analytics.core.calendar import (
    CALENDAR_FEATURE_NAMES,
    calendar_feature_values,
    calendar_provenance,
    market_calendar,
    market_calendar_day,
)


def test_public_holiday_matches_jepx_forward_daytime_exclusion() -> None:
    """Apply JEPX holiday categories to daytime forward delivery eligibility."""
    calendar = market_calendar_day(date(2026, 10, 12))

    assert calendar.holiday_name == "スポーツの日"
    assert calendar.is_holiday
    assert calendar.is_weekend_or_holiday
    assert calendar.jepx_forward_daytime_exclusion_type == "holiday_or_substitute"
    assert not calendar.is_jepx_forward_daytime_delivery_day
    assert calendar.spot_auction_date == date(2026, 10, 11)


def test_weekend_and_holiday_are_independent_calendar_dimensions() -> None:
    """Distinguish ordinary Saturdays from weekday substitute holidays."""
    saturday = market_calendar_day(date(2026, 10, 10))
    substitute = market_calendar_day(date(2026, 5, 6))

    assert saturday.is_weekend and not saturday.is_holiday
    assert not substitute.is_weekend and substitute.is_holiday
    assert saturday.is_weekend_or_holiday and substitute.is_weekend_or_holiday
    assert saturday.jepx_forward_daytime_exclusion_type == "weekend"
    assert substitute.jepx_forward_daytime_exclusion_type == "holiday_or_substitute"


def test_jepx_other_exclusion_is_not_inferred_from_public_holidays() -> None:
    """Keep JEPX-specific exclusions separate from Cabinet Office holidays."""
    excluded = market_calendar_day(date(2026, 5, 1))
    ordinary = market_calendar_day(date(2026, 5, 7))

    assert not excluded.is_weekend_or_holiday
    assert excluded.jepx_forward_daytime_exclusion_type == "other"
    assert not excluded.is_jepx_forward_daytime_delivery_day
    assert ordinary.jepx_forward_daytime_exclusion_type is None
    assert ordinary.is_jepx_forward_daytime_delivery_day


def test_calendar_features_have_one_canonical_order() -> None:
    """Fix the order of column names and holiday flags across forecast implementations."""
    values = calendar_feature_values(date(2026, 10, 12))

    assert len(values) == len(CALENDAR_FEATURE_NAMES)
    assert CALENDAR_FEATURE_NAMES[-3:] == (
        "is_weekend",
        "is_holiday",
        "is_weekend_or_holiday",
    )
    assert values[-3:] == (0.0, 1.0, 1.0)


def test_market_calendar_returns_every_calendar_day() -> None:
    """Return consecutive calendar rows with official market categories including holidays."""
    rows = market_calendar(date(2026, 5, 1), date(2026, 5, 7))

    assert [row.calendar_date for row in rows] == [
        date(2026, 5, 1),
        date(2026, 5, 2),
        date(2026, 5, 3),
        date(2026, 5, 4),
        date(2026, 5, 5),
        date(2026, 5, 6),
        date(2026, 5, 7),
    ]
    assert [row.is_jepx_forward_daytime_delivery_day for row in rows] == [
        False,
        False,
        False,
        False,
        False,
        False,
        True,
    ]


def test_jepx_calendar_preserves_every_published_other_exclusion() -> None:
    """Pin other exclusions from the fiscal-year schedule without inferring them from holidays."""
    rows = market_calendar(date(2023, 1, 1), date(2027, 12, 31))
    observed = {
        row.calendar_date for row in rows if row.jepx_forward_daytime_exclusion_type == "other"
    }

    assert observed == {
        date(2023, 1, 3),
        date(2023, 5, 1),
        date(2023, 5, 2),
        date(2024, 1, 2),
        date(2024, 1, 3),
        date(2024, 5, 1),
        date(2024, 5, 2),
        date(2024, 12, 30),
        date(2024, 12, 31),
        date(2025, 1, 2),
        date(2025, 1, 3),
        date(2025, 5, 1),
        date(2025, 5, 2),
        date(2025, 12, 30),
        date(2025, 12, 31),
        date(2026, 1, 2),
        date(2026, 5, 1),
        date(2026, 12, 30),
        date(2026, 12, 31),
        date(2027, 12, 30),
        date(2027, 12, 31),
    }


def test_jepx_calendar_covers_weekends_and_weekday_holidays() -> None:
    """Require official weekend and weekday holiday classifications across the full period."""
    rows = market_calendar(date(2023, 1, 1), date(2027, 12, 31))

    for row in rows:
        if row.is_weekend:
            assert row.jepx_forward_daytime_exclusion_type == "weekend"
        elif row.is_holiday:
            assert row.jepx_forward_daytime_exclusion_type == "holiday_or_substitute"


def test_calendar_provenance_identifies_both_fixed_snapshots() -> None:
    """Record calendar version, holidays and JEPX snapshots in analysis outputs."""
    provenance = calendar_provenance()

    assert provenance["market_calendar_version"] == "2026-10-12.1"
    assert len(provenance["holiday_snapshot_sha256"]) == 64
    assert len(provenance["jepx_calendar_snapshot_sha256"]) == 64


def test_calendar_rejects_dates_outside_fixed_official_snapshot() -> None:
    """Require a snapshot update for unpublished years without inferring holidays."""
    with pytest.raises(ValueError, match="outside the fixed official holiday snapshot"):
        market_calendar_day(date(2028, 1, 1))
