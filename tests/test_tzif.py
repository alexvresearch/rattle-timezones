"""Public loader tests using small synthetic TZif files."""

import struct
import unittest

from tools.tzif import MAX_BYTES, MAX_TRANSITIONS, Malformed, Truncated, Unsupported, read_tzif


def header(version, times, types, chars, *, leap=0, flags=0):
    return struct.pack(">4sc15x6I", b"TZif", version, flags, flags, leap, times, types, chars)


def fixture(version=b"2", times=(-2208988800, 2208988800), indices=b"\x01\x00",
            offsets=(-18000, -14400), names=b"STD\0DST\0", footer=b"\n\n"):
    # The obsolete block deliberately disagrees with the 64-bit data.
    legacy = header(version, 0, 1, 1) + struct.pack(">iBBB", 42, 0, 0, 0)
    records = b"".join(struct.pack(">iBB", v, i, i * 4) for i, v in enumerate(offsets))
    return (legacy + header(version, len(times), len(offsets), len(names))
            + b"".join(struct.pack(">q", t) for t in times)
            + indices + records + names + footer)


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
