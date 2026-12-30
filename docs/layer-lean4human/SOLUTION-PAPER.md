# Solution papers in staging topics

A first proof or disproof PR can include `paper/note.tex` alongside its Lean
files. After the first solution lands, start a new PR from current `main`
changing **only** `paper/note.tex`. Cite the original PR, merge commit and
receipt, identify the writers and sources, and include the applicable license
declaration. The portal checks who can submit. A paper leaves the accepted
solution, author and mathematical verdict unchanged.

Start from the [Mathesis note](../layer-mathesis/manuscript/note.tex). Use one
self-contained, non-executable UTF-8 file of at most 262144 bytes. Keep the
bibliography inline. Omit external files, build scripts and generated PDFs.
Preview from the repository root with Docker and a POSIX shell.

```sh
sh .github/solution-paper.sh < paper/note.tex > paper.pdf
```

Keep the PDF only on exit 0. Docker builds the toolchain before reading the
manuscript. Two pdfLaTeX passes and qpdf run offline as an unprivileged user
with a read-only image, no host mounts, 64 MiB scratch space, 512 MiB RAM,
one CPU, 32 processes, 30 CPU seconds per process, a 60-second timeout and
a 16 MiB file limit. Shell escape is disabled. Treat downloaded PDFs as
contributor content even after structural checks.

Use the approved spelling in the visible author list and PDF metadata. The
compiler loads CJKutf8 with the Arphic GB Song font for Simplified Chinese.
Keep the ordinary UTF-8 note and inspect the rendered name, spaces and order
alongside the decoded PDF author field. A missing glyph stops compilation.
If the name cannot be rendered, retain the draft and report the gap. Never
shorten a name or replace it with a transliteration without author approval.

The staging App merges into protected `main`. A push changing the note runs
[Release solution paper](../../.github/workflows/layer-lean4human-solution-paper.yml).
The read-only job takes the merged Git blob and transfers only the PDF. The
write job checks the same merge, target and PDF digest, packages the original
source, then publishes the verified draft at `solution-paper-<merge SHA>`.
Use all 40 lowercase hexadecimal digits of the merge commit.

| Asset | What to check |
| --- | --- |
| `paper.pdf` | SHA-256 matches `pdf_sha256` |
| `source.zip` | SHA-256 matches `source_sha256`. Its only member is root `note.tex`, byte-identical to the merged file and matching `tex_sha256` |
| `manifest.json` | Schema `lean4human.solution-paper.v1`, topic `repository`, merge `commit` and the ready proposition’s `target_digest` from `lean/targets.json` |

A failed build publishes nothing. Rerun the original push after a transient
failure. A matching public version skips compilation. A matching draft can
receive missing assets. Conflicting tags, authors, digests or extra assets
stop the run without replacement. To correct the text, submit a new paper PR.
This workflow has no DOI or archival credentials.
