#!/bin/sh
# Source from the registered shell's -c command so $0 keeps its selected path.
run_proof() {
    set -eu
    case "$0" in
        /*) ;;
        *) echo "proof requires an absolute shell path" >&2; exit 2 ;;
    esac
    case "$1" in
        filemap-inventory|harness-projections)
            exec "${TBOOK_PYTHON:-python3}" -I -S -B -X pycache_prefix=/dev/null \
                .chrono-harness/verification/proof-python.py "$1" "$0" -ec "$2" ;;
        *) echo "unknown proof operation: $1" >&2; exit 2 ;;
    esac
}
