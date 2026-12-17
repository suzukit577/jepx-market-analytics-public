"""公式祝休日とJEPX公表カレンダーを統合したマスタを検査する"""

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
    """JEPX公表カレンダーの祝日区分を先渡昼間型の受渡可否へ反映する"""
    calendar = market_calendar_day(date(2026, 10, 12))

    assert calendar.holiday_name == "スポーツの日"
    assert calendar.is_holiday
    assert calendar.is_weekend_or_holiday
    assert calendar.jepx_forward_daytime_exclusion_type == "holiday_or_substitute"
    assert not calendar.is_jepx_forward_daytime_delivery_day
    assert calendar.spot_auction_date == date(2026, 10, 11)


def test_weekend_and_holiday_are_independent_calendar_dimensions() -> None:
    """通常の土曜と平日の振替休日を同じ理由の休日として扱わない"""
    saturday = market_calendar_day(date(2026, 10, 10))
    substitute = market_calendar_day(date(2026, 5, 6))

    assert saturday.is_weekend and not saturday.is_holiday
    assert not substitute.is_weekend and substitute.is_holiday
    assert saturday.is_weekend_or_holiday and substitute.is_weekend_or_holiday
    assert saturday.jepx_forward_daytime_exclusion_type == "weekend"
    assert substitute.jepx_forward_daytime_exclusion_type == "holiday_or_substitute"


def test_jepx_other_exclusion_is_not_inferred_from_public_holidays() -> None:
    """JEPX固有のその他除外日を内閣府祝日とは別の区分で保持する"""
    excluded = market_calendar_day(date(2026, 5, 1))
    ordinary = market_calendar_day(date(2026, 5, 7))

    assert not excluded.is_weekend_or_holiday
    assert excluded.jepx_forward_daytime_exclusion_type == "other"
    assert not excluded.is_jepx_forward_daytime_delivery_day
    assert ordinary.jepx_forward_daytime_exclusion_type is None
    assert ordinary.is_jepx_forward_daytime_delivery_day


def test_calendar_features_have_one_canonical_order() -> None:
    """予測実装間で共有する列名と祝休日フラグの順序を固定する"""
    values = calendar_feature_values(date(2026, 10, 12))

    assert len(values) == len(CALENDAR_FEATURE_NAMES)
    assert CALENDAR_FEATURE_NAMES[-3:] == (
        "is_weekend",
        "is_holiday",
        "is_weekend_or_holiday",
    )
    assert values[-3:] == (0.0, 1.0, 1.0)


def test_market_calendar_returns_every_calendar_day() -> None:
    """祝休日を飛ばさず、公式市場区分を持つ連続したマスタ行を返す"""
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
    """年度公開スケジュールの「その他」を祝日から推測せず固定する"""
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
    """公式区分の週末と平日祝日が全対象日で欠けないことを検査する"""
    rows = market_calendar(date(2023, 1, 1), date(2027, 12, 31))

    for row in rows:
        if row.is_weekend:
            assert row.jepx_forward_daytime_exclusion_type == "weekend"
        elif row.is_holiday:
            assert row.jepx_forward_daytime_exclusion_type == "holiday_or_substitute"


def test_calendar_provenance_identifies_both_fixed_snapshots() -> None:
    """分析成果物が暦版、祝休日、JEPXカレンダーsnapshotを明示できる"""
    provenance = calendar_provenance()

    assert provenance["market_calendar_version"] == "2026-10-12.1"
    assert len(provenance["holiday_snapshot_sha256"]) == 64
    assert len(provenance["jepx_calendar_snapshot_sha256"]) == 64


def test_calendar_rejects_dates_outside_fixed_official_snapshot() -> None:
    """未公表年の祝日を規則から推測せず、snapshot更新を要求する"""
    with pytest.raises(ValueError, match="outside the fixed official holiday snapshot"):
        market_calendar_day(date(2028, 1, 1))
