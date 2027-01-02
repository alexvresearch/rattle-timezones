<p align="center"><img src="assets/offset.svg" width="90" alt=""></p>
<h1 align="center">Time zones for Rattle</h1>
<p align="center">Every named time zone, with a proof that no hour gets lost.</p>
<p align="center">
  <a href="https://github.com/alexvresearch/rattle-timezones/releases/latest"><img src="https://img.shields.io/github/v/release/alexvresearch/rattle-timezones" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/alexvresearch/rattle-timezones" alt="Apache License 2.0"></a>
</p>
<p align="center">
  <strong><a href="#quick-start">Quick start</a></strong> ·
  <a href="docs/README.md">Guide</a> ·
  <a href="API.md">API reference</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#contributing">Get help</a>
</p>

**rattle-timezones** converts between UTC and the clocks of any place, in
[Rattle](https://github.com/anthropics/rattle).

- **597 zones built in**, from release 2026f of the [IANA database](https://www.iana.org/time-zones)
- **Skipped and repeated hours**: find every match, or choose what should happen
- **Future years**, from the daylight saving rules in the database
- **Dates and times** for any 64-bit second, with weekdays
- **Text** such as `2026-11-01T01:30:00-05:00`, in both directions
- **Your own zones**, from a TZif file or a rule such as `EST5EDT,M3.2.0,M11.1.0`

Every function has a [proved contract](CONTRIBUTING.md#proof-coverage). For a
reading on a clock, `instants` returns each second at which that clock shows
it and no other, for any zone and any reading.

The built-in zones use IANA 2026f in rearguard form, compiled with
`zic -b fat`. That choice affects the `daylight` flag in some zones.
For example, in `Europe/Dublin` the bundled data marks summer as daylight
time. The main IANA form marks winter instead, since Irish law calls summer
time the standard. `Africa/Casablanca` and `Africa/El_Aaiun` differ the same way,
and so do some past years of `Africa/Windhoek`, `Europe/Prague` and
`Europe/Bratislava`. If you need the main form's flags, read its TZif files with
[`Zone::read`](API.md#zone). [This test](tests/forms.rt) checks that both forms
give the same offsets and abbreviations in Dublin, Windhoek and Casablanca.
The [Python comparison](tools/against_python.py) checks offsets, abbreviations
and conversions in both directions. All 372,080 checks agree. It does
not compare the daylight flag. The tables can be [built again](CONTRIBUTING.md#a-new-release-of-the-database)
from the IANA source, with the same bytes.

[Version 0.2.0](CHANGELOG.md) includes the features marked as available on main.

## Quick start

You need Docker with Linux x86-64 and AVX2. On Apple silicon it runs under
translation. You can also [use a compiler that you built](docs/install.md#use-a-compiler-that-you-built).

```sh
git clone --branch v0.2.0 https://github.com/alexvresearch/rattle-timezones.git
cd rattle-timezones
./run
```

The [example](examples/quickstart.rt) looks at a clock in Paris, and at a time
that this clock never showed.

```rust
use timezones::{Choice, DateTime, Zone};

fn main() {
    let paris = Zone::named("Europe/Paris").unwrap();

    // A UTC second to what a clock in Paris shows.
    let utc = 1782907200;
    let kind = paris.kind_at(utc);
    let local = DateTime::at(paris.to_local(utc).unwrap());
    println!("{} {}", local.to_text(), kind.name);

    // The clocks went from 02:00 to 03:00 on 29 March 2026, so nobody saw 02:30.
    let skipped = DateTime::new(2026, 3, 29, 2, 30, 0).unwrap().seconds().unwrap();
    println!("{:?}", paris.to_utc(skipped, Choice::Only));
    let moved = paris.to_utc(skipped, Choice::Earliest).unwrap();
    println!("{}", DateTime::at(paris.to_local(moved).unwrap()).to_text());
}
```

```text
2026-07-01T14:00:00 CEST
Err(Skipped)
2026-03-29T03:30:00
```

[Add the library to a project](docs/install.md#import-the-bazel-library)

## Examples

| Program | What it shows |
| --- | --- |
| [catalog.rt](examples/catalog.rt) | Validate the bundled names and look up user selections (`main`) |
| [access_log.rt](examples/access_log.rt) | Read whole-second access records, keep the site name and export UTC (`main`) |
| [write_log.rt](examples/write_log.rt) | Write UTC nanosecond events in a named zone during a repeated hour (`main`) |
| [zoned_log.rt](examples/zoned_log.rt) | Check bracketed zone names and flag stale offsets in an event log (`main`) |
| [instrument_log.rt](examples/instrument_log.rt) | Parse local instrument timestamps and flag ambiguous readings before UTC export (`main`) |
| [invoice_dates.rt](examples/invoice_dates.rt) | Normalize invoice dates such as `26 Dec 2026` and flag invalid rows (`main`) |
| [ingest.rt](examples/ingest.rt) | Normalize microsecond timestamps with different offsets to UTC (`main`) |
| [batch.rt](examples/batch.rt) | Convert a nullable Sydney order log across a clock change (`main`) |
| [ticks.rt](examples/ticks.rt) | Convert nanosecond logs to Tokyo time and back (`main`) |
| [monthly.rt](examples/monthly.rt) | Monthly appointments across a short month and a clock change |
| [meeting.rt](examples/meeting.rt) | One meeting on the clocks of four cities |
| [repeated.rt](examples/repeated.rt) | A time that came twice, and how its offset tells which one |
| [shifts.rt](examples/shifts.rt) | Page through two years of Sydney clock changes (`main`) |
| [reschedule.rt](examples/reschedule.rt) | Preview changed shifts under new zone rules and replay rollback (`main`) |
| [audit.rt](examples/audit.rt) | Trace the last two clock changes before a report (`main`) |
| [rules.rt](examples/rules.rt) | A zone from a rule, and its next changes |
| [Standalone sales report](docs/sales.md) | Run a report with Time Zones alone and compare it to the same report in SQL (`main`) |
| [Sales by local date](docs/query.md) | Group orders with [Query](https://github.com/alexvresearch/rattle-query) across skipped and repeated hours (`main`) |
| [dataframe](examples/dataframe/main.rt) | A column of a [DataFrame](https://github.com/alexvresearch/rattle-dataframe) in local time |

Run one with `./run examples/meeting.rt`. For the DataFrame example use
`examples/dataframe/run.sh ../rattle-dataframe`. The [Query guide](docs/query.md)
shows how to run the report and check the adapter proof.

## Benchmarks

One million calls, times in **milliseconds** on one core. Lower is faster.

| Task | Rattle | Python `zoneinfo` |
| --- | ---: | ---: |
| Offsets in New York, 1970 to 2006 | 22 | 494 |
| Offsets in New York, 2008 to 2039 | 31 | 515 |
| Offsets in Kolkata | 3.5 | 477 |
| Local time to UTC in New York | 98 | 1155 |
| Seconds to dates | 24 | 277 |

Python's part is written in C, but it also makes an object for each value.
These are the best of five runs with Python 3.12 in Linux x86-64 Docker under
Rosetta on an Apple M4 Pro. [How to run them](benches/README.md)

## Documentation

[Guide](docs/README.md) · [API reference](API.md) · [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md)

## Contributing

[Report a bug](https://github.com/alexvresearch/rattle-timezones/issues) or read the
[contribution guide](CONTRIBUTING.md) for local tests and proof checks.

## License

Copyright 2026 [alexvresearch](https://github.com/alexvresearch). Licensed under the
[Apache License 2.0](LICENSE). The IANA database is in the public domain.
