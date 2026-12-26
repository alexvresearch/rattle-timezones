<p align="center"><img src="assets/offset.svg" width="90" alt=""></p>
<h1 align="center">Time zones for Rattle</h1>

<p align="center">
  <a href="#try-it">Quick start</a> ·
  <a href="examples/README.md">Examples</a> ·
  <a href="#read-and-write-a-utc-offset">UTC offsets</a> ·
  <a href="#read-a-named-zone">Named zones</a> ·
  <a href="#choose-one-utc-instant">Local to UTC</a> ·
  <a href="#resolve-a-local-time">All matches</a> ·
  <a href="#convert-a-timestamp-column">DataFrame</a> ·
  <a href="#reading-the-table">Tables</a> ·
  <a href="#use-from-another-project">Install</a> ·
  <a href="LICENSE">Apache 2.0</a>
</p>

Convert UTC Unix seconds to wall-clock seconds, choose a UTC instant for a
local reading or find every match. Supply an offset table or extract changes
from a local zoneinfo file, including future years covered by its rules.
The library ships no zone data and fetches none.

## Try it

Run `./run example` with Docker. The [example](examples/quickstart.rt) uses a
half-hour change to show why a local timestamp alone can lose information.

```rust
use timezones::{Transition, to_local};

fn main() {
    // Moving the clock back half an hour repeats a local time.
    let changes = [Transition { at: 7200, offset: 1800 }];
    let earlier = to_local(5400, 3600, &changes).unwrap();
    let later = to_local(7200, 3600, &changes).unwrap();
    println!("{} with offset {}", earlier.seconds, earlier.offset);
    println!("{} with offset {}", later.seconds, later.offset);
}
```

```text
9000 with offset 3600
9000 with offset 1800
```

## Read and write a UTC offset

On `main`, use `parse_offset` when a local reading includes its UTC offset.
Run [`./run examples/offsets.rt`](examples/offsets.rt) to recover both UTC
instants for a repeated local reading.

```rust
use timezones::{LocalTime, format_offset, parse_offset};

fn main() {
    // The same local 01:00 occurred twice in New York on 3 November 2024.
    for field in ["-04:00", "-05:00"] {
        let reading = LocalTime { seconds: 1730595600, offset: parse_offset(field).unwrap() };
        let utc = reading.to_utc().unwrap();
        let offset = format_offset(reading.offset).unwrap();
        println!("01:00{} maps to UTC {}", offset, utc);
    }
}
```

```text
01:00-04:00 maps to UTC 1730610000
01:00-05:00 maps to UTC 1730613600
```

- `parse_offset(&str) -> Result<i32, OffsetError>` reads one complete ASCII
  field (`Z`, `+HH:MM` or `-HH:MM`) and gives seconds east of UTC.
  A missing sign on a numeric field, whitespace, lowercase `z` or extra text
  gives `OffsetError::Syntax`. After checking syntax, the parser requires
  hours 00–23 and minutes 00–59. Larger values give `OffsetError::OutOfRange`.
  `Z` and `+00:00` mean UTC. `-00:00` gives `OffsetError::Unknown`.
- `format_offset(i32) -> Result<String, OffsetError>` writes `Z` for zero
  and a signed field otherwise. A magnitude of 86,400 seconds or more gives
  `OffsetError::OutOfRange`. Smaller offsets with leftover seconds give
  `OffsetError::Subminute`.
- `LocalTime::to_utc(self) -> Result<i64, Error>` subtracts the recorded
  offset from the wall-clock second and returns `Error::Overflow` if the
  result falls outside `i64`. It trusts the supplied offset, including
  second-precision offsets from a table. To check a reading against named
  zone rules, use [a zone lookup](#choose-one-utc-instant).

The [AnTT proofs](proofs/Lib.antt) show that parsing a formatted offset
recovers its original seconds and that keeping the offset lets a successful
local conversion recover the original UTC instant.

## Read a named zone

On `main`, run `./examples/tzif/run.sh` with Python 3 and Docker. The
[example](examples/tzif/main.rt) reads New York’s time changes from the host.
Local clocks skipped 02:30 on 10 March 2024 and showed 01:00 twice on
3 November 2024.

```text
March 10 02:30 maps to UTC []
November 3 01:00 maps to UTC [1730610000, 1730613600]
UTC 1730610000 has offset -14400
UTC 1730613600 has offset -18000
```

The [host tool](tools/tzif.py) reads TZif v2 or v3 and writes a Rattle
`load_zone()` function. To use a different zone, run
`python3 tools/tzif.py /usr/share/zoneinfo/Europe/Paris` and include its output
in your program. Regenerate it when the host data changes. See the
[format limits and tests](examples/README.md#named-zones).

`transition_table(offsets, changes)` checks 1 to 256 signed offsets and a
strictly increasing slice of `TypeChange { at, index }` records. Each index
selects a zero-based type. `ZoneError` distinguishes `TypeCount`, `InvalidOffset`
(the reserved `i32::MIN`), `Unordered` and `TypeIndex`. The resulting `Zone`
provides two UTC lookups, `zone.offset_at(utc)` and `zone.to_local(utc)`.

- Type zero covers seconds before the first change. Each later type applies
  from its change until the next one.
- `zone.start_inclusive()` returns `None` for this constructor.
  `zone.end_exclusive()` returns the last transition time as `Some(last)`.
  From that instant onward both lookups return `ZoneError::OutsideRange`
  because they do not evaluate footer rules. An empty change list describes
  a fixed zone with no end (`None`), so pass it only when type zero applies
  everywhere.
- `to_local` returns `ZoneError::Overflow` if adding the offset exceeds `i64`.
  `offset_at` can still return the offset at that instant.

### Check for zone data updates

On `main`, keep the generated function in its own file. Run the first command
to generate it and repeat the second after updating local zone data.

```sh
python3 tools/tzif.py /usr/share/zoneinfo/Europe/Paris --provenance > paris.rt
python3 tools/tzif.py /usr/share/zoneinfo/Europe/Paris --provenance --check paris.rt
```

`--provenance` adds a comment with the SHA-256 of the entire TZif file and
the extraction mode, so even a change that leaves the table intact shows up.
For a limited range, pass the same `--years FIRST END` to both commands.
`--check` leaves the file untouched and exits 0 for a byte match, 1 for a
difference or 2 for invalid input or an I/O error. On 1, regenerate and
review the diff. Omit `--provenance` from both commands to compare just
the generated function and imports.

### Generate future years

On `main`, run `./examples/tzif/run.sh --future` to look up both occurrences
of local 01:00 on 4 November 2040 under New York’s current rules. To generate
the same table for your own program, use

```sh
python3 tools/tzif.py /usr/share/zoneinfo/America/New_York --years 2040 2041 > zone.rt
```

Append your code to `zone.rt` and call `load_zone().unwrap()` as in
[future.rt](examples/tzif/future.rt). The first year is included and the
second is excluded. Both boundaries are midnight on 1 January **UTC**.
The extractor combines explicit changes with a fixed offset or two recurring
rules from the same file. Each date can use `Mmonth.week.weekday`, `J1` through
`J365` (skip leap day) or `0` through `365` (count leap day). Run
[`./examples/tzif/run.sh --julian`](examples/README.md#julian-days) to see how
February 29 changes a switch date. The extractor rejects unsupported rules
when the requested years depend on them. Future offsets are projections.
Regenerate the table after updating your host’s zone data.

Use `J` rules for fixed calendar dates. `J59` always means February 28.
Bare `59` means February 29 in leap years and March 1 otherwise. Bare `365`
means December 31 in leap years and the following January 1 otherwise.
Other TZif readers can disagree on these dates. Check the generated
transitions if you need to match a particular reader.

The generated function calls `bounded_transition_table(offsets, changes, start, end)`.
This checks `start < end` first, then validates the same records as
`transition_table`. Callers supplying their own tables must include every
change needed for that UTC interval. Type zero applies before the first
change and the final offset continues up to `end`. Even with no changes,
`zone.start_inclusive()` is `Some(start)` and `zone.end_exclusive()` is
`Some(end)`. A query outside this interval returns `ZoneError::OutsideRange`.

### Choose one UTC instant

On `main`, `zone.to_utc(local, policy)` returns a `Result<i64, LocalError>`.
Use `Ambiguity::Reject` when a repeated reading needs a decision. The
[New York table](examples/tzif/main.rt) gives two matches for local 01:00
on 3 November 2024 and none for 02:30 on 10 March.

```rust
use timezones::{Ambiguity, LocalError};

fn main() {
    let zone = load_zone().unwrap();
    let local = 1730595600;
    assert_eq!(zone.to_utc(local, Ambiguity::Reject), Err(LocalError::Ambiguous));
    assert_eq!(zone.to_utc(local, Ambiguity::Earliest), Ok(1730610000));
    assert_eq!(zone.to_utc(local, Ambiguity::Latest), Ok(1730613600));
    assert_eq!(zone.to_utc(1710037800, Ambiguity::Reject), Err(LocalError::Gap));
}
```

All three policies return the same instant for a unique reading and
`LocalError::Gap` for a skipped one. `Earliest` and `Latest` select the first
and last representable matches, even if there are more than two.

The zone searches from `local - largest_offset` through
`local - smallest_offset`, inclusive. It clips only at the limits of `i64`.
If either endpoint lies outside UTC coverage, the call returns
`LocalError::Lookup(ZoneError::OutsideRange)` even when one match is visible.
Generate a wider range of years to check the missing side. If all matches
overflow in a covered search, the error is `LocalError::Lookup(ZoneError::Overflow)`.

The guarantee covers the offsets you supply. Include the full range of possible
offsets, including those across a coverage boundary. An offset can affect the
search bounds even when no transition selects it. The `--years` extractor
keeps the extrema from the file’s types and any rules it expands. Run
`./examples/tzif/run.sh --future` for a [working example](examples/tzif/future.rt).

### Search a named zone by local time

`zone.resolve_local_in(local, first, last)` returns a
`Result<Vec<i64>, ZoneError>`. Pass a wall-clock second and an **inclusive UTC
window**. For example, search the UTC day of 3 November 2024 for local 01:00.

```rust
let zone = load_zone().unwrap();
let matches = zone.resolve_local_in(1730595600, 1730592000, 1730678399).unwrap();
assert_eq!(matches, vec![1730610000, 1730613600]);
```

- The result contains every matching UTC second in that window, earliest first.
  A narrower window can omit part of a fold. An empty vector means there is no
  match in the window. Check that the window covers all plausible offsets
  before treating an empty result as a skipped time.
- A reversed window or a window crossing either coverage bound returns
  `ZoneError::OutsideRange`, even if a match lies inside coverage.
- For an unbounded fixed zone, use `i64::MIN` and `i64::MAX` to search all UTC seconds.
  If a window includes an integer limit and a match lies beyond that limit,
  the call returns `ZoneError::Overflow` when no match fits the window.

AnTT covers the Rattle constructors and lookups. Separate Python tests cover
the byte decoder and footer calculations. They check Julian rules against
calendar dates and compare selected host zones with Python’s `zoneinfo`.

## Resolve a local time

On `main`, run `./run examples/resolve.rt` to try the [inverse conversion](examples/resolve.rt).
The clock moves back 30 minutes, then forward 15 minutes.

```rust
use timezones::{Transition, resolve_local};

fn main() {
    let changes = [
        Transition { at: 7200, offset: 1800 },
        Transition { at: 14400, offset: 2700 },
    ];
    for local in [9000, 10800, 16200] {
        let instants = resolve_local(local, 3600, &changes).unwrap();
        println!("local {} maps to UTC {:?}", local, instants);
    }
}
```

```text
local 9000 maps to UTC [5400, 7200]
local 10800 maps to UTC [9000]
local 16200 maps to UTC []
```

`resolve_local(local, initial, transitions)` returns a `Result<Vec<i64>, Error>`.
An empty vector means the clock skipped that reading. A repeated reading gives
all matching UTC seconds in increasing order. Several backward changes close
together can produce more than two matches.

Only representable UTC seconds are returned. If every matching instant falls
outside `i64`, the result is `Error::Overflow`. A change can skip a reading even
at the limits of `i64`, so an overflowing subtraction alone doesn't imply an error.

## Convert a timestamp column

The [DataFrame example](examples/dataframe/main.rt) uses the offset
changes on Lord Howe Island in April and October 2024. The first moves
clocks back 30 minutes and the second moves them forward 30 minutes.
The example preserves a missing timestamp between those events.

```sh
./examples/dataframe/run.sh ../rattle-dataframe
```

Supply a local [DataFrame checkout](https://github.com/alexvresearch/rattle-dataframe/tree/c164179bcbc6dc7d1c728339dd7c07ad260cbd65).
The example uses Unix seconds. Convert other units before calling
`to_local`. Its two transitions cover the example dates only.

## Use from another project

Add a local module next to your existing Rattle dependency, then add
`@rattle_timezones//:timezones` to the consuming target.

```python
bazel_dep(name = "rattle_timezones")
local_path_override(module_name = "rattle_timezones", path = "../rattle-timezones")
```

## Reading the table

For a caller-supplied table, pass seconds as an `i64`, an initial offset as
an `i32` and a borrowed slice of `Transition` values. Pass a local reading to
`resolve_local` and a UTC instant to `offset_at` and `to_local`. Offsets
count signed seconds east of UTC.

- A change's `offset` applies from its `at` second up to the next change.
  The last offset continues indefinitely. An empty table uses `initial` everywhere.
- `offset_at` returns that offset. `to_local` returns `LocalTime { seconds, offset }`
  with the offset added to the UTC second. Keep the original UTC instants for sorting.
- Each function checks the whole table for strictly increasing UTC starts.
  Duplicates or reversals give `Error::Unordered`, even after the requested second.
  This error takes precedence over overflow. On a valid table, `to_local`
  returns `Error::Overflow` if the sum falls outside `i64`.
- Each call takes linear time in the number of changes and constant extra
  space apart from the vector returned by `resolve_local`.

The Bazel target is `//:timezones`. Run `./run test` for runtime checks and
`./run prove` for the [AnTT contracts](specs/Lib.antt). The runner uses a
pinned x86-64 Linux toolchain. On x86-64 Linux you can also set `RATTLE_SOURCE`
to a bootstrapped Rattle checkout.

[Apache License 2.0](LICENSE)
