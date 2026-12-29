#!/usr/bin/env python3
"""Build src/data.rt from the source of the IANA database, and record how.

    python3 tools/database.py check                 src/data.rt is the file in the record
    python3 tools/database.py check tzdata.zi       ... and building it again gives the same bytes
    python3 tools/database.py update tzdata.zi      write src/data.rt and the record

It needs zic, which macOS and most Linux systems have, and no network. Many
systems have the source as /usr/share/zoneinfo/tzdata.zi. The first line of
that file names its release and its form. Use the rearguard form, in which
daylight saving time is never behind standard time.

Every build runs twice in new folders and has to give the same bytes. The
record is tools/database.txt. After an update, run ./run check. It proves the
new tables and runs the tests.
"""

import hashlib
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "src" / "data.rt"
RECORD = ROOT / "tools" / "database.txt"
FLAGS = ["-b", "fat"]


def fail(text):
    sys.exit(f"database.py: {text}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compiler():
    try:
        return subprocess.run(["zic", "--version"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as error:
        fail(f"zic doesn't run: {error}")


def build(source, version):
    """src/data.rt from a source, with the counts that embed.py prints."""
    with tempfile.TemporaryDirectory() as work:
        file = pathlib.Path(work) / "tzdata.zi"
        file.write_bytes(source)
        zones = pathlib.Path(work) / "zones"
        made = subprocess.run(["zic", *FLAGS, "-d", str(zones), str(file)], capture_output=True, text=True)
        if made.returncode:
            fail(f"zic failed: {made.stderr.strip()}")
        done = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "embed.py"), str(zones), version], capture_output=True)
        if done.returncode:
            fail(f"embed.py failed: {done.stderr.decode().strip()}")
        names, files = re.match(rb"(\d+) names, (\d+) files", done.stderr).groups()
        return done.stdout, int(names), int(files)


def rebuild(path):
    source = pathlib.Path(path).read_bytes()
    first = source.split(b"\n", 1)[0].decode("ascii", "replace")
    found = re.fullmatch(r"# version (\d{4}[a-z]+)(?:-(\w+))?", first)
    if not found:
        fail(f"the first line of {path} has no version: {first!r}")
    version, form = found[1], found[2] or "main"
    if form != "rearguard":
        fail(f"{path} has the {form} form, and the tables need the rearguard form")
    one, two = build(source, version), build(source, version)
    if one != two:
        fail("two builds of the same source differ")
    data, names, files = one
    record = {
        "release": version, "form": form, "source sha256": digest(source), "compiler": compiler(),
        "flags": " ".join(FLAGS), "names": str(names), "files": str(files), "output sha256": digest(data),
    }
    return data, record


def recorded():
    return dict(line.split(": ", 1) for line in RECORD.read_text().splitlines())


def names_of(data):
    return set(re.findall(rb'^    \("([^"]+)", \d+\),$', data, re.M))


def check(path):
    old, now = recorded(), DATA.read_bytes()
    if digest(now) != old["output sha256"]:
        fail("src/data.rt isn't the file in tools/database.txt")
    if path:
        data, record = rebuild(path)
        # Another version of zic may do, as long as the bytes are the same.
        for part in ("release", "form", "source sha256", "output sha256", "names", "files"):
            if record[part] != old[part]:
                fail(f"{part} is {record[part]}, and the record has {old[part]}")
        if data != now:
            fail("the new build differs from src/data.rt")
        print(f"built twice with {record['compiler']}, the same bytes as src/data.rt")
    print(f"{old['release']}: {old['names']} names, {old['files']} files, output sha256 {old['output sha256']}")


def update(path):
    data, record = rebuild(path)
    before = names_of(DATA.read_bytes())
    after = names_of(data)
    for title, some in (("removed", before - after), ("added", after - before)):
        for name in sorted(some):
            print(f"{title} {name.decode()}")
    DATA.write_bytes(data)
    RECORD.write_text("".join(f"{part}: {value}\n" for part, value in record.items()))
    print(f"{record['release']}: {record['names']} names, {record['files']} files. Now run ./run check")


def main():
    if len(sys.argv) in (2, 3) and sys.argv[1] == "check":
        check(sys.argv[2] if len(sys.argv) == 3 else None)
    elif len(sys.argv) == 3 and sys.argv[1] == "update":
        update(sys.argv[2])
    else:
        sys.exit(__doc__)


main()
