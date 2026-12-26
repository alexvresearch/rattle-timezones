"""Public loader tests using synthetic records and host zoneinfo files."""

from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zoneinfo import TZPATH, ZoneInfo

from tools.tzif import (MAX_BYTES, MAX_TRANSITIONS, Malformed, Truncated,
                        Unsupported, read_tzif, read_years)


def header(version, times, types, chars, *, leap=0, flags=0):
    return struct.pack(">4sc15x6I", b"TZif", version, flags, flags, leap, times, types, chars)


def utc_second(year, month, day, hour=0):
    return int(datetime(year, month, day, hour, tzinfo=timezone.utc).timestamp())


def fixture(version=b"2", times=(-2208988800, 2208988800), indices=b"\x01\x00",
            offsets=(-18000, -14400), names=b"STD\0DST\0", footer=b"\n\n"):
    # The obsolete block deliberately disagrees with the 64-bit data.
    legacy = header(version, 0, 1, 1) + struct.pack(">iBBB", 42, 0, 0, 0)
    records = b"".join(struct.pack(">iBB", v, i % 2, i * 4) for i, v in enumerate(offsets))
    return (legacy + header(version, len(times), len(offsets), len(names))
            + b"".join(struct.pack(">q", t) for t in times)
            + indices + records + names + footer)


class GeneratorTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name, "zone\nfn injected() {}")
        self.source.write_bytes(fixture())
        self.generated = Path(directory.name, "zone.rt")

    def generate(self, *args, status=0):
        script = Path(__file__).resolve().parents[1] / "tools" / "tzif.py"
        result = subprocess.run([sys.executable, "-B", script, self.source, *args],
                                capture_output=True)
        self.assertEqual(result.returncode, status, result.stderr)
        return result.stdout

    def test_opt_in_provenance(self):
        expected = b"""use timezones::{TypeChange, Zone, ZoneError, transition_table};
fn load_zone() -> Result<Zone, ZoneError> {
    transition_table(&[-18000, -14400], &[
        TypeChange { at: -2208988800, index: 1 },
        TypeChange { at: 2208988800, index: 0 },
    ])
}
"""
        self.assertEqual(self.generate(), expected)
        digest = sha256(fixture()).hexdigest()
        header = f"// TZif sha256={digest} mode=explicit\n".encode()
        self.assertEqual(self.generate("--provenance"), header + expected)

    def test_check_is_read_only_and_byte_exact(self):
        expected = self.generate()
        for data in (expected, expected[:-1], expected + b"\x00", expected.replace(b"\n", b"\r\n")):
            with self.subTest(size=len(data)):
                self.generated.write_bytes(data)
                status = 0 if data == expected else 1
                self.assertEqual(self.generate("--check", self.generated, status=status), b"")
                self.assertEqual(self.generated.read_bytes(), data)

    def test_years_check_detects_source_change_with_identical_table(self):
        years = ("--years", "2039", "2040")
        options = (*years, "--provenance")
        table = self.generate(*years)
        digest = sha256(fixture()).hexdigest()
        header = f"// TZif sha256={digest} years=[2039,2040)\n".encode()
        output = self.generate(*options)
        self.assertEqual(output, header + table)
        self.generated.write_bytes(output)
        check = ("--check", self.generated)
        self.assertEqual(self.generate(*options, *check), b"")
        self.assertEqual(self.generate(*years, *check, status=1), b"")
        self.source.write_bytes(fixture(names=b"EST\0EDT\0"))
        self.assertEqual(self.generate(*years), table)
        self.assertEqual(self.generate(*options, *check, status=1), b"")
        self.assertEqual(self.generated.read_bytes(), output)

    def test_check_distinguishes_errors_from_stale_output(self):
        check = ("--check", self.generated)
        self.assertEqual(self.generate(*check, status=2), b"")
        self.assertFalse(self.generated.exists())
        self.generated.write_bytes(b"stale")
        self.assertEqual(self.generate(*check, "--years", "2040", "2040", status=2), b"")
        self.source.write_bytes(b"bad")
        self.assertEqual(self.generate(*check, status=2), b"")
        self.assertEqual(self.generated.read_bytes(), b"stale")


class YearsTest(unittest.TestCase):
    def test_offsets_on_both_sides_of_coverage(self):
        # Only the middle offset is active in 2040. Both cuts repeat a reading.
        data = fixture(times=(2208988800, 2240611200), indices=b"\x01\x02",
                       offsets=(7200, 3600, 0), names=b"TWO\0ONE\0UTC\0")
        zone = read_years(data, 2040, 2041)
        self.assertEqual(zone.changes, ())
        self.assertEqual(zone.offsets[0], 3600)
        self.assertEqual(set(zone.offsets), {0, 3600, 7200})

    def test_fixed_offset_without_records(self):
        nepal = fixture(times=(), indices=b"", offsets=(20700,), names=b"+0545\0",
                        footer=b"\n<+0545>-5:45\n")
        zone = read_years(nepal, 2040, 2041)
        self.assertEqual((zone.start, zone.end), (2208988800, 2240611200))
        self.assertEqual(zone.offsets, (20700,))
        self.assertEqual(zone.changes, ())

    def test_explicit_to_recurring(self):
        # January 2040 starts on Sunday. The last explicit change is at the
        # lower bound. POSIX specifies both switches in pre-transition time.
        zone = read_years(fixture(footer=b"\nSTD5DST,M3.2.0,M11.1.0\n"), 2040, 2041)
        self.assertEqual(zone.offsets, (-18000, -14400))
        self.assertEqual(zone.changes, ((2215062000, 1), (2235621600, 0)))

    def test_julian_skips_february_29(self):
        data = fixture(times=(), indices=b"", footer=b"\nSTD5DST,J59,J60\n")
        # 02:00 standard time on February 28 to 02:00 daylight time on March 1.
        zone = read_years(data, 2039, 2041)
        self.assertEqual(zone.offsets, (-18000, -14400))
        self.assertEqual(zone.changes, (
            (utc_second(2039, 2, 28, 7), 1), (utc_second(2039, 3, 1, 6), 0),
            (utc_second(2040, 2, 28, 7), 1), (utc_second(2040, 3, 1, 6), 0)))

    def test_day_number_counts_february_29(self):
        data = fixture(times=(), indices=b"", offsets=(0, 3600),
                       footer=b"\nSTD0DST,59/0,J61/1\n")
        # Day 59 changes with the leap year. J61 stays on March 2.
        for year, month, day in ((2039, 3, 1), (2040, 2, 29), (2100, 3, 1)):
            with self.subTest(year=year):
                zone = read_years(data, year, year + 1)
                self.assertEqual(zone.changes, ((utc_second(year, month, day), 1),
                                                (utc_second(year, 3, 2), 0)))

    def test_julian_limits_at_new_year(self):
        winter = fixture(times=(), indices=b"", offsets=(0, 3600),
                         footer=b"\nSTD0DST,365/0,J1/3\n")
        summer = fixture(times=(), indices=b"", offsets=(0, 3600),
                         footer=b"\nSTD0DST,0/0,J365/1\n")
        for year in (2, 2040, 2041, 9998):
            with self.subTest(year=year):
                zone = read_years(summer, year, year + 1)
                self.assertEqual(zone.offsets, (3600, 0))
                self.assertEqual(zone.changes, ((zone.end - 86400, 1),))
                # Bare 365 falls at the following January 1 in common years.
                zone = read_years(winter, year, year + 1)
                self.assertEqual(zone.offsets, (3600, 0))
                expected = ((zone.start + 7200, 1),)
                if year == 2040:
                    expected += ((zone.end - 86400, 0),)
                self.assertEqual(zone.changes, expected)

    def test_julian_handoff_with_extended_time_and_weekday(self):
        # J60/-1 starts daylight time on February 29, already explicit.
        at = utc_second(2040, 2, 29, 23)
        data = fixture(version=b"3", times=(at,), indices=b"\x01", offsets=(0, 3600),
                       footer=b"\nSTD0DST,J60/-1,M3.1.0/1\n")
        zone = read_years(data, 2040, 2041)
        self.assertEqual(zone.changes, ((at, 1), (utc_second(2040, 3, 4), 0)))

    def test_reject_invalid_julian_rules(self):
        for day in (b"J", b"J0", b"J366", b"366", b"j59", b"-1", b"J+1", b"1.5",
                    b"J60x", b"J60/", b"59/-1", b"1" * 5000):
            with self.subTest(day=day), self.assertRaises(Unsupported):
                read_years(fixture(footer=b"\nSTD5DST," + day + b",J300\n"), 2040, 2041)
        with self.assertRaises(Unsupported):
            read_years(fixture(footer=b"\nSTD5DST,J60/1,J60/2\n"), 2040, 2041)

    def test_two_seconds_of_daylight(self):
        # Both events lie between adjacent minute readings on 1 January.
        data = fixture(times=(), indices=b"", offsets=(0, 3600),
                       footer=b"\nSTD0DST,M1.1.0/1:00:01,M1.1.0/2:00:03\n")
        zone = read_years(data, 2040, 2041)
        self.assertEqual(zone.changes, ((zone.start + 3601, 1), (zone.start + 3603, 0)))

    def test_southern_half_hour(self):
        data = fixture(times=(), indices=b"", offsets=(37800, 39600),
                       footer=b"\n<+1030>-10:30<+11>-11,M10.1.0,M4.1.0\n")
        zone = read_years(data, 2040, 2041)
        # January starts in daylight time. Local 02:00 on 1 April and 7 October
        # falls on the previous UTC day in both cases.
        self.assertEqual(zone.offsets, (39600, 37800))
        self.assertEqual(zone.changes, ((2216818800, 1), (2233150200, 0)))

    def test_last_weekday_and_extended_times(self):
        data = fixture(version=b"3", times=(), indices=b"", offsets=(3600, 7200),
                       footer=b"\nSTD-1DST,M3.5.0/-1,M10.5.0/26\n")
        zone = read_years(data, 2040, 2041)
        # March has four Sundays in 2040. The switch at -1 is on Saturday.
        self.assertEqual(zone.changes, ((2216239200, 1), (2235081600, 0)))

    def test_new_year_in_utc(self):
        # The first Sunday of January 2040 starts in December 2039 UTC.
        data = fixture(times=(), indices=b"", offsets=(3600, 7200),
                       footer=b"\nSTD-1DST,M1.1.0/0,M7.1.0/0\n")
        zone = read_years(data, 2039, 2040)
        self.assertEqual(zone.changes[-1], (zone.end - 3600, 1))
        self.assertEqual(read_years(data, 2040, 2041).offsets[0], 7200)

    def test_last_switch_already_explicit(self):
        data = fixture(times=(2215062000,), indices=b"\x01",
                       footer=b"\nSTD5DST,M3.2.0,M11.1.0\n")
        zone = read_years(data, 2040, 2041)
        self.assertEqual(zone.changes, ((2215062000, 1), (2235621600, 0)))
        with self.assertRaises(Malformed):
            read_years(fixture(footer=b"\nSTD4\n"), 2040, 2041)

    def test_reject_unsupported_rules(self):
        for rule in (b"", b"<-00>5", b"STD24", b"STD5DST", b"STD5DST,M13.1.0,M11.1.0",
                     b"STD5DST,M3.2.0/0,M11.1.0/168", b"STD5DST5,M3.2.0,M11.1.0",
                     b"STD5DST,M3.2.0/-1,M11.1.0", b"STD5DST,M3.2.0/2u,M11.1.0",
                     b"STD5DST,M3.2.0/2:60,M11.1.0", b"STD5DST,M3.2.0/1,M3.2.0/2"):
            with self.subTest(rule=rule), self.assertRaises(Unsupported):
                read_years(fixture(footer=b"\n" + rule + b"\n"), 2040, 2041)
        # No footer is needed here. Retain the offset at the excluded end.
        zone = read_years(fixture(), 2039, 2040)
        self.assertEqual(zone.changes, ())
        self.assertEqual(zone.offsets, (-14400, -18000))

    def test_bounds_and_limits(self):
        data = fixture(footer=b"\nSTD5DST,M3.2.0,M11.1.0\n")
        for start, end in ((1, 2041), (2040, 2040), (2041, 2040), (2040, 10000), (2040, 5000)):
            with self.subTest(bounds=(start, end)), self.assertRaises(Unsupported):
                read_years(data, start, end)

    def test_host_zoneinfo(self):
        for key in ("America/New_York", "Europe/London", "Australia/Lord_Howe",
                    "Pacific/Chatham", "Asia/Kathmandu", "Etc/GMT-5"):
            with self.subTest(zone=key):
                path = next((Path(root, key) for root in TZPATH if Path(root, key).is_file()), None)
                if path is None:
                    self.skipTest(f"no local TZif for {key}")
                data = path.read_bytes()
                expected = ZoneInfo.from_file(BytesIO(data))
                zone = read_years(data, 2036, 2051)
                offset = zone.offsets[0]
                start = zone.start
                for end, index in zone.changes + ((zone.end, 0),):
                    # Check both sides of every generated boundary and each interval.
                    self.assertLess(start, end)
                    for utc in (start, (start + end) // 2, end - 1):
                        local = datetime.fromtimestamp(utc, timezone.utc).astimezone(expected)
                        self.assertEqual(offset, local.utcoffset().total_seconds(), local)
                    start, offset = end, zone.offsets[index]


class LoaderTest(unittest.TestCase):
    def test_explicit_records(self):
        for version in (b"2", b"3"):
            zone = read_tzif(fixture(version=version))
            self.assertEqual(zone.offsets, (-18000, -14400))
            self.assertEqual(zone.changes, ((-2208988800, 1), (2208988800, 0)))

    def test_empty_table(self):
        fixed = fixture(times=(), indices=b"", offsets=(20700,), names=b"NPT\0")
        self.assertEqual(read_tzif(fixed).offsets, (20700,))
        self.assertEqual(read_tzif(fixed).changes, ())
        with self.assertRaises(Unsupported):
            read_tzif(fixed[:-2] + b"\nNPT-5:45\n")

    def test_fixed_utc_footer(self):
        for version in (b"2", b"3"):
            for name in (b"UTC", b"GMT"):
                fixed = fixture(version=version, times=(), indices=b"", offsets=(0,),
                                names=name + b"\0", footer=b"\n" + name + b"0\n")
                self.assertEqual(read_tzif(fixed), ((0,), ()))

    def test_reject_unverified_footer(self):
        def utc(*, offsets=(0,), names=b"UTC\0", footer=b"\nUTC0\n"):
            return fixture(times=(), indices=b"", offsets=offsets, names=names, footer=footer)

        fixed = utc()
        # The DST flag and designation index precede the label in this single-type file.
        dst_byte = fixed.index(b"UTC\0") - 2
        for data in (utc(offsets=(3600,)), utc(names=b"GMT\0"), utc(names=b"UTCX\0"),
                     utc(footer=b"\nUTC1\n"), utc(footer=b"\nUTC0DST,M3.2.0,M11.1.0\n"),
                     utc(offsets=(0, 3600), names=b"UTC\0DST\0"),
                     fixed[:dst_byte] + b"\x01" + fixed[dst_byte + 1:]):
            with self.subTest(data=data), self.assertRaises(Unsupported):
                read_tzif(data)

    def test_every_truncated_prefix(self):
        data = fixture(footer=b"\nSTD5\n")
        for end in range(len(data)):
            with self.subTest(end=end), self.assertRaises(Truncated):
                read_tzif(data[:end])

    def test_malformed_records(self):
        for data in (fixture(indices=b"\x02\x00"), fixture(times=(5, 5)),
                     fixture(times=(7, 3)), fixture(offsets=(0, -(1 << 31))),
                     fixture(names=b"STD\0DST?"), fixture(names=b"STD\0"),
                     fixture(footer=b"\nA\0B\n"), fixture(footer=b"\nA\nB\n"),
                     fixture(footer=b"X\n")):
            with self.subTest(data=data), self.assertRaises(Malformed):
                read_tzif(data)

    def test_headers_and_limits(self):
        data = fixture()
        second = data.index(b"TZif", 4)
        for field, value in ((0, b"oops"), (second, b"oops"), (second + 4, b"3"),
                             (second + 20, struct.pack(">I", 1)),
                             (second + 36, bytes(4)), (second + 40, bytes(4))):
            with self.subTest(field=field), self.assertRaises(Malformed):
                read_tzif(data[:field] + value + data[field + len(value):])
        with self.assertRaises(Truncated):
            read_tzif(header(b"2", 0, 1, 0xffffffff))
        for data in (header(b"4", 0, 1, 1), header(b"2", 0, 1, 1, leap=1),
                     header(b"2", 0, 257, 1), header(b"2", MAX_TRANSITIONS + 1, 1, 1),
                     fixture(names=b"-00\0DST\0"), bytes(MAX_BYTES + 1)):
            with self.subTest(size=len(data)), self.assertRaises(Unsupported):
                read_tzif(data)

    def test_indicators(self):
        # Both headers include indicator arrays. Skip the obsolete arrays in full.
        header_bytes = header(b"3", 0, 1, 4, flags=1)
        block = header_bytes + struct.pack(">iBB", 3600, 0, 0) + b"CET\0"
        prefix = block + b"\x01\x01" + block
        self.assertEqual(read_tzif(prefix + b"\x01\x00\n\n").offsets, (3600,))
        for bad in (b"\x02\x00", b"\x00\x01", b"\x01\x02"):
            with self.subTest(flags=bad), self.assertRaises(Malformed):
                read_tzif(prefix + bad + b"\n\n")
