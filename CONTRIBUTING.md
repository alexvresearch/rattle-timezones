# Contributing to Rattle Time Zones

## Run the checks

Use Docker with Linux x86-64 and AVX2. On Apple silicon it runs under
translation. The [runner](run) pins the Rattle image and streams the source
into it. To use your own build of the compiler instead, set
[`RATTLE_SOURCE`](docs/install.md#use-a-compiler-that-you-built).

| Command | What it checks |
| --- | --- |
| `./run test` | Known answers and errors |
| `./run test-optimized` | The same programs built with `-O3` |
| `./run prove` | The proofs of the whole library |
| `./run check` | Tests, examples and proofs |
| `python3 tools/database.py check` | [data.rt](src/data.rt) is the file in the [record](tools/database.txt) |
| `python3 tools/database.py check tzdata.zi` | Building the tables twice from the IANA source gives those bytes. It needs `zic` and no network |
| `python3 tools/against_python.py` | Every built-in zone against Python's `zoneinfo`. It needs the same release in `/usr/share/zoneinfo` |
| `./run benches/speed.rt` | [Times of six tasks](benches/README.md) |

Tests, examples and benchmarks are built without proofs, and the compiler
prints a note about it. Check the exit status of `./run prove` for the library.

## Change or add something

1. Write what it returns in [specs](specs) first. Every function has a contract, without exceptions.
2. Add a known answer or an error to the [tests](tests/main.rt).
3. Update the [API reference](API.md) and the [changelog](CHANGELOG.md).

The code is plain Rattle. No file uses the Rust dialect. Don't edit
[data.rt](src/data.rt), which [database.py](tools/database.py) writes.

### A new release of the database

1. Get `tzdata.zi` in the rearguard form. Many systems have it in `/usr/share/zoneinfo`.
2. Run `python3 tools/database.py update tzdata.zi`. It builds the tables twice,
   compares the bytes, lists the names that came or went, and writes the
   [record](tools/database.txt) with the SHA-256 of the source and of the tables.
3. Run `./run check`. It proves the contracts of the new tables, such as that
   every name is unique and finds its own entry.
4. Put the release in the [changelog](CHANGELOG.md).

## Proof coverage

Every function has a proved contract, public or not. The proofs also rule out
bad indices, integer overflow, endless loops and panics.

| Part | What is proved |
| --- | --- |
| [Zones](specs/Zones.antt) | `instants` returns every UTC second at which the clock shows a reading, no other second, and each one once in order. The binary search finds the change in effect |
| [Schedule](specs/Schedule.antt) | Compare presence, each exact candidate and the policy result with metadata. Include only changed rows in source order with their original indices. |
| [Batches](specs/Batches.antt) | Scalar conversions in order, with one slot for each null or the index and cause of the first failure |
| [Ticks](specs/Ticks.antt) | Signed tick counts split into floor seconds and normalized nanoseconds. Zone conversions keep the fraction on every match and preserve the order of the whole-second results. |
| [Calendar](specs/Calendar.antt) | `DateTime::at` gives a valid date and time for every `i64`, whose seconds are that number again. Moving a date by months or years gives a real date, with the day cut to the last one of the month |
| [Rules](specs/Rules.antt) | Which of the latest scheduled start and end determines the kind of time, including ties |
| [Changes](specs/Changes.antt) | `next_change` and `previous_change` find the nearest change, or there is none that an `i64` can hold. A page has every change from its start to where the next page starts, once and in order. This holds for every zone whose rule passes `Rule::is_usual`, which all parsed rules and all files do |
| [Files](specs/Files.antt) | The bytes of a TZif file to a zone, with each error |
| [Fractions](specs/Fractions.antt) | Every successful fractional write parses back to the same value and, where supplied, the same offset |
| [Patterns](specs/Patterns.antt) | Date and local timestamp patterns report byte positions for compilation and parsing errors. Every successful write parses back to the same date and time. |
| [Texts](specs/Texts.antt) | The text of a time with an offset shows the reading at that second |
| [Zoned](specs/Zoned.antt) | Given the name and file tables, parsing checks the offset at the candidate instant and returns the zone's reading with the original name. Both whole-second and fractional text parse back to the same instant, reading, offset and exact name |
| [Names](specs/Names.antt) | For one catalog, enumeration projects the lookup keys in order. Validation checks strict byte order, nonempty names and successful lookup of every key. The 597 built-in names are proved to be in strict order, so none is there twice, and each one finds its own entry, whose file is one of the 344. That every built-in file decodes is tested. |

### What is not proved

- That the database is right about a place. It is IANA's.
- That the built-in tables match IANA's files. The `ZoneCatalog` contracts
  relate operations on the same table values. They do not identify generated
  bytes with upstream data. The public tests validate all bundled names and
  compare their lookups with `Zone::named`. [against_python.py](tools/against_python.py)
  compares every zone with Python.
- That a specification describes the calendar, a rule or the file format as
  their standards do. The same comparison tests that.
- Speed and memory. The proofs rely on the toolchain and its standard library.
