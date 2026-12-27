"""Build a year of remote support slots on a London desk's calendar."""

from datetime import datetime, timedelta
from pathlib import Path
from platform import python_version
from time import perf_counter_ns
from zoneinfo import ZoneInfo

SITES = (
    "America/New_York", "America/Los_Angeles", "America/St_Johns",
    "Europe/Paris", "Asia/Kathmandu", "Australia/Sydney",
    "Australia/Lord_Howe", "Pacific/Auckland",
)
DESK = "Europe/London"
DATABASE = Path("/usr/share/zoneinfo")
SLOT_COUNT = 366 * 48


def describe():
    return {
        "peer": "Python datetime + zoneinfo",
        "python": python_version(),
        "tzdata": (DATABASE / "tzdata.zi").read_text().splitlines()[0],
        "sites": list(SITES),
        "desk": DESK,
        "year": 2024,
        "half_hour_slots": SLOT_COUNT * len(SITES),
    }


def setup():
    for i, site in enumerate(SITES):
        Path(f"site{i}.tzif").write_bytes((DATABASE / site).read_bytes())
    Path("desk.tzif").write_bytes((DATABASE / DESK).read_bytes())


def load(name):
    with open(name, "rb") as file:
        return ZoneInfo.from_file(file)


def calendar(sites, desk, slots):
    rows = []
    slot = 0
    for site in sites:
        for wall in slots:
            # PEP 495 reverses the timestamp order for a nonexistent time.
            first = int(wall.replace(tzinfo=site, fold=0).timestamp())
            last = int(wall.replace(tzinfo=site, fold=1).timestamp())
            if first <= last:
                rows.append((slot, first, datetime.fromtimestamp(first, desk)))
            if first < last:
                rows.append((slot, last, datetime.fromtimestamp(last, desk)))
            slot += 1
    return rows


def peer():
    sites = [load(f"site{i}.tzif") for i in range(len(SITES))]
    desk = load("desk.tzif")
    first = datetime(2024, 1, 1, 0, 15)
    slots = [first + timedelta(minutes=30 * i) for i in range(SLOT_COUNT)]
    calendar(sites, desk, slots)
    start = perf_counter_ns()
    rows = calendar(sites, desk, slots)
    return perf_counter_ns() - start, rows


def check(lines, expected):
    if len(lines) != len(expected):
        raise ValueError(f"received {len(lines)} dispatches, expected {len(expected)}")
    seen = set()
    for i, (line, (slot, utc, london)) in enumerate(zip(lines, expected)):
        wanted = f"{slot} {utc} {london.replace(tzinfo=None).isoformat()}"
        if line != wanted:
            raise ValueError(f"dispatch {i} expected {wanted!r}, received {line!r}")
        seen.add(slot)
    skipped = SLOT_COUNT * len(SITES) - len(seen)
    repeated = len(expected) - len(seen)
    if skipped <= 0 or repeated <= 0:
        raise ValueError("schedule must exercise skipped and repeated readings")
    return {"dispatches": len(expected), "skipped": skipped, "repeated": repeated}
