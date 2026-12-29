# API reference

Import from `timezones`. The zone methods use whole seconds in an `i64`. A UTC
second counts from 1970-01-01 00:00:00 UTC, and a local one from the same
reading on the local clock. The [guide](docs/README.md) explains both.

## Fractional times (unreleased on `main`)

`Instant` counts from the UTC epoch. `LocalTime` counts from the same
reading on a local clock, without choosing a time zone or resolving
a repeated reading. Both types have these operations.

| Call | Result |
| --- | --- |
| `new(seconds: i64, nanos: u32)` | The value or `None` if the fraction is at least 1,000,000,000. |
| `from_ticks(ticks: i64, unit: TickUnit)` | The exact time for any signed count. |
| `parts()` | The floor second and the nonnegative nanoseconds since it began, as `(i64, u32)`. |
| `to_ticks(unit: TickUnit)` | The exact count as `Result<i64, TickError>`. |
| `is_before(&other)` | Strict order within the same type, including the fraction. |

`TickUnit` has `Milliseconds`, `Microseconds` and `Nanoseconds`.
One nanosecond before the epoch has parts `(-1, 999_999_999)`.
Writing it as microseconds gives `TickError::Precision` because that would
discard a fraction. An exact count outside the signed 64-bit range gives
`TickError::Range`. Precision is checked first.

### Zone conversion

| Call | Result |
| --- | --- |
| `instant.to_local(&zone)` | `Some(LocalTime)`, or `None` on whole-second overflow. |
| `local.instants(&zone)` | A `Vec<Instant>` of all matching instants, in increasing order. Empty for a skipped reading. |
| `local.to_utc(&zone, choice)` | `Result<Instant, LocalError>` with the same [choice policies](#choice) as whole seconds. |

Offsets change on whole seconds. Each conversion uses the floor second
and keeps the nanoseconds, including when a choice moves a skipped reading
forward or backward. A repeated reading can have more than two matches.
The [event log example](examples/ticks.rt) converts nanosecond timestamps
to Tokyo time and back.

### Fractional text

Use the same `TickUnit` for reading and writing. The local form is
`YYYY-MM-DDThh:mm:ss.fff` with exactly 3 digits for milliseconds, 6
for microseconds or 9 for nanoseconds. The year has four digits. The
separator must be uppercase `T`. Seconds range from 00 to 59.

| Call | Result |
| --- | --- |
| `LocalTime::parse(text, unit)` | `Result<LocalTime, TextError>` with no offset or zone attached. |
| `local.to_text(unit)` | The local form as `Option<String>`. |
| `Instant::parse_offset(text, unit)` | `Result<(Instant, i32), TextError>` with the offset in seconds east of UTC. |
| `instant.to_offset_text(offset, unit)` | The reading at that offset and its suffix as `Option<String>`. |

An instant requires a suffix of `Z`, `+hh:mm` or `-hh:mm`, with offsets
strictly less than a day in magnitude. `-00:00` gives `TextError::Unknown`.
A wrong width, lowercase `z` or seconds in the offset gives `TextError::Form`.
An invalid date, time or numeric offset gives `TextError::Value`.

Writers return `None` for precision loss, an unsupported offset, overflow
or a local year outside 0000–9999. They verify the rendered text by
reading it back, including the numeric offset. Zero offset writes as `Z`.
The [ingestion example](examples/ingest.rt) distinguishes two events at
the same local time using their offsets. `DateTime` and `Stamp` still
use whole seconds.

### Bracketed zone names

Use an explicit offset followed by a case-sensitive name in brackets.
The offset determines the instant. Both parsers check that the named zone
has that offset at that instant, using the bundled database.

| Precision | Read as `Result<ZonedStamp, ZonedError>` | Write as `Option<String>` |
| --- | --- | --- |
| Whole seconds | `ZonedStamp::parse_seconds(text)` | `instant.to_zoned_seconds(name)` |
| [Fractional seconds](#fractional-text) | `ZonedStamp::parse(text, unit)` | `instant.to_zoned_text(name, unit)` |

The [access log](examples/access_log.rt) reads whole seconds such as
`2026-11-01T01:30:00-04:00[US/Eastern]`. Use a four-digit year,
uppercase `T`, seconds from 00 to 59 and either `Z` or a signed
`hh:mm` offset. The parser rejects any fractional part, even `.000`.
The writer requires zero nanoseconds and writes zero offset as `Z`.
Fractional parsing still requires exactly 3, 6 or 9 digits for the unit.

For example, `2026-11-01T01:30:00.250-04:00[US/Eastern]` and the same
reading with `-05:00` are both valid. Their UTC instants differ by one hour.
The result holds `utc` as an `Instant`, `local` as a `LocalTime`, `offset`
in seconds east of UTC and the original `name` (here `US/Eastern`).

| Error | Meaning |
| --- | --- |
| `ZonedError::MissingName` | Missing opening bracket, empty name or no closing bracket at the end. |
| `ZonedError::Text(error)` | The timestamp failed the selected text rules, including unknown offset `-00:00`, or the local reading is out of range. |
| `ZonedError::UnknownName` | The bundled database cannot resolve the supplied name. |
| `ZonedError::Mismatch { supplied, actual }` | The offsets disagree at the candidate instant. Both fields count seconds east of UTC. |

The parser rejects skipped times with either neighboring offset. The
[event log](examples/zoned_log.rt) shows how to flag conflicting records
and normalize accepted events to UTC.

Use `instant.to_zoned_text(name, unit)` to write a log entry from a UTC
instant. It returns `Option<String>` and takes the offset from the named
zone at that instant. For example, one nanosecond after 05:30 UTC on
1 November 2026, `US/Eastern` gives
`2026-11-01T01:30:00.000000001-04:00[US/Eastern]`. An hour later the
same clock reading carries `-05:00`.

Both writers return `None` for an unknown name, lost precision, a local
year outside 0000–9999, overflow or an offset outside the whole-minute
range. For example, Paris in 1900 was 9 minutes and 21 seconds
ahead of UTC, which a whole-minute offset cannot express. Each successful
write parses back with the same database and precision to the original instant,
the zone's local reading and offset, and the exact name supplied.
See the [log writer](examples/write_log.rt).

### Nullable batches

Resolve one `Zone` for all rows, as in the [Sydney order log](examples/batch.rt).
Input order can be arbitrary.

| Call | Result |
| --- | --- |
| `zone.to_local_batch(rows: &[Option<Instant>])` | `Result<Vec<Option<LocalTime>>, BatchError>` |
| `zone.to_utc_batch(rows: &[Option<LocalTime>], choice: Choice)` | `Result<Vec<Option<Instant>>, BatchError>` |

A successful batch has one output per input, in order. Missing inputs stay
missing. Every present value uses the corresponding scalar conversion,
including the nanoseconds. An empty input gives an empty vector.

The first failure returns `BatchError` with the zero-based `row` (including
missing rows) and the `error` as a `LocalError`. UTC to local overflow gives
`Range`. Local to UTC uses the same [choice](#choice) for every row.
No partial vector is returned.

## Zone

| Call | Result |
| --- | --- |
| `Zone::named(name)` | A built-in zone such as `Europe/Paris`, or `None`. Capitals matter. |
| `Zone::read(bytes)` | A zone from a TZif file, versions 1 to 4. |
| `Zone::from_rule(rule)` | A zone that follows a [`Rule`](#rule) at all times. |
| `Zone::fixed(offset, name)` | A zone that never changes. |
| `Zone::new(kinds, changes, rule)` | A zone from its parts. The first kind holds before every change, and the rule from the last change on. |
| `kind_at(utc)` | The [`Kind`](#kind) of time at a UTC second. |
| `offset_at(utc)` | Seconds ahead of UTC. |
| `to_local(utc)` | The local second. `None` if an `i64` can't hold it. |
| `to_utc(local, choice)` | The UTC second of a clock's reading. |
| `instants(local)` | Every UTC second of a clock's reading, from first to last. |
| `next_change(utc)` | The first change after a UTC second. It may only change the abbreviation. |
| `has_usual_rule()` | Whether the rule after the last change, if there is one, passes `Rule::is_usual`. It does for every zone from a file or a name. |
| `changes()`, `rule()`, `offsets()` | The parts of the zone, and every offset that it can have. |
| `zone_names()` | The name of every built-in zone. |
| `release()` | The release of the IANA database, such as `2026f`. |

### Zone catalog (unreleased on `main`)

Use `ZoneCatalog::bundled()` to borrow the built-in name and file tables
together. It decodes no files until you call `lookup` or `is_valid`.
The [catalog example](examples/catalog.rt) checks the tables once before
looking up user selections.

| Call | Result |
| --- | --- |
| `catalog.names()` | A `Vec<&'static str>` containing the exact lookup keys in table order, including aliases. |
| `catalog.lookup(name)` | `Option<Zone>`. Decode the file for this case-sensitive key. |
| `catalog.is_valid()` | Check that every key is nonempty, strictly increasing by UTF-8 bytes and resolves through this catalog's lookup. |
| `ZoneCatalog::checked(entries, blobs)` | `Some(ZoneCatalog)` if those checks pass, otherwise `None`. |

For a custom catalog, supply a static slice of `(&'static str, usize)`
pairs and a static slice of `&'static [u8]` TZif files. The number in each
pair is a zero-based file index. Multiple names can share a file. Only
referenced files are checked. An empty catalog is valid.

Validation runs a lookup for each key and decodes each referenced file
again for every alias. Use it at startup or in a data check. For a single
built-in name, `Zone::named` continues to decode just that zone.

### Bounded TZif input (unreleased on `main`)

`Zone::read_bounded(bytes: &[u8], limits: FileLimits)` returns
`Result<Zone, ReadError>`. Each limit is an inclusive `usize` maximum.

| Field | Applies to | Error when exceeded |
| --- | --- | --- |
| `bytes` | The whole input, including any trailing rule | `ReadError::Bytes` |
| `changes` | Transition count per block | `ReadError::Changes` |
| `kinds` | Local time type count per block | `ReadError::Kinds` |
| `names` | Abbreviation table bytes per block, including terminators | `ReadError::Names` |

The reader checks the byte limit first, then each complete header in file
order, including the compatibility block in newer files. Counts are checked
in table order before allocating zone data, even if the body is truncated.
If no limit is exceeded, the result is the same as `Zone::read`, with any
parse error wrapped in `ReadError::File`. Leap-second files remain unsupported.

The caller already owns the input. Limit how much you read from a stream
separately. Counts limit the file structures. Copied abbreviations can
share a source range, so their combined memory use may exceed `names`.

### Previous change (unreleased on `main`)

`Zone::previous_change(utc)` and `Rule::previous_change(utc)` return the
last scheduled UTC second **strictly before** `utc`, or `None` if no earlier
change fits in an `i64`. Pass the result back to walk backward, as in
[the clock audit](examples/audit.rt). A stored change counts even when only
the abbreviation changes. A scheduled switch can leave the offset unchanged.

A zone uses its rule only from the final stored change onward, or throughout
if the table is empty. For a recurring rule, the search takes the latest
eligible start or end from two years before the query's standard year
through one year after it. This covers switches in parsed rules that spill
across New Year. The search is proved to miss no change if
[`has_usual_rule()`](#zone) holds. A rule made by hand with fields that no
text can give uses the same four years and can miss more distant dates.

### Change reports (unreleased on `main`)

`Zone::change_page(start: i64, end: i64, limit: usize)` returns
`Result<(Vec<i64>, Option<i64>), PageError>`. The first field contains at
most `limit` scheduled UTC seconds in increasing order, including `start`
and excluding `end`. The second field is `None` when the report is complete.
Otherwise it is the second after the last result. Use it as the next
`start` with the same zone and `end`, as in [the shift report](examples/shifts.rt).

A zero limit gives `PageError::ZeroLimit` first. With a positive limit,
reversed bounds give `PageError::Reversed` and equal bounds give an empty
report. If `has_usual_rule()` holds, a page is proved to have every change
from its start to where the next page starts, so pages in a row have each
change of the interval once. The search follows `next_change` from just before the start. At
`i64::MIN` it first checks for an event at that second.

On `main`, forward searches include the previous standard year through
two years after the query's standard year. This catches a December switch
that falls in January. For example, `AAA0BBB,J365/25,J365/27` schedules
switches at 01:00 and 02:00 UTC on January 1. Manually built rules with
fields outside the parser's ranges can move switches beyond this window.
For that rule, `kind_at` now returns `BBB` from 01:00 up to 02:00 UTC
and `AAA` on either side of that hour.

### Schedule comparison (unreleased on `main`)

`compare_schedule(old, new, rows, choice)` returns a `Vec<ScheduleChange>`
for appointments whose interpretation changes between two snapshots.
The [shift preview](examples/reschedule.rt) compares seasonal rules with
a proposed fixed offset and replays the same schedule after rollback.

- Supply two `Option<&Zone>` values for the same name, for example zones
  read from archived and proposed TZif files. Use `None` for an absent name.
  Handle file and lookup errors separately. No snapshots are downloaded.
- Pass local clock readings as `&[i64]` in whole seconds, as for
  `Zone::instants`. Apply one explicit [choice](#choice) to both snapshots.
- Each change carries the zero-based `row`, the original `local` reading
  and `before` and `after` values of type `Option<ScheduleReading>`.
  Input order and duplicate appointments are preserved.

Each present reading contains the exact `candidates` from earliest to latest,
and `selected`, the result of `Zone::to_utc` with that choice. Each
`Candidate` holds the `utc` second and its [kind](#kind). A gap has no
exact candidates. A policy that adjusts a gap can still select an instant.
A `LocalError` stays in that row and comparison continues.

A row appears exactly when presence, candidate list or selection differs.
Comparison includes UTC second, offset, daylight flag and abbreviation,
including on unselected candidates. A removed name changes every supplied
row. A name absent on both sides changes none. To preview rollback, swap
the snapshots and use the original local readings.

### Choice

| Choice | A reading that came twice | A skipped reading |
| --- | --- | --- |
| `Only` | `LocalError::Repeated` | `LocalError::Skipped` |
| `Earliest` | The first one | Moves forward by as much as the clock did |
| `Latest` | The last one | Moves back by as much as the clock did |

`LocalError::Range` means that the second doesn't fit in an `i64`.

## Kind

`offset` is in seconds ahead of UTC, `daylight` says whether it is daylight
saving time, and `name` is the abbreviation, such as `CEST`.

## Rule

| Call | Result |
| --- | --- |
| `Rule::parse(text)` | A rule such as `EST5EDT,M3.2.0,M11.1.0`. A `RuleError` has the byte where the problem is. |
| `kind_at(utc)`, `next_change(utc)` | As for a zone. |
| `is_usual()` | Whether the dates, times and offsets are ones that `parse` can give. Then searches for changes miss none. The two offsets may be up to 30000000 seconds apart. |
| `standard`, `daylight` | Public fields: a `Kind`, and maybe a `Daylight` with its `kind`, `start` and `end`. |

`start` and `end` are each a `Switch` with a `day` and a `time` in seconds after
midnight. `Day` is `Week { month, week, weekday }`, `Julian(day)` or `Ordinal(day)`.

On `main`, `kind_at` selects the latest start or end at or before the
query. If both happen at the same instant, the start wins. This keeps
daylight time in effect for all-year rules. The search covers the two
preceding standard years, the current one and the following one.
Manually constructed switches outside the parser's ranges can fall
outside those years. With no eligible switch, the rule uses standard time.

## DateTime

| Call | Result |
| --- | --- |
| `DateTime::at(seconds)` | The date and time of any `i64`. |
| `DateTime::new(year, month, day, hour, minute, second)` | `None` if there is no such date or time. |
| `seconds()` | The seconds since 1970-01-01 00:00:00. `None` if it isn't valid or doesn't fit. |
| `weekday()` | 1 for Monday to 7 for Sunday. |
| `day_of_year()` | 1 to 366. |
| `is_valid()` | Whether there is such a date and time. |
| `DateTime::parse(text)` | Read `2026-12-26T18:30:00`. |
| `to_text()` | Write the same form. |

### Date patterns (unreleased on `main`)

Compile a date pattern once and reuse it for each row. The
[invoice example](examples/invoice_dates.rt) converts dates such as
`26 Dec 2026` to `2026-12-26` and reports invalid rows.

```rust
let input = DatePattern::compile("%d %b %Y").unwrap();
let output = DatePattern::compile("%Y-%m-%d").unwrap();
let date = input.parse("26 Dec 2026").unwrap();
assert_eq!(output.format(date).unwrap().as_str(), "2026-12-26");
```

Use exactly three directives in any order, with one literal space,
`-`, `/` or `.` between each pair. The two separators may differ.
Each field must occur once. Numeric fields use ASCII digits.

| Field | Directive | Input |
| --- | --- | --- |
| Year | `%Y` | Four digits, 0000–9999 |
| Month | `%m` or `%b` | Two digits, 01–12, or exactly Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec |
| Day | `%d` | Two digits, 01 through the last day of the month |

`DatePattern::compile(pattern)` returns `Result<DatePattern, PatternError>`.
`pattern.parse(text)` returns `Result<DateTime, PatternError>` at midnight,
without a time zone. `pattern.format(date)` returns `Option<String>` and
checks the result by parsing it back. An invalid date, a year outside
the four-digit range or a time other than midnight gives `None`.

Every error carries a zero-based byte position. Compilation checks the
pattern from left to right. Parsing checks length, literals, then year,
month and day, in that order.

| `PatternError` | Position |
| --- | --- |
| `Unsupported` | Missing or unsupported directive or separator, or first extra pattern byte |
| `Conflict` | Start of a repeated directive, including a second month in another form |
| `Length` | End of short input or first extra byte |
| `Literal` | Mismatched separator |
| `Field` | Start of a malformed numeric field or unknown month name |
| `Invalid` | Start of the out-of-range month, impossible day or invalid clock field |

### Local timestamp patterns (unreleased on `main`)

`DateTimePattern::compile(pattern)` accepts a complete
[date pattern](#date-patterns-unreleased-on-main), one space or uppercase
`T`, then exactly `%H:%M:%S`. For example, `%d %b %Y %H:%M:%S` reads
`26 Dec 2026 16:02:03`. The hour is 00–23. Minutes and seconds are
00–59. All three fields require two ASCII digits. The colons are literal.

| Call | Result |
| --- | --- |
| `DateTimePattern::compile(pattern)` | `Result<DateTimePattern, PatternError>` |
| `pattern.parse(text)` | `Result<DateTime, PatternError>` with no zone or offset |
| `pattern.format(reading)` | `Option<String>` checked by parsing the output back to the same reading |

Use uppercase `%M` for minutes. Lowercase `%m` repeats the month and
gives `Conflict` in the clock. Missing, unsupported or out-of-order
directives give `Unsupported`. Parsing checks total length, the date,
clock separators and then clock fields. Positions count bytes from
the start of the entire pattern or input, including the date.
Trailing fractions and offsets fail the length check. Formatting returns
`None` for invalid readings and years outside 0000–9999.

The [instrument log](examples/instrument_log.rt) resolves the local
reading in the site's zone with `Choice::Only`. This lets a caller
review skipped or repeated readings before exporting UTC timestamps.

### Calendar arithmetic (unreleased on `main`)

| Call | Result |
| --- | --- |
| `add_months(months: i64)` | `Result<DateTime, CalendarError>`. Move directly to the target month, keeping the time of day. If the original day doesn't exist there, use the last day of that month. |
| `add_years(years: i64)` | `Result<DateTime, CalendarError>`. The same as moving twelve months per year. February 29 becomes February 28 in a common year. |
| `days_until(end: &DateTime)` | `Result<i64, CalendarError>`. The signed number of midnights from this date to `end`, ignoring both clock times. Negative if `end` is earlier in the calendar. |

Negative amounts move backward. All three calls validate the entire reading,
including its time, and work even when `seconds()` would overflow. They apply
no zone rules. To resolve a result in a zone, check that `seconds()` returns
a local second and pass it to [`to_utc`](#choice) with the desired choice.

## Text with an offset

| Call | Result |
| --- | --- |
| `Stamp::parse(text)` | Read `2026-12-26T18:30:00-05:00` as its `utc` second and `offset`. |
| `Stamp { utc, offset }.to_text()` | Write the same form. `None` if the offset isn't a whole number of minutes. |
| `parse_offset(text)` | Read `Z`, `+05:30` or `-08:00` as seconds. |
| `offset_text(offset)` | Write the same form, or `None`. |

## Errors

| Error | Meaning |
| --- | --- |
| `CalendarError::Invalid` | An input fails `is_valid()`, even for a shift of zero. |
| `CalendarError::Range` | The target year falls outside −300,000,000,000 through 300,000,000,000 inclusive. |
| `TextError::Form` | The text doesn't have the right form. |
| `TextError::Value` | There is no such date, time or offset. |
| `TextError::Unknown` | `-00:00`, which says that the offset isn't known. |
| `TextError::Range` | The second doesn't fit in an `i64`. |
| `ZoneError::NoKind`, `UnknownKind`, `Unordered` | No kind of time, a change to a missing kind, or changes out of order. |
| `FileError::NotZone`, `Truncated` | The bytes aren't a TZif file, or end too early. |
| `FileError::LeapSeconds` | The file counts leap seconds, so its times aren't Unix times. |
| `FileError::KindCount`, `Name`, `Zone`, `Rule` | A part of the file is wrong. |
