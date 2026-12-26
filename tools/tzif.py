"""Extract UTC offset transitions from a host TZif v2 or v3 file."""

import argparse
from calendar import isleap, monthrange
from datetime import date
from hashlib import sha256
from pathlib import Path
import re
from struct import Struct, iter_unpack
import sys
from typing import NamedTuple, Tuple


MAX_BYTES = 1 << 20
MAX_TRANSITIONS = 4096
_HEADER = Struct(">4sc15x6I")
_EPOCH = date(1970, 1, 1)
_NAME = r"(?:[A-Za-z]{3,}|<[A-Za-z0-9+-]{3,}>)"
_MINUTES = r"(?::[0-5][0-9](?::[0-5][0-9])?)?"
_OFFSET = r"[+-]?[0-9]{1,2}" + _MINUTES
_CLOCK = r"[+-]?[0-9]{1,3}" + _MINUTES
_WEEKDAY = r"M([1-9]|1[0-2])\.([1-5])\.([0-6])"
_JULIAN = r"(J?)([0-9]{1,3})"
_SWITCH = rf"(?:{_WEEKDAY}|{_JULIAN})(?:/({_CLOCK}))?"


class TzifError(ValueError):
    """A file cannot be represented as an explicit transition table."""


class Truncated(TzifError):
    """A header, block, or footer is incomplete."""


class Malformed(TzifError):
    """The file contains inconsistent or invalid records."""


class Unsupported(TzifError):
    """The file needs capabilities outside the supported subset."""


class Table(NamedTuple):
    offsets: Tuple[int, ...]
    changes: Tuple[Tuple[int, int], ...]


class BoundedTable(NamedTuple):
    offsets: Tuple[int, ...]
    changes: Tuple[Tuple[int, int], ...]
    start: int
    end: int


class _Block(NamedTuple):
    version: bytes
    start: int
    end: int
    times: int
    types: int
    chars: int
    std: int
    ut: int


def _block(data, start, width):
    if len(data) - start < _HEADER.size:
        raise Truncated("short TZif header")
    magic, version, ut, std, leap, times, types, chars = _HEADER.unpack_from(data, start)
    if magic != b"TZif":
        raise Malformed("invalid TZif magic")
    if version not in (b"2", b"3"):
        raise Unsupported("expected TZif version 2 or 3")
    if not types or not chars or ut not in (0, types) or std not in (0, types):
        raise Malformed("invalid TZif counts")
    if leap:
        raise Unsupported("leap-aware transition times are outside Unix time")
    if types > 256 or times > MAX_TRANSITIONS:
        raise Unsupported("too many time types or transitions")
    start += _HEADER.size
    end = start + times * (width + 1) + types * 6 + chars + std + ut
    if end > len(data):
        raise Truncated("short TZif data block")
    return _Block(version, start, end, times, types, chars, std, ut)


def _decode(data, *, explicit_only):
    if len(data) > MAX_BYTES:
        raise Unsupported("TZif file exceeds 1 MiB")
    old = _block(data, 0, 4)
    block = _block(data, old.end, 8)
    if old.version != block.version:
        raise Malformed("mismatched TZif versions")
    footer = data[block.end:]
    if len(footer) < 2 or not footer.endswith(b"\n"):
        raise Truncated("incomplete TZif footer")
    rule = footer[1:-1]
    if not footer.startswith(b"\n") or b"\n" in rule or b"\0" in rule or not rule.isascii():
        raise Malformed("invalid TZif footer framing")
    indices = block.start + 8 * block.times
    records = indices + block.times
    names = records + 6 * block.types
    flags = names + block.chars
    labels = data[names:flags]
    if not labels.endswith(b"\0"):
        raise Malformed("unterminated time designation")
    offsets = []
    for offset, dst, label in iter_unpack(">iBB", data[records:names]):
        if offset == -(1 << 31) or dst > 1 or label >= block.chars:
            raise Malformed("invalid local time type")
        if labels.startswith(b"-00\0", label):
            raise Unsupported("unspecified local time type")
        if explicit_only and not block.times and rule:
            # Accept only a fixed zero rule corroborated by the sole time type.
            if (rule not in (b"UTC0", b"GMT0") or block.types != 1 or offset or dst
                    or not labels.startswith(rule[:3] + b"\0", label)):
                raise Unsupported("unsupported footer rule without explicit transitions")
        offsets.append(offset)

    std = data[flags:flags + block.std] or bytes(block.types)
    ut = data[flags + block.std:block.end] or bytes(block.types)
    if any(not 0 <= u <= s <= 1 for u, s in zip(ut, std)):
        raise Malformed("invalid standard or UT indicator")

    changes = []
    times = iter_unpack(">q", data[block.start:indices])
    for (at,), index in zip(times, data[indices:records]):
        if index >= block.types:
            raise Malformed("unknown local time type")
        if changes and at <= changes[-1][0]:
            raise Malformed("transition times must increase")
        changes.append((at, index))
    return Table(tuple(offsets), tuple(changes)), rule.decode("ascii"), block.version


def read_tzif(data: bytes) -> Table:
    """Extract the explicit 64-bit table, skipping the obsolete 32-bit records."""
    return _decode(data, explicit_only=True)[0]


def _seconds(clock):
    parts = clock.lstrip("+-").split(":")
    value = sum(int(part) * unit for part, unit in zip(parts, (3600, 60, 1)))
    return -value if clock.startswith("-") else value


def _offset(name, value):
    # POSIX offsets count seconds west of UTC. Rattle counts east.
    offset = -_seconds(value)
    if name == "<-00>" or abs(offset) >= 86400:
        raise Unsupported("unspecified or out-of-range UTC offset")
    return offset


class _Weekday(NamedTuple):
    month: int
    week: int
    weekday: int

    def epoch_day(self, year):
        first, days = monthrange(year, self.month)
        # POSIX numbers Sunday as 0. Python numbers Monday as 0. Week 5 means last.
        day = 1 + (self.weekday - first - 1) % 7 + 7 * (self.week - 1)
        if day > days:
            day -= 7
        return (date(year, self.month, day) - _EPOCH).days


class _Julian(NamedTuple):
    day: int
    skip_leap_day: bool

    def epoch_day(self, year):
        # J60 is always March 1. Bare 59 can mean February 29.
        day = self.day
        if self.skip_leap_day:
            day -= 1
            if self.day >= 60 and isleap(year):
                day += 1
        # Keep day 365 as arithmetic even when it falls in the next year.
        return (date(year, 1, 1) - _EPOCH).days + day


def _switch(text, version):
    match = re.fullmatch(_SWITCH, text)
    if not match:
        raise Unsupported("expected Mmonth.week.weekday, Jn or n with optional /time in the TZif footer")
    month, week, weekday, prefix, number, clock = match.groups()
    if number is None:
        rule = _Weekday(int(month), int(week), int(weekday))
    else:
        day = int(number)
        if day > 365 or (prefix and day == 0):
            raise Unsupported("expected J1 through J365 or 0 through 365 in the TZif footer")
        rule = _Julian(day, prefix == "J")
    value = _seconds(clock or "2")
    if version == b"2" and clock and (clock.startswith(("+", "-")) or value >= 25 * 3600):
        raise Unsupported("extended switch times require TZif v3")
    if abs(value) >= 168 * 3600:
        raise Unsupported("switch time exceeds 167 hours, 59 minutes and 59 seconds")
    return rule, value


def _utc(year, switch, before):
    rule, clock = switch
    return rule.epoch_day(year) * 86400 + clock - before


def _footer(rule, version, last, first_year, end_year):
    """Return the offset at the handoff and every subsequent switch."""
    parts = rule.split(",", 3)
    match = re.fullmatch(f"({_NAME})({_OFFSET})(?:({_NAME})({_OFFSET})?)?", parts[0])
    if not match:
        raise Unsupported("unsupported TZif footer")
    std, west, dst, summer = match.groups()
    standard = _offset(std, west)
    if dst is None and len(parts) == 1:
        return standard, []
    if dst is None or len(parts) != 3:
        raise Unsupported("expected both daylight saving rules")
    daylight = _offset(dst, summer) if summer else standard + 3600
    if dst == "<-00>" or daylight >= 86400 or daylight == standard:
        raise Unsupported("unsupported daylight saving offset")
    enter, leave = (_switch(text, version) for text in parts[1:])

    # Enumerate both transitions in wall time, including adjacent years for
    # rules that cross UTC New Year. Sorting handles either hemisphere.
    if last is not None:
        try:
            year = date.fromordinal(_EPOCH.toordinal() + last // 86400).year
        except (OverflowError, ValueError) as error:
            raise Unsupported("last transition outside the calendar range") from error
        if year < 2:
            raise Unsupported("cannot check the footer handoff before year 2")
        first_year = min(year, first_year)
    events = []
    for year in range(first_year - 1, end_year + 1):
        events.append((_utc(year, enter, standard), standard, daylight))
        events.append((_utc(year, leave, daylight), daylight, standard))
    events.sort()
    handoff = current = events[0][1]
    future = []
    previous = None
    for at, before, after in events:
        if at == previous or before != current:
            raise Unsupported("overlapping daylight saving rules")
        if last is not None and at <= last:
            handoff = after
        else:
            future.append((at, after))
        previous, current = at, after
    return handoff, future


def read_years(data: bytes, first_year: int, end_year: int) -> BoundedTable:
    """Return a complete table for [January 1 first_year, January 1 end_year) UTC."""
    if not 2 <= first_year < end_year <= 9999:
        raise Unsupported("expected 2 <= first year < end year <= 9999")
    start = (date(first_year, 1, 1) - _EPOCH).days * 86400
    end = (date(end_year, 1, 1) - _EPOCH).days * 86400
    table, rule, version = _decode(data, explicit_only=False)
    initial = table.offsets[0]
    events = [(at, table.offsets[index]) for at, index in table.changes]
    last = events[-1][0] if events else None
    if last is None or last < end:
        if rule:
            current, future = _footer(rule, version, last, first_year, end_year)
            if last is None:
                initial = current
            elif events[-1][1] != current:
                raise Malformed("footer disagrees with the last explicit offset")
            events.extend(future)
        elif last is not None:
            raise Unsupported("no footer rule for the requested UTC years")

    # Type zero in the output is the offset at the inclusive lower bound.
    offsets = [initial]
    changes = []
    for at, offset in events:
        if at <= start:
            offsets[0] = offset
        elif at >= end:
            break
        else:
            if offset not in offsets:
                offsets.append(offset)
            changes.append((at, offsets.index(offset)))
    # A fold can straddle either cut. Keep the full range of supplied offsets
    # for Zone.to_utc without changing type zero or any transition index.
    candidates = set(table.offsets)
    candidates.add(initial)
    candidates.update(offset for _, offset in events)
    for offset in (min(candidates), max(candidates)):
        if offset not in offsets:
            offsets.append(offset)
    if len(offsets) > 256 or len(changes) > MAX_TRANSITIONS:
        raise Unsupported("too many time types or transitions in the requested UTC years")
    return BoundedTable(tuple(offsets), tuple(changes), start, end)


def _render(data, years, provenance):
    table = read_years(data, *years) if years else read_tzif(data)
    constructor = "bounded_transition_table" if years else "transition_table"
    bounds = f", {table.start}, {table.end}" if years else ""
    lines = []
    # Never interpolate a path or TZif text into the source.
    if provenance:
        mode = f"years=[{years[0]},{years[1]})" if years else "mode=explicit"
        lines.append(f"// TZif sha256={sha256(data).hexdigest()} {mode}")
    lines.append("use timezones::{TypeChange, Zone, ZoneError, " + constructor + "};")
    lines.append("fn load_zone() -> Result<Zone, ZoneError> {")
    lines.append("    " + constructor + "(&[" + ", ".join(map(str, table.offsets)) + "], &[")
    for at, index in table.changes:
        lines.append(f"        TypeChange {{ at: {at}, index: {index} }},")
    lines.append(f"    ]{bounds})")
    lines.append("}")
    return ("\n".join(lines) + "\n").encode("ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="path to a local zoneinfo file")
    parser.add_argument("--years", type=int, nargs=2, metavar=("FIRST", "END"),
                        help="cover UTC years FIRST through END exclusive using the footer")
    parser.add_argument("--provenance", action="store_true",
                        help="include the TZif SHA-256 and extraction mode in a comment")
    parser.add_argument("--check", type=Path, metavar="GENERATED",
                        help="compare the selected output with GENERATED and exit 1 if stale")
    args = parser.parse_args()
    try:
        with args.file.open("rb") as source:
            data = source.read(MAX_BYTES + 1)
        generated = _render(data, args.years, args.provenance)
        if args.check is None:
            sys.stdout.buffer.write(generated)
            return 0
        with args.check.open("rb") as existing:
            if existing.read(len(generated) + 1) != generated:
                print("generated file is stale", file=sys.stderr)
                return 1
    except (OSError, TzifError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    sys.exit(main())
