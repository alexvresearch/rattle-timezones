# Guide

[Installation](install.md) · [API reference](../API.md) · [Roadmap](../ROADMAP.md)

[Replay a standalone sales report](sales.md) or [group the same orders with Query](query.md) across a clock change.

## Two kinds of seconds

A **UTC second** is one moment everywhere. Store and compare these. A **local
second** is what a clock shows, written as a number: the seconds from 1970-01-01
00:00:00 to that reading. Use it to show a time, or to read one that a person typed.

```rust
let tokyo = Zone::named("Asia/Tokyo").unwrap();
let local = tokyo.to_local(utc).unwrap();
let shown = DateTime::at(local).to_text();
```

The other way starts with a reading:

```rust
let typed = DateTime::parse("2026-12-26T18:30:00").unwrap();
let utc = tokyo.to_utc(typed.seconds().unwrap(), Choice::Only).unwrap();
```

## Skipped and repeated readings

When clocks go forward, some readings never appear. When they go back, some
appear twice. `Choice::Only` reports both as errors, so you can ask the person.
`Choice::Earliest` never asks: a repeated reading is the first one, and 02:30 in
a night without a 02:30 becomes 03:30. The iCalendar standard (RFC 5545) does the same.

A skipped reading moves by the change that skipped it, using the offset from
just before. `instants` gives every match if you want to decide yourself.

To keep a repeated reading apart, store its offset too. `Stamp` writes and reads
both, as in `2026-11-01T01:30:00-05:00`.

## Future years

A zone has a list of past changes, and most zones that still change have a rule for
the time after them. So `offset_at` answers for any year. For the future it
assumes that the law stays as it is. Governments do change it, so store future
meetings as a local reading and the zone's name, and convert late.

## Your own zones

`Zone::read` takes the bytes of any TZif file, such as those in
`/usr/share/zoneinfo`. On `main`, use
[`Zone::read_bounded`](../API.md#bounded-tzif-input-unreleased-on-main)
to check input size and record counts before decoding an uploaded file.
The [tests](../tests/main.rt) show the exact limits for Kathmandu.

`Rule::parse` reads the notation of the `TZ` variable:

| Part of `CET-1CEST,M3.5.0,M10.5.0/3` | Meaning |
| --- | --- |
| `CET-1` | Standard time is CET. The number counts hours **west** of Greenwich, so -1 is an hour ahead of UTC |
| `CEST` | Daylight saving time is CEST, an hour ahead of CET unless a number follows |
| `M3.5.0` | It starts in month 3, week 5 (the last one), on weekday 0 (Sunday), at 02:00 |
| `M10.5.0/3` | It ends on the last Sunday of October at 03:00 |

A day can also be `J60`, which is 1 March in every year, or `59`, which counts from
zero and is 29 February in leap years. Names with digits or signs stand
between `<` and `>`, as in `<+0545>-5:45`.

## Dates

Dates use the Gregorian calendar for all years, also before 1582. Year 0 is
1 BC. A 64-bit second reaches about 292 billion years in both directions. Years
outside 0 to 9999 are written with a sign and at least five digits.

### Monthly appointments (unreleased on `main`)

For an appointment on the 31st, calculate each date from the original reading.
In 2024, one month from January 31 lands on February 29. Another month from
there lands on March 29. Two months from January 31 lands on March 31.

In Paris, the clocks skipped 02:30 on March 31 that year. The date arithmetic
keeps 02:30. Only the call to `to_utc` needs a choice about that gap.
[`monthly.rt`](../examples/monthly.rt) shows both steps. The number of
calendar days from one date to another is independent of clock changes.
