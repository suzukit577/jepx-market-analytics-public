# Market calendar

[日本語](../ja/design/market-calendar.md) · [Documentation](../README.md)

Updated 2026-10-12

## Purpose

Keep days associated with holiday demand patterns separate from market-specific JEPX exclusions. For each calendar date, `core/calendar.py` maintains the following fields.

| Column | Meaning |
| --- | --- |
| `calendar_date` | Calendar date in Japan Standard Time |
| `iso_weekday` | Day of the week, starting with Monday as 1 |
| `holiday_name` | Name of the holiday or day off from the Cabinet Office CSV, missing on other days |
| `is_weekend` | Saturday or Sunday |
| `is_holiday` | National holiday, substitute holiday or intervening public holiday listed in the Cabinet Office CSV |
| `is_weekend_or_holiday` | `is_weekend OR is_holiday`, a combined calendar feature |
| `jepx_forward_daytime_exclusion_type` | Daytime forward delivery exclusion, one of `weekend`, `holiday_or_substitute`, `other` or missing |
| `is_jepx_forward_daytime_delivery_day` | Eligible delivery day for JEPX daytime forward contracts |
| `spot_auction_date` | Spot auction date for that delivery day |
| `calendar_version` | Combined version of the pinned Cabinet Office and JEPX snapshots |

On [JEPX](https://www.jepx.jp/), the annual schedules under Electricity Trading → Trading Overview list trading periods by forward contract and excluded delivery dates for daytime contracts. They distinguish weekends, holidays and substitute holidays, and other exclusions. The package pins non-weekend exclusions for 2023–2027 from fiscal-year 2022–2026 schedules. Derive weekends from dates and keep JEPX-specific `other` exclusions separate from Cabinet Office holidays.

This JEPX delivery calendar applies to daytime forwards. An exclusion does not imply a spot market closure. For day-ahead trading, `spot_auction_date` reflects the next-day delivery convention in the JEPX overview. The official material does not define a general JEPX business day, so the implementation introduces no such concept.

## Pinned inputs and terms

The [Cabinet Office national holidays](https://www8.cao.go.jp/chosei/shukujitsu/gaiyou.html) CSV was retrieved on 2026-10-12. Only rows for 2023–2027 were converted to UTF-8 and pinned in the package. For JEPX, pin the annual schedule PDFs and normalize only non-weekend daytime delivery exclusions to ISO dates and published categories. Record original SHA-256 hashes, transformations, retrieval locations and the [Cabinet Office website terms](https://www.cao.go.jp/notice/rule.html) in `src/jepx_market_analytics/resources/README.md`.

Do not independently calculate equinoxes, exceptional future holidays or other JEPX exclusions. Stop when a date falls outside the pinned range. Check the Cabinet Office CSV and JEPX schedules, then update both snapshots, hashes, version and tests together.

## Forecast inputs

The day-ahead and daily curve PH forecast comparisons use the same column order for weekday and annual sine and cosine terms, `is_weekend`, `is_holiday` and `is_weekend_or_holiday`. Daytime forward eligibility does not enter spot forecasts. Retain it to map future forward contract periods to eligible delivery days.

Published v1 forecasts predate this calendar and contain no holiday features. The shared calendar applies from the commit freezing the prospective evaluation for Q4 2026.
