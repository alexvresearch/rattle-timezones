#!/bin/sh
# Keep Query out of the regular Time Zones build and both source trees clean.
set -eu

usage() {
    echo "Usage: $0 run|prove /path/to/rattle-query" >&2
    exit 2
}
[ "$#" -eq 2 ] || usage
case "$1" in run|prove) mode=$1 ;; *) usage ;; esac
peer=$(CDPATH='' cd "$2" && pwd -P)
root=$(CDPATH='' cd "$(dirname "$0")/../.." && pwd -P)
. "$root/toolchain.sh"

pin=7e799a3d619044114d38f7288bf315352e6bfc7c
stage=$(mktemp -d)
stage=$(CDPATH='' cd "$stage" && pwd -P)
trap 'rm -rf "$stage"' EXIT
# Use only committed library inputs. A missing object must not trigger a fetch.
if ! GIT_ALLOW_PROTOCOL='' GIT_NO_LAZY_FETCH=1 git --no-replace-objects -C "$peer" archive \
    --format=tar --prefix=query/ "$pin" -- MODULE.bazel BUILD.bazel src specs proofs > "$stage/query.tar"; then
    echo "Query commit $pin is required locally in $peer" >&2
    exit 1
fi
tar -xf "$stage/query.tar" -C "$stage"

# Stage a Time Zones module so //:timezones resolves here. Bazel can write
# its lock file in this temporary directory even for a source-built compiler.
app=$stage/timezones
mkdir -p "$app/examples/query/daykeys"
cd "$root"
cp -R MODULE.bazel BUILD.bazel src proofs specs "$app/"
cp -R examples/query/daykeys/BUILD.bazel examples/query/daykeys/src \
    examples/query/daykeys/proofs examples/query/daykeys/specs "$app/examples/query/daykeys/"
cat >> "$app/MODULE.bazel" <<'MODULE'

bazel_dep(name = "rattle_query", version = "0.3.0")
local_path_override(module_name = "rattle_query", path = "../query")
MODULE
cd "$app"

if [ "$mode" = prove ]; then
    if [ -n "${RATTLE_SOURCE-}" ]; then
        prove_from_source //examples/query/daykeys:daykeys
    else
        COPYFILE_DISABLE=1 tar -cf "$stage/proof.tar" -C "$stage" timezones query
        # Bazel updates access times even for cache hits. Let it use the
        # image cache on a writable layer, with a RAM copy on small disks.
        docker run --rm -i --network none --cap-drop ALL --platform linux/amd64 \
            --tmpfs /tmp:exec,mode=1777,size=12g \
            --tmpfs /home/ubuntu/.cache:exec,mode=1777,size=8g "$image" sh -ec '
            work=$(mktemp -d)
            cd "$work"
            tar --no-same-owner --warning=no-unknown-keyword -xf -
            cd timezones
            cp "$RATTLE_HOME/cache/MODULE.bazel.lock" .
            cp -R "$RATTLE_HOME/cache/repo" "$work/repo"
            cache=$RATTLE_HOME/cache/disk
            available=$(df -Pk / | tail -1 | tr -s " " | cut -d" " -f4)
            if [ "$available" -lt 8388608 ]; then
                cp -R "$cache" "$work/disk"
                cache=$work/disk
            fi
            exec bazel --batch build --jobs=1 --repository_cache="$work/repo" \
                --disk_cache="$cache" \
                --noremote_upload_local_results --override_module=rattle="$RATTLE_HOME/rattle" \
                //examples/query/daykeys:daykeys
        ' < "$stage/proof.tar"
    fi
    exit
fi

cp "$root/examples/query/main.rt" examples/query/
COPYFILE_DISABLE=1 tar -cf "$stage/run.tar" -C "$stage" query/src timezones/src \
    timezones/examples/query/daykeys/src timezones/examples/query/main.rt
with_rattle sh -ec '
    tar --no-same-owner --warning=no-unknown-keyword -xf -
    set -- build --unproved --crate-name app --output "$PWD/app" \
        --library-crates core,os,access,heap,global,alloc,std
    for dep in core os access heap global alloc std; do
        set -- "$@" "$dep=$RATTLE_HOME/lib/std/$dep/$dep.rti"
    done
    example=$PWD/timezones/examples/query
    rattle "$@" "timezones=$PWD/timezones/src/lib.rt,core,os,std" \
        "query=$PWD/query/src/lib.rt,core,os,std" \
        "daykeys=$example/daykeys/src/lib.rt,core,os,std,timezones,query" \
        "app=$example/main.rt,core,os,std,timezones,query,daykeys" >&2
    exec timeout -k 3s 120s "$PWD/app"
' < "$stage/run.tar" > "$stage/actual.txt"
diff -u "$root/examples/query/expected.txt" "$stage/actual.txt"
cat "$stage/actual.txt"
