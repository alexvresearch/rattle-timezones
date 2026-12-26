"""Write a TZif v2 file for a short daylight period around leap day."""

from struct import pack
import sys


# With no explicit transitions, both blocks contain just the same two types.
header = pack(">4sc15x6I", b"TZif", b"2", 0, 0, 0, 0, 2, 8)
types = pack(">iBBiBB", 0, 0, 0, 3600, 1, 4)
block = header + types + b"STD\0DST\0"
sys.stdout.buffer.write(block + block + b"\nSTD0DST,59/0,J61/1\n")
