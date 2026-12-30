# Changelog

## Unreleased on `main`

The tests and examples of 0.1.1 build and pass unchanged.

- The [README](README.md) lists the zones whose `daylight` flag differs from the main
  IANA form, and a test compares both forms.

- A [standalone example](docs/sales.md) compares a local sales report
  byte for byte with the SQL version.

- A [sales report](docs/query.md) groups orders by local date with Query.
  The optional adapter preserves nulls and reports the first failed row.

- [database.py](tools/database.py) builds the zone tables from the IANA
  source, twice, and compares the bytes. A [record](tools/database.txt) has
  the SHA-256 of the source and of the tables. The tables didn't change.

- `next_change`, `previous_change` and `change_page` are proved to miss no
  change, for every zone read from a file or found by name and every rule
  that `Rule::parse` gives. `Rule::is_usual` and `Zone::has_usual_rule`
  check a rule made by hand for the same promise.

- `DateTimePattern` reads and writes local timestamps with a date pattern
  and a 24-hour clock, reporting byte positions for invalid fields.

- `ZoneCatalog` lists and resolves names from one catalog. Validate the
  bundled tables or load checked static TZif tables with aliases. The
  bundled names are proved to be unique and to find their own entries.

- `ZonedStamp::parse_seconds` and `Instant::to_zoned_seconds` read and
  write bracketed zone names at whole seconds without rounding.

- `compare_schedule` reports affected appointments in input order across
  two zone snapshots, including changed metadata and missing names.

- `DatePattern` reads and writes dates with fixed-width numbers, abbreviated
  English months and literal separators. Errors include byte positions.

- `Instant::to_zoned_text` writes the local reading, offset and bracketed
  zone name when all three can be represented exactly.

- `ZonedStamp::parse` checks a fractional timestamp's offset against its
  bracketed zone name and keeps the supplied spelling, including aliases.

- Read and write fractional local times and timestamps with offsets at
  millisecond, microsecond or nanosecond precision. Writers reject rounding.

- `Zone::to_local_batch` and `Zone::to_utc_batch` convert nullable
  timestamp slices and identify the first row that fails.

- `Instant::to_local`, `LocalTime::instants` and `LocalTime::to_utc`
  preserve nanoseconds across clock changes and all three resolution choices.

- `Instant` and `LocalTime` preserve fractional seconds and convert exact
  counts of milliseconds, microseconds or nanoseconds. `TickError`
  distinguishes lost precision from overflow.

- `Zone::read_bounded` checks file size, transition and type counts, and
  abbreviation table sizes before decoding TZif data.

- `kind_at` and local time conversions now follow recurring switches
  that cross New Year in either direction.

- `Rule::next_change`, `Zone::next_change` and change reports now include
  switches from the previous December that occur in January.

- `Zone::change_page` returns scheduled UTC seconds in a half-open interval
  with a page size and an optional starting second for the next page.

- `Zone::previous_change` and `Rule::previous_change` find the last scheduled
  change strictly before a UTC second, including changes of abbreviation.

- Reserve one place for the common case in [local time lookups](benches/workload-instants.md).
  A repeated reading can still return several matching instants.

- `DateTime::add_months` and `add_years` keep the time of day and clamp to the
  last day of the target month when needed. `days_until` counts calendar days.
  `CalendarError` distinguishes invalid input from an out-of-range result.
  A date moved this way is proved to be a real one.

## 0.1.1

- Every function is now proved to end. The documentation of 0.1.0 already said
  so, but its proofs only covered panics. The code is the same.

## 0.1.0

The first release.

- Every zone of the IANA database, release 2026f, by name.
- UTC to local time with the offset and abbreviation, and local time to UTC
  with a choice for skipped and repeated readings.
- Zones from TZif files and from rules such as `EST5EDT,M3.2.0,M11.1.0`.
- Dates and times for any 64-bit second, and ISO 8601 text.
- Every function has a proved contract.

This replaces the earlier functions on `main`, such as `transition_table` and
`resolve_local`. The Python tool that turned zone files into code is gone, since
`Zone::read` reads them.
