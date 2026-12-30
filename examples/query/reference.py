"""Print the expected report using Python's installed New York rules and SQLite.

Only the Rattle caller pins IANA 2026f. The host must have America/New_York.
Run python3 examples/query/reference.py and compare with expected.txt.
"""
from datetime import datetime, timezone
import sqlite3
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
# Each sale is an instant in UTC. Reversing the two fold instants in the
# input tests that grouping and ordering do not depend on arrival order.
SALES = [
    ("1969-12-31 23:59:59", 110),
    (None, 900),
    ("1970-01-01 04:59:59", 90),
    ("1970-01-01 05:00:00", 25),
    ("2026-03-08 04:59:59", 70),
    ("2026-03-08 05:00:00", 100),
    ("2026-03-08 06:59:59", 200),
    ("2026-03-08 07:00:00", 300),
    ("2026-11-01 06:30:00", 350),
    ("2026-11-01 05:30:00", 250),
    ("2026-11-02 04:59:59", None),
    ("2026-11-02 05:00:00", 70),
]


def readings(text):
    local = datetime.fromisoformat(text)
    return [local.replace(tzinfo=NY, fold=i).astimezone(timezone.utc) for i in (0, 1)]


def main():
    gap = readings("2026-03-08 02:30:00")
    fold = readings("2026-11-01 01:30:00")
    assert [v.astimezone(NY).hour for v in gap] == [3, 1]
    assert [v.astimezone(NY).hour for v in fold] == [1, 1]
    assert [int(v.timestamp()) for v in gap] == [1772955000, 1772951400]
    assert [int(v.timestamp()) for v in fold] == [1793511000, 1793514600]
    last = datetime(9999, 12, 31, 23, 59, 59, tzinfo=NY)
    assert int(last.timestamp()) + 1 == 253402318800
    assert (last.date() - EPOCH.date()).days == 2932896
    rows = []
    for text, cents in SALES:
        day = None if text is None else datetime.fromisoformat(text).replace(
            tzinfo=timezone.utc).astimezone(NY).date().isoformat()
        rows.append((day, cents))
    print("America/New_York sales")
    print("local_day  orders  cents")
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE sales (local_day TEXT, cents INTEGER)")
    db.executemany("INSERT INTO sales VALUES (?, ?)", rows)
    for day, count, total in db.execute(
        "SELECT local_day, COUNT(*), SUM(cents) FROM sales "
        "GROUP BY local_day ORDER BY local_day NULLS LAST"
    ):
        print(day or "NULL", count, total, sep="  ")
    db.close()


if __name__ == "__main__":
    main()
