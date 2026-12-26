<p align="center"><img src="assets/offset.svg" width="90" alt=""></p>
<h1 align="center">Time zones for Rattle</h1>

<p align="center">
  <a href="#try-it">Quick start</a> ·
  <a href="#convert-a-timestamp-column">DataFrame</a> ·
  <a href="#reading-the-table">Offsets</a> ·
  <a href="#use-from-another-project">Install</a> ·
  <a href="LICENSE">Apache 2.0</a>
</p>

Convert UTC Unix seconds to wall-clock seconds using a table of offset changes.
Keep the offset beside each local value so two events in a repeated hour stay
distinguishable. The caller supplies the rules and their date range. The library
doesn't read zone files, fetch data or guess future changes.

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

Both `offset_at(utc, initial, transitions)` and `to_local(utc, initial, transitions)`
take UTC seconds as an `i64`, an initial offset as an `i32` and a borrowed slice
of `Transition` values. Offsets count signed seconds east of UTC.

- A change's `offset` applies from its `at` second up to the next change.
  The last offset continues indefinitely. An empty table uses `initial` everywhere.
- `offset_at` returns that offset. `to_local` returns `LocalTime { seconds, offset }`
  with the offset added to the UTC second. Keep the original UTC instants for sorting.
- Both functions check the whole table for strictly increasing UTC starts.
  Duplicates or reversals give `Error::Unordered`, even after the requested second.
  A valid table whose sum falls outside `i64` gives `Error::Overflow` from `to_local`.
- Each call takes linear time and constant extra space.

The Bazel target is `//:timezones`. Run `./run test` for runtime checks and
`./run prove` for the [AnTT contracts](specs/Lib.antt). The runner uses a
pinned x86-64 Linux toolchain. On x86-64 Linux you can also set `RATTLE_SOURCE`
to a bootstrapped Rattle checkout.

[Apache License 2.0](LICENSE)

## Next steps

Resolve a local clock reading back to zero, one or two UTC instants. Cover gaps, repeated times and non-hour changes before loading named zones.
