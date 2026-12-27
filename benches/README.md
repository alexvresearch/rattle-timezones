# Benchmarks

[Latest comparison · Reserving space for a single matching instant](workload-instants.md)

[Schedule a year of remote support shifts across eight sites](workload.md)

One million seconds, times in milliseconds on one core. Lower is faster.

| Task | Rattle | Python `zoneinfo` |
| --- | ---: | ---: |
| Offsets in New York, 1970 to 2006 | 22.3 | 493.7 |
| Offsets in New York, 2008 to 2039 | 31.3 | 515.3 |
| Offsets in Kolkata | 3.5 | 476.6 |
| Local time to UTC in New York, 2008 to 2039 | 97.7 | 1155.4 |
| Seconds to dates | 23.6 | 276.7 |
| Read a zone by name, 1,000 times | 1.3 | 33.9 |

Each time is the best of five runs. Python's `zoneinfo` and `datetime` are
written in C, but they make an object for each value, and the loop itself is
Python. Reading a zone also opens a file in Python, while this library has the
data in the program. Both ran in Linux x86-64 Docker under Rosetta on an Apple
M4 Pro, with Python 3.12.16, so expect other ratios on an x86-64 machine.

## Reproduce

```sh
./run benches/speed.rt
docker run --rm -i --platform linux/amd64 --cpus 1 python:3.12-slim python - < benches/python_speed.py
```
