#!/bin/sh
set -eu
# Supply a shell function at the only external command boundary.
docker() {
    for last do :; done
    case "$1" in
        build)
            [ "$*" = "build --quiet -" ] || exit 82
            read -r base
            case "$base" in 'FROM debian:bookworm-slim@sha256:'*) ;; *) exit 83 ;; esac
            chinese=false
            while read -r line; do
                case "$line" in
                    COPY*|ADD*) exit 84 ;;
                    *latex-cjk-chinese-arphic-gbsn00lp*) chinese=true ;;
                esac
            done
            [ "$chinese" = true ] || exit 89
            if [ "$status" = 83 ]; then return 83; fi
            printf 'sha256:fixture\n' ;;
        run)
            [ "$*" = "run --rm -i --network=none --read-only --user=65534:65534 --cap-drop=ALL --security-opt=no-new-privileges --pids-limit=32 --cpus=1 --memory=512m --memory-swap=512m --ulimit=cpu=30:32 --ulimit=fsize=16777216:16777216 --ulimit=core=0 --tmpfs=/work:rw,noexec,nosuid,nodev,size=64m,mode=700,uid=65534,gid=65534 --workdir=/work --entrypoint=/usr/bin/env sha256:fixture -i PATH=/usr/bin:/bin /usr/bin/timeout -k 5 60 /bin/sh -ec $last" ] || exit 85
            case "$last" in
                *'cat > note.tex'*'openin_any=p'*'CJKutf8'*'CJK@addcmap'*'tracinglostchars=3 '*'{CJK}{UTF8}{gbsn}'*'pdflatex -no-shell-escape'*'$setup\\input{note.tex}'*'qpdf --check'*'cat note.pdf'*) ;;
                *) exit 86 ;;
            esac
            read -r source
            [ "$source" = 'one input' ] || exit 87
            printf 'PDF output'
            return "$status" ;;
        *) exit 88 ;;
    esac
}
run_compiler() (
    . .github/solution-paper.sh
)
for status in 0 1 83 124 137; do
    result=0
    output=$(run_compiler <<EOF
one input
EOF
    ) || result=$?
    [ "$result" -eq "$status" ] || exit 1
    if [ "$status" = 83 ]; then [ -z "$output" ] || exit 1
    else [ "$output" = 'PDF output' ] || exit 1; fi
done
printf 'Docker isolation, input, output and failure propagation passed\n'
