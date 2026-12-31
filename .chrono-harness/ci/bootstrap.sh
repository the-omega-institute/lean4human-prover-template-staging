#!/bin/sh
set -eu

# The generated workflow runs on ubuntu-24.04. Local setup already provides mise.
if ! command -v mise >/dev/null 2>&1; then
    : "${RUNNER_TEMP:?install mise to use the checks locally}"
    # Each CI job has its own runner temp directory at the same absolute path.
    manager_dir="$RUNNER_TEMP/template-mise"
    mkdir -p "$manager_dir"
    (
        download=$(mktemp "$manager_dir/.mise.XXXXXXXX")
        trap 'rm -f "$download"' 0
        curl --fail --silent --show-error --location \
            https://github.com/jdx/mise/releases/download/v2026.12.13/mise-v2026.12.13-linux-x64 \
            --output "$download"
        printf '%s  %s\n' \
            5f60bd854e7d8c8d48554dd4e15e10d62225755413b1e8fd3a08eebff482acdf "$download" | sha256sum -c -
        chmod 700 "$download"
        mv -f "$download" "$manager_dir/mise"
    )
    export PATH="$manager_dir:$PATH"
    printf '%s\n' "$manager_dir" >> "${GITHUB_PATH:?missing Actions path file}"
fi

bin=.chrono-harness/bin
mkdir -p "$bin"
# Only the executables declared as host-local entry points need links.
case "$(uname -s)-$(uname -m)" in
    Linux-x86_64) platform=linux-x86_64 ;;
    Darwin-arm64) platform=macos-aarch64 ;;
    *) echo 'Unsupported installation platform.' >&2; exit 1 ;;
esac
config=$(jq -er --arg platform "$platform" '.platforms[$platform]' .chrono-harness/config.json)
profile=$(jq -er '.standalone_profile' .chrono-harness/ci/github.json)
programs=$(jq -ers '[.[0].tools[].program, (.[1].policy.tools // {} | .[])] | unique[] | select(startswith(".chrono-harness/bin/"))' "$config" "$profile")
# Use the host's actual executable bindings. Verus also needs its pinned Rust sysroot.
hosted=false
if [ "$#" -eq 0 ] && [ "${GITHUB_ACTIONS:-}" = true ]; then
    hosted=true
    while IFS= read -r program; do
        name=${program#"$bin"/}
        case "$name" in
            */*|""|.|..) echo "Invalid registered tool path: $program" >&2; exit 1 ;;
            mise) continue ;; # The checked manager is already available above.
            verus) set -- "$@" rust http:verus ;;
            *) set -- "$@" "http:$name" ;;
        esac
    done <<EOF
$programs
EOF
    mise trust
    if [ "$#" -gt 0 ]; then mise install "$@"; fi
fi
while IFS= read -r program; do
    case "${program#"$bin"/}" in */*|""|.|..) echo "Invalid tool path: $program" >&2; exit 1 ;; esac
    name=${program##*/}
    if [ -e "$program" ] && [ ! -L "$program" ]; then
        echo "A file already occupies the registered tool path: $program" >&2
        exit 1
    fi
    if [ "$name" = mise ]; then
        installed=$(command -v mise)
        if [ "$installed" -ef "$program" ]; then continue; fi
        installed=$(cd -P "$(dirname "$installed")" && pwd)/mise
    else
        if [ "${1:-}" = --installed ]; then
            selected=$(mise ls --current --json "http:$name")
            if [ "$(printf '%s\n' "$selected" | jq -er 'length')" = 0 ]; then continue; fi
        fi
        installed=$(mise which "$name")
    fi
    ln -sfn "$installed" "$program"
done <<EOF
$programs
EOF
if [ -n "${GITHUB_PATH:-}" ]; then
    if "$hosted"; then
        printf '%s\n' "$PWD/$bin" >> "$GITHUB_PATH"
    else
        mise bin-paths >> "$GITHUB_PATH"
    fi
fi
