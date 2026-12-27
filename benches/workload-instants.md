# Reserving space for a single matching instant

Most local clock readings have exactly one corresponding UTC instant.
[`Zone::instants`](../src/zone.rt) now reserves a single place up front.
This also reserves space when a clock change skips a reading. The list
can grow on a rollback. A [test](../tests/main.rt) checks that two
consecutive rollbacks return all three instants in time order.

Each row reports the median and range of seven rounds of the
[same workload](workload.md). The reduction is relative to the
[previous revision](https://github.com/alexvresearch/rattle-timezones/tree/5cfb0a38f93eb3789ec416bf9d2b360d25f785e1).

| Run | Before (ms) | After (ms) | Python datetime + zoneinfo (ms) | Reduction |
| --- | ---: | ---: | ---: | ---: |
| First | 7.967 (7.878–8.095) | 7.693 (7.676–7.826) | 387.427 (379.522–439.177) | 3.4% |
| Repeat | 7.856 (7.761–8.153) | 7.679 (7.594–7.852) | 391.143 (379.258–412.975) | 2.3% |

The new build took less time in 14 of 14 paired rounds.

[Samples, checks and binary hashes](workload-instants.json) · [Driver](revisions.py)

The eight sites generated 140,544 requests. Each implementation skipped
13 missing readings, repeated 13 others and agreed on every dispatch.
The difference between Rattle builds is small and the ranges overlap
in the repeat.

In a [separate seven-pair run](workload-instants-pandas.json) on the same schedule,
the new build took 7.602 (7.495–7.645) ms and the vectorized pandas and
NumPy calculation took 395.972 (393.588–402.433) ms. Reproduce this control with
`python3 benches/measure.py /path/to/after --pandas`.

## Reproduction

Build `./run build-workload` in each checkout using the
[workload instructions](workload.md). From this checkout run
`python3 benches/revisions.py /path/to/before /path/to/after` with
the two executables and the same Python dependencies.

On 27 December 2026 we used translated x86-64 Linux containers on an
Apple M4 Pro with eight virtual CPUs. The driver discards a warmup
round, rotates program order and starts each round in a fresh process.
It checks that the two builds print identical results and compares
them against the reference. We ran the proofs separately from the
`-O3 --unproved` timing builds. Results apply to this workload and host.
