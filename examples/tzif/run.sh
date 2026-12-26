#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
mkdir -p .work
work=$(mktemp -d .work/tzif.XXXXXX)
trap 'rm -f "$work/main.rt"; rmdir "$work"' EXIT
python3 tools/tzif.py "${1:-/usr/share/zoneinfo/America/New_York}" > "$work/main.rt"
cat examples/tzif/main.rt >> "$work/main.rt"
./run "$work/main.rt"
