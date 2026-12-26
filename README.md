<p align="center"><img src="assets/offset.svg" width="90" alt=""></p>
<h1 align="center">Time zones for Rattle</h1>

<p align="center">
  <a href="#try-it">Quick start</a> ·
  <a href="examples/README.md">Examples</a> ·
  <a href="#resolve-a-local-time">Local to UTC</a> ·
  <a href="#convert-a-timestamp-column">DataFrame</a> ·
  <a href="#reading-the-table">Offsets</a> ·
  <a href="#use-from-another-project">Install</a> ·
  <a href="LICENSE">Apache 2.0</a>
</p>

Convert UTC Unix seconds to wall-clock seconds or find every UTC instant that
matches a local reading. The caller supplies the offset changes and their date
range. The library doesn't read zone files, fetch data or guess future changes.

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

All three functions take seconds as an `i64`, an initial offset as an `i32` and
a borrowed slice of `Transition` values. Pass a local reading to `resolve_local`
and a UTC instant to `offset_at` and `to_local`. Offsets count signed seconds
east of UTC.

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

## Next steps

Load transition tables for named zones.
