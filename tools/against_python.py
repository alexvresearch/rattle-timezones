#!/usr/bin/env python3
"""Compare every built-in zone with Python's zoneinfo.

    python3 tools/against_python.py [RANDOM SECONDS A ZONE] [CHANGES A ZONE] [SEED]

It needs the release of the IANA database that the library has, in
/usr/share/zoneinfo. Offsets, abbreviations, dates and both directions are
compared, and the seconds between two changes have to agree with each other.
"""

from datetime import datetime, timedelta, timezone
import pathlib
import subprocess
import sys
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
SECOND = timedelta(seconds=1)


def expected(zone, utc):
    here = (EPOCH + timedelta(seconds=utc)).astimezone(zone)
    offset = here.utcoffset() // SECOND
    wall = here.replace(tzinfo=None, fold=0)
    # A reading belongs to a second if converting back gives the reading again.
    found = set()
    for fold in (0, 1):
        there = wall.replace(tzinfo=zone, fold=fold).astimezone(timezone.utc)
        if there.astimezone(zone).replace(tzinfo=None, fold=0) == wall:
            found.add((there - EPOCH) // SECOND)
    # Python counts daylight saving time in dst(), but only knows its size by guessing.
    return offset, here.tzname(), wall.isoformat(timespec="seconds").rjust(19, "0"), found


def main():
    count, changes, seed = [int(value) for value in sys.argv[1:]] + [40, 400, 7][len(sys.argv) - 1:]
    text = (ROOT / "tools/zones.rt").read_text()
    text = text.replace("SEED", str(seed)).replace("COUNT", str(count)).replace("CHANGES", str(changes))
    program = ROOT / "tools/generated.rt"
    program.write_text(text)
    try:
        output = subprocess.run([ROOT / "run", "tools/generated.rt"], capture_output=True, text=True, check=True).stdout
    finally:
        program.unlink()
    checked = differ = zones = 0
    for line in output.splitlines():
        parts = line.split(" ")
        if parts[1:] == ["end"]:
            zones += 1
            continue
        name, utc, offset, _, kind, shown, instants = parts
        found = int(offset), kind, shown, {int(it) for it in instants.split(",") if it}
        wanted = expected(ZoneInfo(name), int(utc))
        checked += 1
        if found != wanted:
            differ += 1
            if differ <= 10:
                print(line, "\n  Python:", *wanted)
    print(f"{zones} zones, {checked} seconds compared, {differ} differ")
    return 1 if differ or not checked else 0


sys.exit(main())
