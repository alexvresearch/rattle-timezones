#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
mkdir -p .work
work=$(mktemp -d .work/tzif.XXXXXX)
trap 'rm -f "$work/main.rt"; rmdir "$work"' EXIT
zone=/usr/share/zoneinfo/America/New_York
if [ "${1-}" = "--future" ]; then
    shift
    python3 tools/tzif.py "${1:-$zone}" --years 2040 2041 > "$work/main.rt"
    cat examples/tzif/future.rt >> "$work/main.rt"
else
    python3 tools/tzif.py "${1:-$zone}" > "$work/main.rt"
    cat examples/tzif/main.rt >> "$work/main.rt"
fi
./run "$work/main.rt"
