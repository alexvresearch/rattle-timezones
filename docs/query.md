# Count sales by local date with Query

Two orders arrive an hour apart on November 1, 2026. The local clock reads
01:30 in New York. A report that deduplicates the clock readings loses
an order. A report by UTC date can also move the last sale of a shift
into the next day.

The [example](../examples/query/main.rt) keeps the original UTC seconds.
It resolves the store's zone once, converts each instant to a local
calendar date, then passes that date column to Query. These are whole
Unix seconds. Convert other units explicitly before calling the adapter.

## Run the report

From the root of a Time Zones checkout that includes this example,
use a local clone of [Query](https://github.com/alexvresearch/rattle-query)
containing [the pinned revision](https://github.com/alexvresearch/rattle-query/commit/7e799a3d619044114d38f7288bf315352e6bfc7c).
Follow the [installation guide](install.md) for the compiler.

```sh
sh examples/query/run.sh run ../rattle-query
sh examples/query/run.sh prove ../rattle-query
```

The script exports the pinned files to a temporary directory. Your Query
branch and local edits stay in place. The ordinary Time Zones library has
no Query dependency.

For the Docker proof, give the VM room for the compiler and its cache.
The script uses temporary files in memory. With less than 8 GiB of disk
space available inside the container, it also copies the image’s build
cache into memory. That copy used about 7 GiB here. Close other heavy
builds first if memory is tight.

## Build the day column

```rust
let zone = Zone::named("America/New_York").unwrap();
let dates = daykeys::column(&zone, &utc).unwrap();
```

The optional [daykeys library](../examples/query/daykeys/src/lib.rt)
accepts a slice of nullable UTC seconds. Its output is a Query
`Date` column called `local_day`. Add it to the sales table beside the
amount in cents. Query handles the grouping.

```sql
SELECT local_day, COUNT(*) AS orders, SUM(cents) AS cents
FROM sales
GROUP BY local_day
ORDER BY local_day NULLS LAST
```

In the [seven output rows](../examples/query/expected.txt), March 8
and November 1 each show three orders totaling 600 cents. The spring
jump skips 02:00. Both occurrences of 01:30 in autumn count. An order
with no timestamp stays in the null group. An order with no amount
still contributes to the count.

## Choose how to handle local input

If the source gives clock readings, call `daykeys::resolve` first.
Each reading is a local second as described in the [guide](README.md).
Use `Choice::Only` to flag a skipped or repeated reading for review.
For a repeated reading, `Choice::Earliest` takes the first instant and
`Choice::Latest` takes the last. For a gap, the former shifts the
reading forward and the latter shifts it backward by the size of the gap.
Keep the resolved UTC instant if the order of events matters. `resolve`
applies the zone choice. The date range check happens when converting
that instant to a day for Query.

`day` returns a signed day number relative to January 1, 1970. It rounds
down, so the second before local midnight at the epoch belongs to day
−1. Query accepts years 1 through 9999. Overflow or a day outside this
range gives `LocalError::Range`. The batch functions stop at the first
error and count rows from zero, including nulls.

## Check the results

The adapter contracts specify how `days` applies the scalar operation
in input order, how `column` converts those keys into Query dates and
how `resolve` reports conversion failures. The example checks the
actual SQL output against the fixture using the bundled IANA 2026f
rules. To compare with Python's installed New York rules and SQLite,
run the independent calculation.

```sh
python3 examples/query/reference.py | diff -u examples/query/expected.txt -
```
