#!/bin/sh
set -eu
umask 077
unit=signalforge-worker.service
held=/run/signalforge-massive-paper-recovery/worker-held
helper=/usr/local/libexec/signalforge/massive-paper-recovery.py

recover_worker() {
    if [ -e "$held" ]; then
        /usr/bin/systemctl start "$unit"
        /usr/bin/systemctl is-active --quiet "$unit"
        rm -- "$held"
        printf '%s\n' 'Restored regular Signal Forge worker'
    fi
}

test "$#" -eq 1
if [ "$1" = restore ]; then
    recover_worker
    exit
fi

runtime=${SIGNALFORGE_RUNTIME_DIR:?Set the paper runtime directory}
release=${SIGNALFORGE_RELEASE_DIR:?Set the pinned worker checkout}
release_sha=${SIGNALFORGE_RELEASE_SHA:?Set the pinned worker commit SHA}
study=${SIGNALFORGE_KRONOS_STUDY_DIR:?Set the New York evening cohort directory}
private=${SIGNALFORGE_PACKET_DIR:?Set the local licensed staging directory}
adapter=${SIGNALFORGE_ADAPTER_FILE:?Set the reviewed Massive adapter path}
adapter_sha=${SIGNALFORGE_ADAPTER_SHA256:?Set the reviewed Massive adapter SHA-256}
cd "$runtime"
target=$(TZ=America/New_York /usr/bin/date +%F)
day_dir=$private/$target
packet=$day_dir/massive-exact-trade-date.json

run_sidecar() {
    operation=$1
    shift
    "$@" /usr/sbin/runuser -u signalforge -- "$release/.venv/bin/python" -BI "$helper" "$operation" \
        --env-file "$runtime/.env" --release "$release" --expected-source-sha "$release_sha" \
        --source-db "$runtime/data/signalforge.sqlite" \
        --study-root "$study" --target "$target" \
        --adapter "$adapter" --adapter-sha256 "$adapter_sha" \
        --packet "$packet"
}

if [ "$1" = plan ]; then
    run_sidecar plan
    exit
fi
test "$1" = recover
run_or_skip() {
    if run_sidecar "$@"; then
        return
    else
        result=$?
        if [ "$result" -eq 78 ]; then
            exit 0
        fi
        exit "$result"
    fi
}
run_or_skip admit
if ! [ -s "$packet" ]; then
    network_end=$(TZ=America/New_York /usr/bin/date -d "$target 21:22:00" +%s)
    remaining=$((network_end - $(/usr/bin/date -u +%s)))
    if [ "$remaining" -le 0 ]; then
        printf '%s\n' 'Current exact-session fetch window ended before funded collection' >&2
        exit 1
    fi
    /usr/sbin/runuser -u signalforge -- /usr/bin/install -d -m 0700 "$day_dir"
    run_or_skip stage /usr/bin/timeout --kill-after=2 "$remaining"
fi
run_or_skip check
/usr/bin/systemctl is-active --quiet "$unit"
trap recover_worker EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP
touch "$held"
for try in 1 2 3; do
    /usr/bin/systemctl stop "$unit"
    if run_sidecar apply; then
        break
    else
        rc=$?
        if [ "$rc" -eq 78 ]; then
            break
        fi
        if [ "$rc" -ne 75 ] || [ "$try" -eq 3 ]; then
            exit "$rc"
        fi
    fi
done
recover_worker
trap - EXIT
