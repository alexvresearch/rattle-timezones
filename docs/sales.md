# Replay a local sales report

The store closes its books at midnight in New York. The same 12 orders
produce seven rows whether you use Time Zones alone or let Query group
the dates. One order has no timestamp. Another has a timestamp but no
amount. They test different parts of the report.

## With Time Zones alone

Start from the repository root on `main`. The standalone
[program](../examples/local_sales.rt) converts a nullable batch of UTC
instants, formats the local dates and counts the orders in each group.
It uses only Time Zones and the standard library.

Convert to local time before taking the calendar date. The program
keeps that year, month and day and sets the clock fields to zero.
`DatePattern` checks for midnight when it reads back a formatted date.
This step labels a group. It never changes the original instant.

```sh
sh examples/verify_sales.sh
```

The script compares the complete output to the [expected rows](../examples/query/expected.txt).
In particular, it counts both orders placed during the repeated hour,
and the sale one second before the Unix epoch belongs to December 31.

## With Query

Use a local Query clone containing the revision below. The
[Query guide](query.md) explains the SQL and the handling of invalid
readings. This command checks the standalone result, runs the SQL
version and compares both outputs byte for byte.

```sh
sh examples/verify_sales.sh ../rattle-query
```

The script reads `examples/local_sales.rt` from your checkout. It takes
the libraries and SQL example from Git archives in a temporary directory.
It never changes the selected branches or fetches missing objects.
A shallow clone may lack the commits listed below. Use a checkout
that includes them.

## Compatibility

| Input | Pinned value | What it controls |
| --- | --- | --- |
| [Time Zones](https://github.com/alexvresearch/rattle-timezones/commit/a7d1709fe8db0da5173b1e23a82bf44476d8fd04) | `a7d1709` | Library, zone rules and the optional day adapter |
| [Query](https://github.com/alexvresearch/rattle-query/commit/7e799a3d619044114d38f7288bf315352e6bfc7c) | `7e799a3` | SQL dates, aggregation and ordering |
| [Zone data](../tools/database.txt) | IANA 2026f, rearguard | Both reports use `America/New_York` |
| [Rattle](https://github.com/anthropics/rattle/commit/3237c1496bb7566637d2bacf51c67d8c984d4e56) | `3237c14` | Compiler source revision documented for the image |

The pinned Docker image is
`ghcr.io/rattle-tools/rattle@sha256:63a26ab8cb51849f2247d9e47f4b2af3a6fcb786e558e908f761bcdba9cdddc8`.
The new examples require a checkout that includes them. The 0.1.1
release predates these examples.

| Compiler configuration | Standalone report | With Query |
| --- | --- | --- |
| Pinned Linux x86-64 container under translation on Apple M4 Pro | Seven rows matched | All bytes matched |
| Native Linux x86-64 with AVX2 | Available to run, unverified here | Unverified here |
| Locally built compiler on Linux x86-64 | Unverified here | Unverified here |

To check another installation, use the [compiler setup](install.md),
then run the same commands. For a source build, set `RATTLE_SOURCE`
to the absolute path of your compiler checkout.
Compare both outputs to the fixture before relying on a new build.

## Check the contracts

Use the two proof targets separately in a checkout of the pinned
Time Zones library. The first checks the core library. The second
checks the optional day adapter against Query.

```sh
./run prove
sh examples/query/run.sh prove ../rattle-query
```

The adapter contracts cover date keys, nulls and the first failed
conversion. The demonstration programs compile with `--unproved`.
Their output comparisons test these particular sales and SQL results.
