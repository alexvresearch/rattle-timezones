"""Extract explicit UTC offset transitions from a host TZif v2 or v3 file."""

import argparse
from pathlib import Path
from struct import Struct, iter_unpack
from typing import NamedTuple, Tuple


MAX_BYTES = 1 << 20
MAX_TRANSITIONS = 4096
_HEADER = Struct(">4sc15x6I")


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


def read_tzif(data: bytes) -> Table:
    """Extract the explicit 64-bit table, skipping the obsolete 32-bit records."""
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
        if not block.times and rule:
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
    return Table(tuple(offsets), tuple(changes))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="path to a local zoneinfo file")
    args = parser.parse_args()
    try:
        with args.file.open("rb") as source:
            table = read_tzif(source.read(MAX_BYTES + 1))
    except (OSError, TzifError) as error:
        parser.error(str(error))

    # Only parsed integers enter the generated source.
    print("use timezones::{TypeChange, Zone, ZoneError, transition_table};")
    print("fn load_zone() -> Result<Zone, ZoneError> {")
    print("    transition_table(&[" + ", ".join(map(str, table.offsets)) + "], &[")
    for at, index in table.changes:
        print(f"        TypeChange {{ at: {at}, index: {index} }},")
    print("    ])")
    print("}")


if __name__ == "__main__":
    main()
