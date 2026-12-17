# Calendar source snapshot

`cabinet-office-holidays-2023-2027.csv` is a UTF-8 subset of the Cabinet Office
official `syukujitsu.csv`, retrieved on 2026-10-12. The upstream CP932 file had
SHA-256 `cec37a743c96995cdb9cb52b685c9003634682a9b0e1a640a6b9b96881fe964a`.

- Source: <https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv>
- Description: <https://www8.cao.go.jp/chosei/shukujitsu/gaiyou.html>
- Terms: <https://www.cao.go.jp/notice/rule.html>
- Transformation: decode CP932 as UTF-8, rename the two columns, and retain
  official holiday and substitute-holiday rows dated from 2023 through 2027.

The Cabinet Office terms apply the Public Data License 1.0 unless a page states
an exception. This snapshot does not include logos or other excluded content.

## JEPX forward daytime-delivery calendar

`jepx-forward-daytime-exclusions-2023-2027.csv` normalizes the non-weekend rows
from JEPX's official annual forward-market calendars. The source table is
"先渡取引-昼間型商品受渡除外日" and distinguishes Saturdays/Sundays,
holidays or substitute holidays, and JEPX-specific "other" dates.

- Source site: <https://www.jepx.jp/>; navigate to Electricity Trading,
  Trading Overview, Annual Published Schedules, Forward Market.
- 2022 PDF SHA-256: `1b3a59d33197ce8e26cfca6a95bf3cdeb00b2767225f4c763babfd685d527c9a`
- 2023 PDF SHA-256: `6863f2e6c1b76208bb1bab8985e9df5de79d980dad6cfa6bcbb4d9ced2e13085`
- 2024 PDF SHA-256: `3b01cbbeb319b93af0cf10d1bc4774ef7deb7e0943253cea0db5d2152707c82c`
- 2025 PDF SHA-256: `b53d777b4a7fe338b138af087221ac70e2e34914d8d77c799a83cb0a58c11401`
- 2026 PDF SHA-256: `fd114b5c7d0e2e87e9bca2b721db98d6285280f7bce30bb84abea0c05f58a20c`
- Transformation: transcribe the `holiday_or_substitute` and `other` columns,
  convert Japanese fiscal-year month rows into ISO dates, retain 2023-2027,
  and derive the weekend category from the Gregorian weekday in code.

The source PDFs are not bundled. The normalized CSV records factual calendar
dates, their published category, and the annual JEPX calendar used as evidence.
The day-level master validates the JEPX holiday classification against the
Cabinet Office snapshot while preserving JEPX-specific `other` exclusions such
as year-end dates. This calendar applies to forward daytime-product delivery;
it must not be represented as a spot-market closure calendar.
