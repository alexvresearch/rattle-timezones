"""The same calls as speed.rt with Python's zoneinfo, which is written in C."""

from datetime import datetime, timedelta, timezone
from time import perf_counter
from zoneinfo import ZoneInfo

MASK = (1 << 64) - 1
UTC = timezone.utc


def best(label, run):
    least = float("inf")
    for _ in range(5):
        start = perf_counter()
        total = run()
        least = min(least, perf_counter() - start)
    print(f"{label:<28} {least * 1000:>8.1f} ms  {total}")


old, new, seed = [], [], 7
for _ in range(1_000_000):
    seed = (seed * 6364136223846793005 + 1442695040888963407) & MASK
    old.append((seed >> 24) % 1_167_600_000)
    new.append(1_199_200_000 + (seed >> 24) % 1_000_000_000)
york, kolkata = ZoneInfo("America/New_York"), ZoneInfo("Asia/Kolkata")
naive = [datetime.fromtimestamp(value, UTC).replace(tzinfo=None) for value in new]


def offsets(zone, values):
    return lambda: sum(datetime.fromtimestamp(value, zone).utcoffset().seconds for value in values)


best("offsets, 1970 to 2006", offsets(york, old))
best("offsets, 2008 to 2039", offsets(york, new))
best("offsets without a rule", offsets(kolkata, new))
best("local to UTC, 2008 to 2039", lambda: sum(int(value.replace(tzinfo=york).timestamp()) % 1000 for value in naive))
best("dates and times", lambda: sum(datetime.fromtimestamp(value, UTC).day for value in new))
best("a zone by name, 1000 times", lambda: sum(ZoneInfo.no_cache("Europe/Paris") is not None for _ in range(1000)))
