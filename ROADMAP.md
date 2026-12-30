# Roadmap

The [IANA database](https://www.iana.org/time-zones) and
[chrono-tz](https://docs.rs/chrono-tz) are the reference for what a time zone
library covers.

## Available today

| Area | Supported | Limits |
| --- | --- | --- |
| Zones | All 597 names of release 2026f, TZif files, POSIX rules | Files with leap seconds are refused |
| UTC to local | Offset, abbreviation, daylight saving time, next change | Whole seconds |
| Local to UTC | Every match, or the first or last one | |
| Dates | Any 64-bit second, weekday, day of the year | Gregorian calendar for all years |
| Text | ISO 8601 and RFC 3339 with whole seconds | No other patterns |

## Unreleased on `main`

[Fractional times](API.md#fractional-times-unreleased-on-main) support
exact tick conversion and ordering for UTC instants and local readings.
Zone conversions keep the fraction through skipped and repeated readings.
[Fractional text](API.md#fractional-text) supports fixed widths of 3, 6
or 9 digits and whole-minute offsets. The
[bracketed name reader and writer](API.md#bracketed-zone-names)
check the offset and preserve aliases at whole or fractional seconds.
[Nullable batches](API.md#nullable-batches) reuse a zone and return either
aligned results or the first failing row.

The [Query example](docs/query.md) converts UTC seconds into local dates
for grouping. The adapter accepts dates in years 1 through 9999.

[Schedule comparison](API.md#schedule-comparison-unreleased-on-main)
reports changed candidates and selections when replaying local appointments
against two supplied zone snapshots.

[Zone catalogs](API.md#zone-catalog-unreleased-on-main) enumerate and resolve
names against one pair of tables and check their ordering and readability.

[Bounded TZif input](API.md#bounded-tzif-input-unreleased-on-main) checks
the file size and both headers before decoding newer files.

[Date patterns](API.md#date-patterns-unreleased-on-main) read and write dates
such as `26 Dec 2026` using three fields and literal separators.
[Local timestamp patterns](API.md#local-timestamp-patterns-unreleased-on-main)
add a whole-second clock for logs such as `26 Dec 2026 16:02:03`.

[`DateTime` calendar arithmetic](API.md#calendar-arithmetic-unreleased-on-main)
adds months and years and counts the days between dates.

[Previous change](API.md#previous-change-unreleased-on-main) searches
stored changes and recurring rules backward from a UTC second.
[Change reports](API.md#change-reports-unreleased-on-main) follow
`next_change` forward in pages within a UTC interval. Both searches
include December switches that occur in January, and are proved to miss no
change of a zone from a file or a name. [Recurring rules](API.md#rule)
also apply switches across New Year when selecting the offset and abbreviation.

## Next

1. A table of the versions that work together, with a program for each.

## Updates of the database

IANA publishes a few releases each year, and new versions of this library take
them in. To use a newer release yourself, run
`python3 tools/database.py update tzdata.zi` with the source of that release.
