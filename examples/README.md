# Reading local clocks across a transition

Use Unix seconds for UTC instants and signed seconds east of UTC for offsets.
For a caller-supplied table, give the initial offset and all changes in UTC
order. Its last offset continues indefinitely. A named zone checks its own
UTC coverage.

Run these examples from the repository root. The TZif examples use Python 3.
The New York examples also need a host zoneinfo file. The last example needs
a local `rattle-dataframe` checkout passed to [dataframe/run.sh](dataframe/run.sh).

```sh
./run example
./run examples/offsets.rt
./run examples/resolve.rt
./examples/tzif/run.sh
./examples/tzif/run.sh --future
./examples/tzif/run.sh --julian
./examples/dataframe/run.sh ../rattle-dataframe
```

## Repeated times

[quickstart.rt](quickstart.rt) calls [`to_local`](../src/lib.rt) across a 30-minute backward shift. From initial offset `3600`, a transition at UTC `7200` sets offset `1800`. UTC `5400` yields local `9000` with offset `3600`, and UTC `7200` yields local `9000` with offset `1800`. A backward shift repeats wall-clock seconds, so keeping only the local number loses order. Keep the offset or the UTC second beside each value.

## Recorded offsets

[offsets.rt](offsets.rt) reads `-04:00` and `-05:00` alongside the same local
second `1730595600`. The first gives UTC `1730610000` and the second gives
`1730613600`. The caller can recover both instants without loading a zone
table because each record carries its own signed offset. The example
formats that offset back to text for display. See the
[accepted fields and errors](../README.md#read-and-write-a-utc-offset).

## Inverse conversion

[resolve.rt](resolve.rt) calls [`resolve_local`](../src/lib.rt) from initial offset `3600`, moving back to `1800` at `7200` and forward to `2700` at `14400`. Local `9000` returns `[5400, 7200]` across the fold. Local `10800` returns `[9000]`. Local `16200` returns `[]` because `14399` ends at `16199` and `14400` jumps to `17100`, skipping `16200` through `17099`. The example verifies each returned UTC second with `to_local`.

## Choosing among candidates

`zone.to_utc(local, policy)` checks the whole range of possible UTC matches
using the zone’s smallest and largest offsets. A skipped reading gives
`LocalError::Gap`. When a clock repeats, `Ambiguity::Reject` gives
`LocalError::Ambiguous`. Use `Ambiguity::Earliest` or `Ambiguity::Latest`
to choose an occurrence. See [future.rt](tzif/future.rt).

`resolve_local` returns all representable UTC matches, earliest first. For multiple matches, apply an explicit caller rule such as comparing a stored offset, choosing earliest or latest intentionally, or asking the user. For `[]`, reject the skipped reading or adjust it explicitly. Invalid table order fails first, and when every match falls outside `i64` the call reports overflow.

## Named zones

[tzif/run.sh](tzif/run.sh) passes `/usr/share/zoneinfo/America/New_York` to
[the extractor](../tools/tzif.py) and compiles the generated `load_zone()`
together with [tzif/main.rt](tzif/main.rt). Provide a different path to the
same zone as the first argument if necessary. The file must cover March
and November 2024 in its explicit transitions.

The example calls `zone.resolve_local_in(local, first, last)` for two New York
readings. Each search covers one UTC day, including both endpoints. The
10 March spring change skips 02:30. On 3 November, 01:00 gives UTC
`[1730610000, 1730613600]`. Both instants convert back to local `1730595600`.
Searching only from UTC `1730613600` would return the second reading alone.
An empty result is specific to the chosen window. A request crossing the end
of explicit coverage fails with `ZoneError::OutsideRange`.

### Future dates

`./examples/tzif/run.sh --future` compiles a one-year table with
[future.rt](tzif/future.rt). These commands reproduce the example with the
host’s New York file.

```sh
mkdir -p .work
python3 tools/tzif.py /usr/share/zoneinfo/America/New_York --years 2040 2041 > .work/zone.rt
cat examples/tzif/future.rt >> .work/zone.rt
./run .work/zone.rt
```

```text
UTC 2235618000 has offset -14400
UTC 2235621600 has offset -18000
```

The example rejects a skipped 02:30 on 11 March and selects each occurrence
of 01:00 on 4 November 2040 under the file’s rules. The generated zone covers
UTC seconds `[2208988800, 2240611200)`. At local 19:00 on 31 December,
subtracting the standard offset gives the first second of the next UTC year.
`to_utc` reports `LocalError::Lookup(ZoneError::OutsideRange)` because that
second is outside the table.

`--years FIRST END` accepts `2 <= FIRST < END <= 9999`. Each boundary is
1 January at midnight UTC. Python callers can use `read_years(data, first_year,
end_year)` to get `offsets`, `changes`, `start` and `end` directly. The
extractor uses explicit records first, then the footer if the requested range
extends beyond them. It checks that the footer offset agrees with the final
explicit record. A transition-free file with a nonempty footer uses that rule
throughout the requested years. The offset list begins with the offset at
`start`. It also retains the smallest and largest offsets from the TZif types
and expanded rules. These may have no change inside the requested years.
They let `to_utc` detect a possible match across either cut.

- Fixed rules support signed offsets such as `<+0545>-5:45`. POSIX counts
  seconds west of UTC. The generated offsets count east.
- Recurring rules require two dates, each with an optional `/time`. You can
  mix [Julian days](#julian-days) with `Mmonth.week.weekday` dates. In
  `EST5EDT,M3.2.0,M11.1.0`, Sunday is 0. Week 5 means the last occurrence.
  The extractor computes each UTC instant from the wall clock and the offset
  in effect just before the change. It includes neighboring years for changes
  that cross New Year in UTC. The default clock is 02:00. TZif v3 permits
  signed switch times through 167:59:59 in magnitude.
- The tool rejects missing rules after explicit transitions, invalid dates,
  implicit daylight saving schedules, coincident or nonalternating switches,
  equal standard and daylight offsets, and offsets of 24 hours or more in
  magnitude. Recurring rules require a final explicit transition in year 2
  or later if there is one. The output also respects the limits below.

### Julian days

Run `./examples/tzif/run.sh --julian` to generate a [small TZif file](tzif/julian.py)
with the rule `STD0DST,59/0,J61/1`. The [Rattle example](tzif/julian.rt) checks
both sides of each switch and resolves the repeated midnight on March 2.

| Year | Day `59` skips midnight | Day `J61` repeats midnight |
| --- | --- | --- |
| 2039 | March 1 | March 2 |
| 2040 | February 29 | March 2 |

The [two Julian forms](https://man7.org/linux/man-pages/man3/tzset.3.html)
use one to three decimal digits. `J1` is January 1 and `J365` is December 31.
This form skips leap day, so `J60` always means March 1. Bare numbers count
from `0` on January 1 and include leap day. Day `365` falls on December 31
in a leap year and on the following January 1 in a common year. Out-of-range
days such as `J0` and `366` give `Unsupported` when the footer is needed.

### File limits and tests

The extractor follows [RFC 9636, Section 3](https://www.rfc-editor.org/rfc/rfc9636.html#section-3).
It checks both header sizes and counts, skips the old 32-bit block, and
decodes the 64-bit transition times, type indices and signed offsets. It
checks the type records, designations, indicator arrays and footer framing.
The older block’s contents are outside this check. Without `--years`, files
with transitions use only the explicit intervals, regardless of the footer
rule. A file with no transitions and an empty footer uses type zero everywhere.
A transition-free file with `UTC0` or `GMT0` also works if its only type has
the matching name, zero offset and no daylight saving.

- `Truncated` indicates an incomplete header, block or footer.
- `Malformed` covers invalid counts, references, order, flags, framing or
  disagreement at the start of a requested footer extension.
- `Unsupported` covers versions outside v2 and v3, leap seconds, unspecified
  `-00` types, and footer rules outside the selected mode. The extractor
  accepts at most 1 MiB per file, 256 types and 4,096 transitions per block.

Run `./run test` for the Rattle tests and
`python3 -B -m unittest discover -s tests -p test_tzif.py` with Python 3.9+
for the parser. Synthetic fixtures include a cut at every byte boundary
and two changes two seconds apart. Host checks load the same bytes through
`zoneinfo.ZoneInfo.from_file` and compare offsets on both sides of changes
between 2036 and 2051, including Lord Howe Island and the Chatham Islands.
Missing host files are skipped.

## Timestamp columns

[dataframe/main.rt](dataframe/main.rt) applies Lord Howe Island’s April and October 2024 changes to five timestamp values. The initial offset is 39,600 seconds east of UTC. The two transitions cover the example dates only.

| UTC second | Local second | Change |
| --- | --- | --- |
| 1712415599 | 1712455199 | Last second before the clocks move back |
| 1712415600 | 1712453400 | Thirty minutes repeat |
| Missing | Missing | Preserve the null |
| 1728142199 | 1728179999 | Last second before the clocks advance |
| 1728142200 | 1728181800 | Thirty minutes skipped |

Keep the UTC column to sort events chronologically. Use the local column to display readings and group them by wall-clock time.
