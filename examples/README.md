# Reading local clocks across a transition

Use Unix seconds for UTC instants and signed seconds east of UTC for offsets. Supply the initial offset and all transitions in the period you need, ordered by increasing UTC time. The library uses the last offset until another transition is supplied.

Run the first two examples from the repository root with `./run`. The third needs a local `rattle-dataframe` checkout passed to [dataframe/run.sh](dataframe/run.sh).

```sh
./run example
./run examples/resolve.rt
./examples/dataframe/run.sh ../rattle-dataframe
```

## Repeated times

[quickstart.rt](quickstart.rt) calls [`to_local`](../src/lib.rt) across a 30-minute backward shift. From initial offset `3600`, a transition at UTC `7200` sets offset `1800`. UTC `5400` yields local `9000` with offset `3600`, and UTC `7200` yields local `9000` with offset `1800`. A backward shift repeats wall-clock seconds, so keeping only the local number loses order. Keep the offset or the UTC second beside each value.

## Inverse conversion

[resolve.rt](resolve.rt) calls [`resolve_local`](../src/lib.rt) from initial offset `3600`, moving back to `1800` at `7200` and forward to `2700` at `14400`. Local `9000` returns `[5400, 7200]` across the fold. Local `10800` returns `[9000]`. Local `16200` returns `[]` because `14399` ends at `16199` and `14400` jumps to `17100`, skipping `16200` through `17099`. The example verifies each returned UTC second with `to_local`.

## Choosing among candidates

`resolve_local` returns all representable UTC matches, earliest first. For multiple matches, apply an explicit caller rule such as comparing a stored offset, choosing earliest or latest intentionally, or asking the user. For `[]`, reject the skipped reading or adjust it explicitly. Invalid table order fails first, and when every match falls outside `i64` the call reports overflow.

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
