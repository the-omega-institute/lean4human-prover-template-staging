# Mathesis paper repository layout

This is the single layout contract, enforced by `mathesis check` in the
layer consistency workflow. A selected paper has exactly four zones:

| Zone | Paths | Writer |
|---|---|---|
| 1 · Paper record | `paper.json`, `CITATION.cff`, `paper.pdf`, `source.archive`, `manuscript/`, `formalization/nodes.json`, `LICENSES/`, `.mathesis/`, optional `versions/` | The Mathesis publisher imports frozen files. `.mathesis/generated.json` is the unchanged catalog manifest; `.mathesis/book.json` is the integration mapping. Paper-sync maintains the sole statement comparison record, either `.mathesis/REVIEW.md` or `.mathesis/review.json`. A migrated collection retains immutable version snapshots with the separate collection-history inventory described below. |
| 2 · Content | One selected book at `books/<slug>/`: `book.toml`, `zh/`, `en/`, `figures/`, `viz/`, `films/`, `slides/`, `assets/`. The two optional upstream references may also be present. | Author or preparing agent. The slug is `paper.json`'s work id. A shorter slug requires a nonempty `short_slug_reason` in the book mapping. Persist empty media directories with `.gitkeep`, as fill does. |
| 3 · Machinery | Upstream `template.toml` managed paths and installed layer managed paths | Template/layer maintainers, through `tbook template update`. Excluded namespaces are not permission to add local files: `docs/project/` and local skills are outside this layout. Managed files must be listed in the corresponding template manifest. |
| 4 · Repository front | `README.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `LICENSE`, `PROJECT.md`, `site.toml`, `trureturing.lock.json`, `template.d/` | The host owns its README until the publisher selects a catalog paper and generates its front. Maintainers configure the remaining front through the existing publisher and template interfaces. `template.d/` contains only installed layer configurations and manifests. |

An optional author-owned `lean/` directory is available to selected papers and
standalone proof workspaces. Install it with the [native setup](HARNESS.md),
which calls the existing core proof harness. In a standalone workspace, the
installed `lean/targets.json` file establishes layout ownership without catalog
publication metadata. Registry presence establishes no target admission, source
correspondence, proof truth or publication readiness. Its two exported
workflows, `paper-proof.yml` and `paper-publish.yml` under `.github/workflows/`,
belong to that paper. The proof area and these workflow files stay outside the
template and frozen publisher manifests. The namespaced `lean/engineering/`
tool selection is also paper-owned; it does not replace upstream book machinery.
See [the contribution guide](CONTRIBUTE.md).

An unselected repository with an installed target registry and the
`template.d/lean4human.toml` layer and manifest may also keep the portal's
regular `problem.json` file at the root as a zone 4 input. The topic owns
this file. The ordinary size and file restrictions apply. Its presence
grants no source admission or proof credit.

No other root entry is allowed. Git administrative data and ignored local
build/dependency directories are working files, not a fifth committed zone.
The root Chrono Harness setup and checks write ignored local tool links in
`.chrono-harness/bin/`, a PR binding, and generated check state in
`.chrono-harness/state/`. Git-tracked entries in these locations and unregistered
siblings under `.chrono-harness/` still receive the layout checks.
The checker inspects tracked files **and unignored new files**, including files
that are tracked despite an ignore rule. It rejects unknown empty directories
too. A repository without `paper.json` has no selected catalog paper: no paper
record or public book is required. The pinned upstream `example-monograph`
and `example-primer` books remain available for local reference. List each
present reference in `site.toml [books].hide`. The legacy `"example-*"`
pattern also works when the selected slug does not begin with `example-`.
Fill preserves the references, sets their exact hide entries, and publishes
only the selected book. Without an installed target registry, check also
rejects proof-area and proof-workflow additions. Installing the standalone
harness leaves the catalog unselected and its target registry empty.
`check --complete` requires a selected paper.

## Ownership and generated front

Every frozen record file must be listed in `.mathesis/generated.json` and match
its SHA-256. The manifest cannot claim content, machinery or arbitrary paths.
Only the manifest itself, book mapping and one comparison record are additional
record files, plus the publisher's optional `.mathesis/collection-history.json`
when migrating an existing collection. Never rehash frozen files to bless local edits.

The collection-history record has schema `mathesis.collection-history.v1`, the
same `work`, the full original `source_commit` and a `sha256` map for every
retained `versions/vN/` file. These are the collection publisher's existing
snapshots, preserved byte for byte. They may include original PDF and source
archives; they cannot contain symlinks or unlisted additions. The layer checks
their inventory separately from the current paper projection and copies them
unchanged to the same public version URLs. The original root PDF and language
reading addresses are retained too. A root source download is copied only when
the current projection declares an original archive; an extracted `manuscript/`
without `original_path` does not supply archive bytes. The same-version
`versions/vN/publication/paper.json`, verified through this inventory and matching
the current work and version, may supply the renamed repository address for
`site.toml [site].repo`. The current projection remains unchanged; this alias
only selects publication routes and the existing exact request registrations.
Historical files never establish current claim coverage, new receipts or
leaderboard credit.

The catalog currently hashes its minimal `README.md` too. Preserve those bytes
as the README prefix, then append the deterministic layer repository guide.
`check` verifies the prefix against the unchanged catalog hash and the complete
guide against its generator. The guide supplies site and per-language reading
links, source slides and visualizations, comparison/status links and this zone
map. The catalog prefix retains title, original authors, abstract, DOI, licence,
Mathesis page and public formalization status. `mathesis front` refreshes only
the selected paper's generated front. Install and update migrations preserve
the README in a host without `paper.json`. Zenodo preparation exports the original catalog prefix,
so the frozen upload bytes continue to match the catalog manifest.

With mapped results, keep exactly one comparison record. Markdown uses one row
per book result under `| Result | Verdict | Compared declaration | Commit | Scope |`;
the first four cells must match `book.json`. JSON uses a `results` object keyed
by book result id, with `comparison_verdict`, `compared_public_gid`,
`comparison_commit` and a nonempty `scope`. Store a concise mathematical scope
comparison here, never transcripts or evidence dumps. This check validates
record consistency, not the mathematical judgment or Lean membership itself.

## Source files and working output

Commit no logs, validation dumps, evidence archives, handoff notes, one-off
scripts or built output anywhere. Preparation run records belong in the
workflow run or an external workspace. The machine-readable rules below name
forbidden directories and filename patterns. Recognized machinery source files
and frozen publisher imports may have historical names such as `evidence.py` or
`manuscript/verify.py`; they are source, not new preparation debris. Size and
built-output limits still apply to machinery. Author figure generators and
their canonical SVGs are content, as required by upstream; rendered PDF/EPUB,
video, archives and presentation binaries are outputs. No file may exceed
2 MiB, except `paper.pdf`, `source.archive` and frozen files under `manuscript/`.
The proof harness allows up to 32 MiB for `lean/targets.json`.

## Upgrades and migration to 0.5.0

Paper repositories upgrade with **`tbook template update`**, never by git-merging
the template. Upstream `docs/UPGRADING.md` §1 and `TemplateConfig.protects` /
`plan_update` in `tools/tbook/template.py` exclude repository-owned `books/`
from synchronization. The restored example directories therefore remain the
pinned local fixtures while template and layer machinery updates proceed.
Updates also preserve the layout of existing papers without the references.

The 0.5.0 migration previews `mathesis tidy --dry-run` and refreshes the
selected paper's front. The preview leaves repository-owned work in place.
Run `mathesis tidy --apply` once to move violations into a newly created archive
**outside** the repository (or choose an external `--archive`). Dry-run writes
nothing. Both modes show the same plan. Tidy preserves the selected book and
all paper-record files, even when they violate a rule, and reports the repairs
their owners must make. Tidy preserves the two upstream references and reports
layout violations for owner repair. Other extra books remain protected except
for legacy `example-*` directories, which tidy moves to the external archive.
Tidy also preserves the paper's proof area and workflows and the machinery
listed in template manifests. It never renames a
book, changes hashes, rewrites claims or creates a review. Before archiving
`docs/project/`, paper-sync must condense any statement review into the sole
`.mathesis/REVIEW.md`. Rerun check after the publisher/author repairs. Repeating
tidy on a clean tree changes nothing.

## Executable rules

The checker reads this JSON block; do not duplicate these lists in code.

```json
{
  "record_files": ["paper.json", "CITATION.cff", "paper.pdf", "source.archive", "formalization/nodes.json"],
  "record_directories": ["manuscript", "LICENSES"],
  "history_directories": ["versions"],
  "record_metadata": [".mathesis/generated.json", ".mathesis/book.json", ".mathesis/REVIEW.md", ".mathesis/review.json", ".mathesis/collection-history.json"],
  "catalog_front": ["README.md", "CHANGELOG.md", "CONTRIBUTING.md"],
  "front": ["README.md", "CHANGELOG.md", "CONTRIBUTING.md", "LICENSE", "PROJECT.md", "site.toml", "trureturing.lock.json", "template.d"],
  "content": ["book.toml", "zh", "en", "figures", "viz", "films", "slides", "assets"],
  "reference_books": ["example-monograph", "example-primer"],
  "empty_media": ["figures", "viz", "films", "slides", "assets"],
  "forbidden_directories": ["docs/project", "validation", "evidence", "artifacts", "logs", "handoffs", "run-records", "__pycache__"],
  "forbidden_filenames": ["*.log", "*.jsonl", "*.pyc", "*.tmp", "*.bak", "*.template-new", "*handoff*", "validation-*", "validation_*", "validation.*", "evidence-*", "evidence_*", "evidence.*", "run-record*", "run_record*", "one-off*", "one_off*", "prepare-*.py", "audit-*.py"],
  "built_suffixes": [".pdf", ".epub", ".pptx", ".mp4", ".mov", ".zip", ".tar", ".gz", ".tgz", ".aux", ".toc", ".synctex"],
  "local_only": ["build", "_site", ".cache", ".venv", "node_modules", "__pycache__", ".DS_Store", ".chrono-harness/bin", ".chrono-harness/pr.json", ".chrono-harness/state", "theme/generated", "theme/slides/styles/backdrop.jpg", "theme/slides/styles/backdrop.json"],
  "size_limit": 2097152
}
```
