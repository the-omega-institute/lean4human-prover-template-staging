# Book repository maintenance tools

The Chrono Harness index describes the components and links to their development repositories and examples. [Chrono Harness for users and developers](https://github.com/chrono-harness/chrono-harness-main)

Use `main` for both development and stable releases. This repository selects `cache`, `ci`, `diagnostics`, `distribution`, `harness`, `host-bootstrap`, `host-release`, `inputs`, `instructions`, `judge-ci`, `judge-cost`, `judge-filemap`, `judge-mixed`, `judge-projects`, `registration`, `judge-routes`, `judge-workflow`, `pr`, `test-git`, `worktree` and `verus`.

[Organization contribution guidelines](https://github.com/chrono-harness/chrono-harness-instructions/blob/dev/docs/contributing.md)

On first checkout, run `mise trust` and `mise run harness-setup`. The default installation policy is `stable`, so each installation selects the latest stable release of each tool. The [website contract](../PROJECT.md) protects both Copier answers in this template. For a one-time override, run `CHRONO_TOOL_CHANNEL=preview mise run harness-setup` to install the latest preview of each selected organization tool. You can also use `stable` or an exact `v` tag. Run setup without the override to restore the repository's choices. Book CI installs the tools selected for each job. The Books template publisher checks its installation and host binding on Ubuntu when it publishes a tag. [Pinned recipes](../.config/mise/conf.d/chrono-harness.toml)

Refresh the root guide with `mise run harness-setup`. In `.chrono-harness/rules.json`, select rule IDs using `all` with optional `exclude`, `only` with `include`, or `off` to disable inheritance.

Run `mise exec -- chrono-pr pr-reminders` to view local reminders. Run `mise exec -- chrono-pr pr-status --pr NUMBER --head-sha SHA` to query GitHub for an exact PR candidate.

First setup reads the current checkout's `origin` and default branch. The Books template updates its shared files from the official source using Copier 9.19.1. This template selects English. The selected tag and host settings are in `.chrono-harness/template-answers.yml`. Downstream book repositories receive the managed manifest through `./tbook template update`. [Official Copier source](https://github.com/chrono-harness/chrono-harness-copier/tree/0b5037f2cf8ee42df59c5b2ea3994b7a18ebfaac) · [Template upgrade guide](../docs/UPGRADING.md)

## Native checks in Lean4Human topics

The root setup installs the stable Chrono tools. Linux x86_64 and macOS arm64 use configuration schema 5 and judge registry schema 2. Installation verifies the published SHA-256 digests. Native checks capture the tool versions and file digests at run time. The separate [Mathesis layout check](../README.md#set-up-a-workspace) uses the pinned Runner in `lean/engineering`.

If a topic still uses schema 4, its maintainer must migrate the platform configurations, both judge registries, workflow migrations, tool recipes and CI registration together before using the current stable tools. Preserve the topic's origin, both repository bindings, target registry, proofs and publication history. Setup alone does not migrate a topic. Review the [migration record](https://github.com/the-omega-institute/lean4human-prover-template/issues/166) for the tested revisions.

### Managed proof worktrees

Use a trusted primary checkout on the topic's protected `main`. For a fork,
follow [Prepare and submit](../lean/PROOF_SUBMISSION.md#prepare-and-submit)
to bind setup to the topic. On older topics, the maintainer must first land
the compatible host configuration, [cleanup policy](cleanup.json), worker
pin and file registrations through a template upgrade. Keep the target,
proof, repository bindings and original receipts in place. A local copy of
the policy cannot enroll an old topic.

Keep scheduled maintenance off. After setup, go straight to `start` on a
new clone. Worktree registers each checkout for cleanup without a background
service. Updating the template leaves previously installed timers running.
If you followed the old instructions, [disable this clone's timer](#disable-an-existing-timer).

Choose an unused name and physical destination under the primary's parent.

```sh
work="$(dirname "$(pwd -P)")/proof-check"
mise exec -- chrono-worktree start --host-root . --config .chrono-harness/worktree.json \
  --kind feature --name proof-check --path "$work"
mise exec -- chrono-worktree require-common-dir --anchor . --path "$work"
mise exec -- chrono-worktree status --host-root . --path "$work"
```

Stop on any error. Keep the original plan and path for [enrollment recovery](https://github.com/chrono-harness/chrono-harness-worktree/blob/v0.5.0/README.md#resume-a-failed-enrollment).
Read the status receipt's `worktree_status.worktrees` row for that exact
path. Require `work_state` and `cleanup_state` both `active`, `physical_present`,
`git_registered` and `git_observation.enrollment_match` all true, and
`error` null. Compare its branch and HEAD to the start receipt and the topic.
Active checkouts do not expire by age. Native operations use
leases. Keep your editor's checkout active until every reader, editor and
background process has stopped.

After the commit is preserved and all users have finished, run
`mise exec -- chrono-worktree finish --path "$work"` from the primary. Save
the terminal receipt. After a successful handoff, run
`mise exec -- chrono-worktree maintain --host-root .` once from the primary.
This checks all enrolled worktrees in the clone for handoff, identity,
leases and ancestry on `main`. Read the report for the exact path to confirm
removal. Branches remain. Preserve and investigate retained work, including
unmerged commits and undeclared outputs.

For policy changes that require integration evidence, use `--kind integration` and a distinct name and path. Worktree records the role at creation. A feature branch uses `delivery` and an integration branch uses `integration`. Keep existing work if an older checkout recorded a mismatched role. Start a new worktree from the corrected default branch and reapply the change there without editing the original receipt.

Run setup in the new worktree and commit the intended change before running `mise exec -- .chrono-harness/bin/chrono-harness check`. Keep the recorded origin with that worktree. A successful installation alone provides no verdict on a change.

The Linux and macOS configurations register tools, runtimes and unresolved inputs for each operation. On macOS, the proof operations use clang, ld and the SDK from the selected Xcode installation. Maintainers can use `DEVELOPER_DIR` to select a different installation of the same toolchain. The platform configuration registers the SDK name, members and links. The runtime snapshot records the paths actually resolved.

#### Disable an existing timer

Only use this step for a clone where you installed the old two-hour timer.
After all handoffs, match the original install receipt to this primary clone
and its `chrono.worktree` label prefix. Save the receipt's `target` as `TARGET`.
Run the following command from that primary checkout.

```sh
mise exec -- chrono-worktree host-maintenance-uninstall --host-root . --label-prefix chrono.worktree
```

Require a successful uninstall with `status=uninstalled`. If the identity
is uncertain or the uninstall fails, stop and keep the receipts.

Use the saved value in place of `TARGET` below. These queries can exit
nonzero when the timer is off. Check the actual message and stop if the
service manager is unavailable. On macOS, `launchctl print TARGET` must
report that the specific service cannot be found. On Linux, confirm that
`systemctl --user is-active TARGET.timer` reports `inactive` and
`systemctl --user is-enabled TARGET.timer` reports `disabled` or that the
unit file is missing. Leave other clones' services alone.

## Book development environment

From the book repository root, run `mise -E books exec python node -- ./tbook doctor` to install Python and Node on demand and check the current environment. The mise development environment selects Python 3.12.x and Node 22.x and reuses their installation directories. To use another supported Python, for example 3.13, run `mise -E books exec python@3.13 -- ./tbook template list --json`. If a project virtual environment exists, `./tbook` prefers `.venv/bin/python`. Set `TBOOK_PYTHON` to select a specific interpreter.

## From a change to downstream adoption

In a book workspace, run `mise run harness-check --list` to see changed paths, FILEMAP dependencies and selected tests. By default, the scope runs from the branch point with `origin/main` to the working tree, including uncommitted files. Use `--base <ref>` to select a baseline. Run `mise run harness-check` to execute the selected book tests and, in the template repository, to check the managed manifest and generated setup scripts.

On a fixed commit with registered provenance, run `.chrono-harness/bin/chrono-harness check --unit book` for native checks on ordinary manuscript changes. Both platforms call the book repository's registered Python entry point directly. To check the local machine against all registered inputs, run `.chrono-harness/bin/chrono-harness check`. CI uses the same entry point with `--unit book` or `--unit publication`. The corresponding `.chrono-harness/state/<unit>/check.json` records the actual baseline, candidate commit, judge state and test results. Checks select the configuration for the operating system and architecture and record actual tool versions and verify required inputs. Ordinary book operations on macOS use the Python selected by `./tbook`, require Python 3.11 or later, and report the actual version and path on standard error. Exact replay for a native proof verifies the interpreter and runtime libraries against its tool registration. [Platform configuration](config.json)

The Books publisher installs and verifies the bound host on Linux in its own tag workflow after checking the manifest. That job compares the setup and Copier projections. The native file-checks workflow assigns only book and publication units. Ordinary books run their registered FILEMAP checks independently. Before starting the publishing runtime, Linux native file checks verify the two parents of the PR merge tree, the working tree, the installed CI workflow and the registered required checks. When those match, the required `Check` for the same merge commit selects and runs Python unit tests, browser regressions, visualization suites and template layer manifest checks. The other registered file-check operations continue in their normal paths. Pushes, manual file checks, local runs, macOS verification and PRs whose provenance cannot be confirmed run selected tests through their original entry points.

Start a contribution branch from the latest `origin/main` and open a PR. GitHub file checks use the branch creation record to obtain the first published commit, creation time and target branch at that time, then verify the two parents of the PR merge commit. After a change lands, the judges verify the landing using the successful runs for its PR and the actual push range. If provenance is missing, ambiguous or older than the repository allows, the detector or workflow judge reports the relevant evidence. Open the `Template file checks` run to inspect each unit and the aggregate result.

On the first default-branch push in a repository created with GitHub's template generator, the native inventory can use the generating template commit as its baseline. It verifies the template repository, its default branch at creation, the successful source check and the identical Git tree. The standalone job records the source commit and run. If GitHub reports no generating template or the source tree has no matching successful check, the job runs the parentless inventory. A failed GitHub query is recorded in the job evidence.

For a default branch push or a manual check with two explicit commits, the template distributes the selected visualization and tool browser tests across GitHub Actions jobs. The `check` job verifies the native collection result and the reports from the assigned jobs. The workflow retains the original reports for one day. For a manual run, enter the full `base` and `candidate` commit IDs. For a first inventory with no parent, set `initial=true` and leave the baseline empty. First inventories, branch creation and older candidates use the native check from that checkout.

The template ships `.chrono-harness/FILEMAP.json`. Downstream repositories can register their own files in `filemap.project.json` in the same directory, or maintain several `filemap.*.json` files by team. The registration judge reads these files at each Git endpoint. Run `mise run harness-check --list` to see missing registrations, stale paths and selected checks. [Migration and examples](../docs/UPGRADING.md#下游文件登记)

Open a PR with `mise exec -- chrono-pr pr-open` and verify the candidate with `pr-status` as shown above. After merge and deployment, run `mise run harness-accept --pr <number>` to verify the landed commit, deployment to Pages, and the native file checks when the bound PR policy requires `check`. Use the existing tag workflow to release the template. After a downstream update PR lands, add `--release vX.Y.Z` to compare the installed template manifest at that commit with the upstream tag and verify asset digests against the Release cache manifest. The command writes evidence links to standard output. It exits nonzero when a matching run is missing, versions differ or the original check failed.

The Pages queue can coalesce waiting releases. If a commit's deployment run was canceled or completed with deployment skipped, first run `git fetch origin main` to obtain the full history. Then pass `--pages-sha <full deployed SHA>` to the same acceptance command. That SHA must come from a successful push deployment on the same branch and contain the landed PR commit. The deployment must retain the PR's changed files. A later frozen lock can cover a PR when it preserves every declaration record changed by that PR. The pins before the PR, at landing, and at deployment must form a sequence of equal commits or verified descendants. When you specify a release version, the command requires the original changed files and verifies the version, manifest and assets. It reports the original run and the deployment that superseded it separately.
