# Reading local clocks across a transition

Use Unix seconds for UTC instants and signed seconds east of UTC for offsets.
For a caller-supplied table, give the initial offset and all changes in UTC
order. Its last offset continues indefinitely. A named zone has an explicit
coverage limit when it contains transitions.

Run these examples from the repository root. The named zone example uses Python 3 and a host zoneinfo file. The last example needs a local `rattle-dataframe` checkout passed to [dataframe/run.sh](dataframe/run.sh).

```sh
./run example
./run examples/resolve.rt
./examples/tzif/run.sh
./examples/dataframe/run.sh ../rattle-dataframe
```

## Repeated times

[quickstart.rt](quickstart.rt) calls [`to_local`](../src/lib.rt) across a 30-minute backward shift. From initial offset `3600`, a transition at UTC `7200` sets offset `1800`. UTC `5400` yields local `9000` with offset `3600`, and UTC `7200` yields local `9000` with offset `1800`. A backward shift repeats wall-clock seconds, so keeping only the local number loses order. Keep the offset or the UTC second beside each value.

## Inverse conversion

[resolve.rt](resolve.rt) calls [`resolve_local`](../src/lib.rt) from initial offset `3600`, moving back to `1800` at `7200` and forward to `2700` at `14400`. Local `9000` returns `[5400, 7200]` across the fold. Local `10800` returns `[9000]`. Local `16200` returns `[]` because `14399` ends at `16199` and `14400` jumps to `17100`, skipping `16200` through `17099`. The example verifies each returned UTC second with `to_local`.

## Choosing among candidates

`resolve_local` returns all representable UTC matches, earliest first. For multiple matches, apply an explicit caller rule such as comparing a stored offset, choosing earliest or latest intentionally, or asking the user. For `[]`, reject the skipped reading or adjust it explicitly. Invalid table order fails first, and when every match falls outside `i64` the call reports overflow.

## Named zones

[tzif/run.sh](tzif/run.sh) passes `/usr/share/zoneinfo/America/New_York` to
[the extractor](../tools/tzif.py) and compiles the generated `load_zone()`
together with [tzif/main.rt](tzif/main.rt). Provide a different path to the
same zone as the first argument if necessary. The file must cover March
and November 2024 in its explicit transitions.

The example calls `zone.resolve_local_in(local, first, last)` for two New York
readings. Each search covers one UTC day, including both endpoints. The
10 March spring change skips 02:30. On 3 November, 01:00 gives UTC
`[1730610000, 1730613600]`. Both instants convert back to local `1730595600`.
Searching only from UTC `1730613600` would return the second reading alone.
An empty result is specific to the chosen window. A request crossing the end
of explicit coverage fails with `ZoneError::OutsideRange`.

The extractor follows [RFC 9636, Section 3](https://www.rfc-editor.org/rfc/rfc9636.html#section-3).
It checks both header sizes and counts, skips the old 32-bit block, and
decodes the 64-bit transition times, type indices and signed offsets. It
checks the type records, designations, indicator arrays and footer framing.
The older block’s contents are outside this check. Files with transitions
use only the explicit intervals, regardless of the footer rule. A file with
no transitions and an empty footer uses type zero everywhere. A transition-free
file with `UTC0` or `GMT0` also works if its only type has the matching name,
zero offset and no daylight saving.

- `Truncated` indicates an incomplete header, block or footer.
- `Malformed` covers invalid counts, references, order, flags or framing.
- `Unsupported` covers versions outside v2 and v3, leap seconds, unspecified
  `-00` types, and other nonempty footers on files without transitions. The extractor
  accepts at most 1 MiB per file, 256 types and 4,096 transitions per block.

Run `./run test` for the Rattle tests and
`python3 -B -m unittest discover -s tests -p test_tzif.py` for the parser.
The parser fixtures are synthetic and include a cut at every byte boundary.

## Timestamp columns

[dataframe/main.rt](dataframe/main.rt) applies Lord Howe Island’s April and October 2024 changes to five timestamp values. The initial offset is 39,600 seconds east of UTC. The two transitions cover the example dates only.

| UTC second | Local second | Change |
| --- | --- | --- |
| 1712415599 | 1712455199 | Last second before the clocks move back |
| 1712415600 | 1712453400 | Thirty minutes repeat |
| Missing | Missing | Preserve the null |
| 1728142199 | 1728179999 | Last second before the clocks advance |
| 1728142200 | 1728181800 | Thirty minutes skipped |

Keep the UTC column to sort events chronologically. Use the local column to display readings and group them by wall-clock time.
