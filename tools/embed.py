#!/usr/bin/env python3
"""Write src/data.rt from a folder of TZif files, such as /usr/share/zoneinfo.

Changes that the rule at the end of a file already predicts are left out, so
each entry is a small but complete TZif file. Zones with equal data share it.

To reproduce the bundled bytes, use the IANA 2026f rearguard source
(tzdata.zi headed "# version 2026f-rearguard") and fat TZif files.
Start in the repository root with that source file in the current directory.

    work=$(mktemp -d)
    zic -b fat -d "$work/zones" tzdata.zi
    python3 tools/embed.py "$work/zones" 2026f > "$work/data.rt"
    cmp "$work/data.rt" src/data.rt

The output has 597 names and 344 distinct files. Main-format input or
slim TZif files can change the result even with the same version number.
"""

import os
import re
import struct
import sys
from datetime import date

HEADER = struct.Struct(">4sc15x6I")
SKIP = {"posixrules", "Factory", "localtime"}
EPOCH = date(1970, 1, 1).toordinal()


def read(data):
    """The kinds, changes and rule in the 64-bit part of a file."""
    _, _, ut, std, leap, times, types, chars = HEADER.unpack_from(data, 0)
    start = 44 + times * 5 + types * 6 + chars + leap * 8 + std + ut
    _, version, ut, std, leap, times, types, chars = HEADER.unpack_from(data, start)
    if leap or version < b"2":
        raise ValueError("leap seconds, or a file without 64-bit times")
    at = start + 44
    changes = list(zip(struct.unpack_from(f">{times}q", data, at), data[at + 8 * times:at + 9 * times]))
    at += 9 * times
    names = data[at + 6 * types:at + 6 * types + chars]
    kinds = []
    for index in range(types):
        offset, daylight, name = struct.unpack_from(">iBB", data, at + 6 * index)
        kinds.append((offset, daylight, names[name:names.index(b"\0", name)].decode("ascii")))
    rule = data[at + 6 * types + chars + std + ut + 1:-1].decode("ascii")
    return kinds, changes, rule


def seconds(text):
    sign = -1 if text.startswith("-") else 1
    parts = [int(part) for part in text.lstrip("+-").split(":")] + [0, 0]
    return sign * (parts[0] * 3600 + parts[1] * 60 + parts[2])


def switch(text, year):
    """Local seconds of a switch such as M3.2.0/2 in one year."""
    day, _, time = text.partition("/")
    month, week, weekday = map(int, re.fullmatch(r"M(\d+)\.(\d+)\.(\d+)", day).groups())
    first = date(year, month, 1).toordinal()
    found = first + (weekday - first) % 7 + 7 * (week - 1)
    after = date(year + month // 12, month % 12 + 1, 1).toordinal()
    if found >= after:
        found -= 7
    return (found - EPOCH) * 86400 + (seconds(time) if time else 7200)


def predicted(rule, last):
    """Every change that a rule makes from 1900 on, up to a time, and its kinds."""
    zone, start, end = rule.split(",")
    name = r"(<[^>]+>|[A-Za-z]+)"
    offset = r"([+-]?\d[\d:]*)"
    std, west, dst, summer = re.fullmatch(f"{name}{offset}{name}{offset}?", zone).groups()
    standard = -seconds(west)
    daylight = -seconds(summer) if summer else standard + 3600
    on, off = (daylight, 1, dst.strip("<>")), (standard, 0, std.strip("<>"))
    changes = []
    for year in range(1900, 2039):
        changes.append((switch(start, year) - standard, on))
        changes.append((switch(end, year) - daylight, off))
    return [change for change in sorted(changes) if change[0] <= last]


def slim(kinds, changes, rule):
    """The changes without the last ones that the rule makes by itself."""
    if "," not in rule or not changes:
        return changes
    explicit = [(at, kinds[index]) for at, index in changes]
    expected = predicted(rule, changes[-1][0])
    same = 0
    while same < min(len(explicit), len(expected)) and explicit[-1 - same] == expected[-1 - same]:
        same += 1
    # The rule takes over at the last change that stays, so it has to agree there.
    return changes[:len(changes) - same + 1] if same else changes


def write(kinds, changes, rule):
    """A TZif file without 32-bit data."""
    used = sorted({0} | {index for _, index in changes})
    kinds = [kinds[index] for index in used]
    changes = [(at, used.index(index)) for at, index in changes]
    names = b""
    places = []
    for _, _, name in kinds:
        text = name.encode("ascii") + b"\0"
        if text not in names:
            names += text
        places.append(names.index(text))
    old = HEADER.pack(b"TZif", b"3", 0, 0, 0, 0, 1, 1) + b"\0" * 7
    new = HEADER.pack(b"TZif", b"3", 0, 0, 0, len(changes), len(kinds), len(names))
    new += b"".join(struct.pack(">q", at) for at, _ in changes) + bytes(index for _, index in changes)
    new += b"".join(struct.pack(">iBB", kind[0], kind[1], place) for kind, place in zip(kinds, places))
    return old + new + names + b"\n" + rule.encode("ascii") + b"\n"


def literal(data):
    output = ""
    for byte in data:
        if byte in b'"\\':
            output += "\\" + chr(byte)
        elif 32 <= byte < 127:
            output += chr(byte)
        elif byte == 0:
            output += "\\0"
        else:
            output += f"\\x{byte:02x}"
    return f'b"{output}"'


def main():
    root, version = sys.argv[1:]
    zones = {}
    for folder, _, files in os.walk(root):
        for file in files:
            path = os.path.join(folder, file)
            name = os.path.relpath(path, root)
            if name in SKIP or name.split("/")[0] in ("posix", "right"):
                continue
            with open(path, "rb") as source:
                data = source.read()
            if data[:4] != b"TZif":
                continue
            kinds, changes, rule = read(data)
            zones[name] = write(kinds, slim(kinds, changes, rule), rule)
    unique = sorted(set(zones.values()))
    print("//! Every zone of the IANA time zone database, as TZif files. Generated by tools/embed.py.\n")
    print("ghost { from native.List use length };\nghost { from std.Path use ◌≡◌ };\nghost { from std.List use [], ◌∷◌ };\n")
    print("/// The release of the IANA database that this library has.")
    print("pub fn release() -> &'static str")
    print(f"    ensures {{ result.now ≡ [ {', '.join(str(byte) for byte in version.encode('ascii'))} ] }}")
    print(f'{{\n    "{version}"\n}}\n')
    print("pub(crate) fn names() -> &'static [(&'static str, usize)]")
    print(f"    ensures count {{ length result.now ≡ {len(zones)} }}")
    print("    ensures ordered { specs.ordered_keys [] (specs.catalog_keys result.now) ≡ true }")
    print(f"    ensures inside {{ specs.all_below {len(unique)} result.now ≡ true }}")
    print("{\n    &NAMES\n}\n")
    print("pub(crate) fn files() -> &'static [&'static [u8]]")
    print(f"    ensures {{ length result.now ≡ {len(unique)} }}")
    print("{\n    &FILES\n}\n")
    print(f"/// Names in ASCII order, each with the place of its file.\nstatic NAMES: [(&str, usize); {len(zones)}] = [")
    for name in sorted(zones):
        print(f'    ("{name}", {unique.index(zones[name])}),')
    print(f"];\n\nstatic FILES: [&[u8]; {len(unique)}] = [")
    for data in unique:
        print(f"    {literal(data)},")
    print("];")
    print(f"{len(zones)} names, {len(unique)} files, {sum(map(len, unique))} bytes", file=sys.stderr)


main()
