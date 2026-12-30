#!/bin/sh
# stdin is one validated Git blob. Only a successful exit authorizes stdout.
set -eu
image=$(docker build --quiet - <<'DOCKERFILE'
FROM debian:bookworm-slim@sha256:8fc23199a66929a35c183c2592c022cd5a99f07fd512fc0e1b9cee4b7329fe2c
RUN apt-get update -o APT::Update::Error-Mode=any && \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      texlive-latex-extra lmodern qpdf latex-cjk-chinese \
      latex-cjk-chinese-arphic-gbsn00lp && rm -rf /var/lib/apt/lists/*
DOCKERFILE
)
docker run --rm -i --network=none --read-only --user=65534:65534 \
    --cap-drop=ALL --security-opt=no-new-privileges --pids-limit=32 \
    --cpus=1 --memory=512m --memory-swap=512m --ulimit=cpu=30:32 \
    --ulimit=fsize=16777216:16777216 --ulimit=core=0 \
    --tmpfs=/work:rw,noexec,nosuid,nodev,size=64m,mode=700,uid=65534,gid=65534 \
    --workdir=/work --entrypoint=/usr/bin/env "$image" -i PATH=/usr/bin:/bin \
    /usr/bin/timeout -k 5 60 /bin/sh -ec '
    cat > note.tex
    export HOME=/work TMPDIR=/work openin_any=p openout_any=p
    export SOURCE_DATE_EPOCH=946684800 FORCE_SOURCE_DATE=1
    # Keep pdfTeX Unicode maps for all fonts. CJKutf8 would add a second
    # /ToUnicode entry to each Chinese font, which qpdf rejects.
    setup="\\RequirePackage{CJKutf8}\\makeatletter\\let\\CJK@addcmap\\@gobble\\makeatother"
    # Keep spaces in mixed names and fail instead of dropping missing glyphs.
    setup="$setup\\tracinglostchars=3 \\AtBeginDocument{\\begin{CJK}{UTF8}{gbsn}}\\AtEndDocument{\\end{CJK}}"
    for pass in 1 2; do
        pdflatex -no-shell-escape -no-parse-first-line -no-mktex=tex -no-mktex=tfm \
            -no-mktex=pk -halt-on-error -interaction=batchmode -jobname=note \
            "$setup\\input{note.tex}" </dev/null >engine.log 2>&1 ||
            { echo "pdflatex failed on pass $pass" >&2; exit 1; }
        if grep -Eq "runsystem\\(.*disabled|open(in|out)_any" note.log engine.log; then
            echo "Disallowed TeX operation" >&2
            exit 1
        fi
    done
    qpdf --check note.pdf >check.log 2>&1 || { echo "Invalid PDF" >&2; exit 1; }
    qpdf --json --json-key=qpdf note.pdf >objects.json 2>check.log
    if grep -Eq "\"/(JavaScript|JS|Launch|AA|RichMedia|EmbeddedFiles|SubmitForm|ImportData)\"" objects.json; then
        echo "Active PDF content" >&2
        exit 1
    fi
    cat note.pdf'
