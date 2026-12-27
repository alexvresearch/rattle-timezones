# A year of remote support shifts

[Latest comparison · Reserving space for a single matching instant](workload-instants.md)

A London desk needs a dispatch time for each half-hour service slot at
eight sites. The sites span North America, Europe, Asia and Oceania.
Their local schedules run at 15 and 45 minutes past each hour of 2024,
including weekends. That gives 8 × 366 × 48 = 140,544 requested slots.
Lord Howe's half-hour change exercises a single missing or repeated slot.

For each site in input order, walk its local slots in calendar order.
Skip nonexistent times and dispatch twice for a repeated reading, earlier
instant first. Each resulting row holds the original zero-based slot ID
across all sites, Unix second and London date and time. UTC distinguishes
events even when the London clock itself repeats.

- [Rattle](workload.rt) uses `Zone::instants`, `Zone::to_local` and
  `DateTime::at`.
- [Python](workload.py) uses the standard library's `datetime` and
  `zoneinfo` because they support named zones and ambiguous local
  times without third-party dependencies. It compares timestamps with `fold=0` and `fold=1`.
  Equal timestamps mean one event, increasing timestamps mean two and
  decreasing timestamps indicate a gap. Each dispatch uses
  `datetime.fromtimestamp` for the London reading.

Both read identical TZif files from the benchmark machine's
`/usr/share/zoneinfo`. The driver records the database release. With 2026f
there are 13 skipped and 13 repeated slots, giving 140,544 dispatches.
The checker compares every row in order, exactly to the second.

The unit is elapsed nanoseconds per full calendar, including construction
of the result collection. Both sides warm up once. Zone loading, local
slot generation, text formatting, output and checking are outside the
timer. The comparison includes Python iteration and datetime object costs.
It measures scheduling with loaded rules and excludes chronological
merging, staffing decisions and delivery of notifications.

## Local measurements

| Implementation | Median (ms) | Min–max (ms) |
| --- | ---: | ---: |
| Rattle | 7.686 | 7.463–7.877 |
| Python 3.12.16 zoneinfo | 383.453 | 376.914–391.005 |

Every London dispatch matched, including the handling of 13 gaps and 13 repeated slots. The Python path includes iteration over datetime objects.

[All seven pairs and source hashes](workload.json) · [Rattle program](workload.rt) · [Reference and checks](workload.py) · [Timing driver](measure.py)

## Vectorized comparison

The [pandas implementation](workload_pandas.py) localizes a complete index
per site with each ambiguity choice, drops missing slots, orders repeated
times by UTC and converts the result to London wall time. It uses the same
TZif files. Both arrays and calendar outputs are checked against the scalar
implementation outside the timed interval.

| Separate series | Rattle median (range), ms | pandas median (range), ms |
| --- | ---: | ---: |
| [Seven pairs](workload-pandas.json) | 7.527 (7.310–7.804) | 400.897 (391.367–408.279) |

The two Python approaches both resolve each wall time twice to distinguish
gaps and overlaps. Rattle obtains every valid instant from one lookup.
These numbers apply to constructing the complete calendar. They do not
predict the cost of converting a single UTC timestamp.

Measured on 27 December 2026 using [library revision 666bba8](https://github.com/alexvresearch/rattle-timezones/tree/666bba8187bf7e3c104752710a0dd2ef4edb5094).
An Apple M4 Pro ran Linux x86-64 containers under translation in an eight-vCPU
ARM Linux VM. These timings describe this workload and environment. Native
hardware, other inputs and different compiler settings can change the result.

The driver checks a preliminary pair and rejects missing, extra and malformed
output. It then runs seven pairs in fresh processes with one warm-up per side,
alternating which side goes first. Every pair must pass the output checks.
The library proof build ran separately. The timed program uses `-O3` and
`--unproved`. The timing harness and comparison are runtime checks.

## Reproduce the comparison

Use a Linux x86-64 environment with Python 3.12 and the repository’s usual build prerequisites. Install the system time zone database under `/usr/share/zoneinfo`. From the repository root run

```sh
set -e
mkdir -p .work/bench
./run build-workload > .work/bench/workload
chmod +x .work/bench/workload
python3.12 -B benches/measure.py .work/bench/workload
```

Append `--smoke` to the last command for a single correctness check.

For the second series use the same binary with pandas and NumPy installed.

```sh
python3.12 -m venv .work/bench/venv
.work/bench/venv/bin/python -m pip install pandas==3.1.2 numpy==2.5.5
.work/bench/venv/bin/python -B benches/measure.py .work/bench/workload --pandas
```
