#!/bin/sh
# Replay the same sales report with one library, or compare it to Query.
set -eu
case $# in
    0) peer= ;;
    1) peer=$(CDPATH='' cd "$1" && pwd -P) ;;
    *) echo "Usage: $0 [path/to/rattle-query]" >&2; exit 2 ;;
esac

root=$(CDPATH='' cd "$(dirname "$0")/.." && pwd -P)
pin=a7d1709fe8db0da5173b1e23a82bf44476d8fd04
stage=$(mktemp -d)
stage=$(CDPATH='' cd "$stage" && pwd -P)
trap 'rm -rf "$stage"' EXIT

# Use the same rules, compiler settings and adapter for both reports.
if ! GIT_ALLOW_PROTOCOL='' GIT_NO_LAZY_FETCH=1 git --no-replace-objects -C "$root" archive \
    --format=tar "$pin" -- run toolchain.sh MODULE.bazel BUILD.bazel src specs proofs examples/query > "$stage/consumer.tar"; then
    echo "Time Zones commit $pin is required locally" >&2
    exit 1
fi
tar -xf "$stage/consumer.tar" -C "$stage"
cp "$root/examples/local_sales.rt" "$stage/examples/"
cd "$stage"

./run examples/local_sales.rt > standalone.txt
diff -u examples/query/expected.txt standalone.txt
if [ -n "$peer" ]; then
    sh examples/query/run.sh run "$peer" > grouped.txt
    diff -u standalone.txt grouped.txt
fi
cat standalone.txt
