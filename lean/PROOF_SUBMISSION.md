# Exact-target proof submission: human and AI template

Choose one ready target from this paper. Read its complete statement, source and
mathematical value in `lean/targets.json` and the exact proposition in
`lean/targets/TARGET_ID/Target.lean`. Work with your editor, your own AI, or both;
submit an ordinary Git pull request to this paper repository. Shared-request
registration is optional for independent paper targets. For Lean4Human topics,
choose the proof repository using the [formalization skill](skills/lean4human-formalize/SKILL.md). Mathesis discovers paper targets and original proof evidence in its
global task pool and contribution leaderboard.

## Prepare and submit

Sync your fork to the paper repository's current protected `main`. Clone
your fork as the push remote and use the paper repository as `origin` for
the registered worktree and setup. Replace capitalized values with the real
URLs and target ID. Stop if a command fails or the two commits differ.

```sh
git clone --origin fork --branch main YOUR_FORK_URL paper-proof
cd paper-proof
git remote add origin PAPER_REPOSITORY_URL
git fetch origin main
git remote set-head origin main
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
mise trust
mise run harness-setup
test -z "$(git status --short)"
```

Keep the primary checkout clean. From there, follow
[Managed proof worktrees](../.chrono-harness/USAGE.md#managed-proof-worktrees)
to start a fresh `feature/proof-check` tree with scheduled maintenance off.
Keep the start receipt. Before editing, verify that the exact path is
active with `git_observation.enrollment_match` true. If the policy is missing,
ask the topic maintainer to upgrade it. Keep the original checkout and stop
if enrollment or protection cannot be verified.

```sh
cd "$work"
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
```

Use this task tree for all proof commands. Keep the checkout active through
the PR and any corrections. After everyone has finished, return to the
primary checkout for the documented `finish` handoff and one `maintain` run.

With the paper's pinned native CLI already available, run:

```sh
mathesis-proof-harness paper-prepare . TARGET_ID
```

Preparation creates a linked editor workspace at `lean/.proof-work/TARGET_ID/`
with the native editor instructions, the proposition worksheet and the local
environment files. Use the topic repository’s `lean/PROOF_SUBMISSION.md` when
submitting the PR.
Edit `lean/proofs/TARGET_ID/Solution.lean`; the workspace's `Solution.lean` links
to that same file. Rerun preparation after adding helper roots. Optional local
Lean commands are printed by preparation; local compilation issues no CI receipt.

The CLI is optional. Without it, create `lean/proofs/TARGET_ID/Solution.lean`
directly with your editor or AI and use the trusted PR check. The
[native CLI setup](https://github.com/the-omega-institute/mathesis/blob/develop/sdk/proof-harness/README.md#optional-native-cli-for-paper-workspaces)
explains how to build at the paper's exact `harness_revision`. GitHub's browser
editor is another optional way to edit these same files.

```lean
import Target

theorem wishpool_solution : wishpool_target_prop := by
  -- Replace this unfinished body with the complete proof.
  sorry
```

For a disproof, declare `wishpool_disproof : ¬ wishpool_target_prop` instead.
If line two of `Target.lean` starts with `-- mathesis-named-answer-v1:`,
define `wishpool_answer : wishpool_answer_type` in the solution and prove
`wishpool_solution : wishpool_answer_spec wishpool_answer`. Use an explicit
answer whose dependencies satisfy the target's declared restrictions, including
dependencies reached through helpers.
[Named-answer contract](https://github.com/the-omega-institute/mathesis/blob/cf9d775bf15aa5f62dc9b0f89fcf0de95401c122/sdk/proof-harness/README.md#named-answers-to-open-questions)

若 `Target.lean` 第二行以 `-- mathesis-named-answer-v1:` 开头，请在
`Solution.lean` 中定义 `wishpool_answer : wishpool_answer_type`，并证明
`wishpool_solution : wishpool_answer_spec wishpool_answer`。答案须明确给出，
答案及其辅助声明的依赖都须满足目标登记的限制。

Helpers belong under `lean/proofs/TARGET_ID/Modules/`; a helper at
`Modules/Helpers/Bounds.lean` is imported as `Helpers.Bounds`. Submit one target
per PR, including all helpers needed by the proof. Do not leave `sorry`, proof
holes or new axioms. Keep source, target, registry, dependencies and workflow
policy fixed. Changes to those require the owner's separate maintenance route.

In staging topics, the first solution PR may also include one [solution paper](../docs/layer-lean4human/SOLUTION-PAPER.md).
Stage only `paper/note.tex` in addition to the Lean files. After the first solution
lands, use a new PR from current `main` changing only that file. Link the original
solution and receipt and keep the contributor and license declarations. The
proof checklist below applies to PRs that change Lean.

Enable Actions in your fork. Review the diff, stage the intended proof files and
push your branch:

```sh
git diff -- lean/proofs/TARGET_ID/
git add lean/proofs/TARGET_ID/Solution.lean
# If used, also stage the intended .lean files under this target's Modules/.
git diff --cached --stat
git diff --cached
git commit -m "feat(proof): prove TARGET_ID"
git push fork HEAD:refs/heads/feat/lean-proof
```

Use the same push command for corrections. Open **Paper target contribution**
in your fork’s Actions tab. Choose the run
for the branch and commit you pushed and open its **Fork proof precheck** job. If you enabled Actions after the push, select
**Run workflow** and choose that branch. Read the failed Lean step to fix a
rejected solution, then push the correction. The container limits each
check to 5 GiB of memory, 2 CPUs and 128 processes. If a large computation such as a
`decide +kernel` certificate exceeds these limits, split it into smaller lemmas.
Once the precheck succeeds, open a PR against the topic’s registered default
branch. Only the topic’s formal check produces the proof receipt.

If you opened a PR early, wait for the precheck to pass on your latest commit.
Then close the old PR and open a new one from the same branch, or click
**Reopen pull request** on the closed PR to keep its discussion. The topic
looks up the fork run on GitHub automatically. If the topic’s base has advanced, sync your branch with the
upstream default branch, then push and check the new run.

Use the commit summary as the PR title. For a disproof, use
`feat(proof): disprove TARGET_ID`. Keep the title within 100 characters by shortening the
description of a long target. The topic checks the PR title and source branch
against its [contribution conventions](../CONTRIBUTING.md).

Read **Mathesis paper proof** on the PR's current head. The check has no job
log. Its verdict is the check's title, for example “Exact paper target proved”,
and the original `proof-output/receipt.json` is in the run's
`paper-proof-<PR number>-<attempt>` artifact. A rejection is actionable:
read its linked workflow and original receipt/log, fix the proof in the same PR,
and read the new head's check. If the base target or policy changed, update from
the protected branch before retrying. A previous head's green check is insufficient.

## Text rules checked before Lean runs

Before Lean starts, the checker reads `Solution.lean` and every helper as plain
text. A match fails the proof even when Lean accepts the file. The scan does not
parse Lean, so comments, doc comments and strings count too. The feedback reads
`forbidden construct: <word>`, `commands and quoted identifiers are forbidden`
or `imports must be a single allowed module per line`.

In `Solution.lean`:

- None of these may appear as a whole word: `axiom`, `constant`, `opaque`,
  `sorry`, `sorryAx`, `admit`, `implemented_by`, `extern`, `unsafe`, `macro`,
  `macro_rules`, `notation`, `syntax`, `elab`, `elab_rules`, `initialize`,
  `init`, `builtin_init`, `builtin_initialize`, `set_option`, `run_cmd`,
  `run_tac`, `run_elab`, `run_meta`, `by_elab`, `eval_expr`, `attribute`,
  `declare_syntax_cat`, `export`, `namespace`, `section`, `end`. No word may
  contain `skipKernelTC`. A word is a run of letters, digits and underscores, so
  `Fin.init` matches `init` and “a constant function” in a comment matches
  `constant`, while `initial` and `append` match nothing.
- The characters `#`, `«` and `»` and the text `eval%` may not appear anywhere.
  A Markdown heading in a doc comment or a mention of `#print axioms` fails.
- Every line that contains the letters `import` must be exactly
  `import Module.Name` for an allowed module. The word “important” in a comment
  fails.
- The file has `import Target` on its own line and is at most 1 MB. For a
  proposition, declare exactly one of `theorem wishpool_solution` and
  `theorem wishpool_disproof`. For a named answer, define `wishpool_answer`
  and declare `theorem wishpool_solution`.

Helpers under `Modules/` may use `namespace`, `section` and `end`, and may
contain `#` inside comments as long as the file has no string literal. The rest
of the word list, the `«`, `»` and `eval%` rule and the import-line rule apply
to them, comments included. A helper may not contain the names
`wishpool_solution`, `wishpool_disproof` or `wishpool_target_prop`.

To keep helper names apart in `Solution.lean`, give them dotted names such as
`theorem Bounds.upper …`, or move them to a helper module. Because `set_option`
is rejected, each declaration has to elaborate under Lean's default limits,
including the default `maxHeartbeats`. Split a heavy computation into smaller
lemmas.

## Use a theorem from trureturing

The default proof environment uses Mathlib. To enable official trureturing for one proof, put `-- trureturing-ref: dev` on the first line of `Solution.lean`. You can replace `dev` with another official branch, tag or full commit. Import each upstream module on its own line in the solution or a helper. The fork precheck records the resolved commit, and the topic checks the submitted proof against that same commit.

This example proves Euclid’s lemma for natural numbers. The admitted target says that when a prime divides a product, it divides at least one factor. The solution imports one D5 module and uses the OmegaMath definition of primality that the module brings into scope. [Upstream theorem](https://github.com/the-omega-institute/trureturing/blob/8ec9d308d732c0a05e77de302dd3a39139443d17/D5/S3/Arith/EuclidLemma.lean)

```lean
-- trureturing-ref: dev
import Target
import D5.S3.Arith.EuclidLemma
theorem wishpool_solution : wishpool_target_prop :=
  fun p a b hp h => D5.S3.Arith.EuclidLemma.euclid_prime_dvd_mul (Omega.Nat.prime_def.mpr hp) h
```

The upstream theorem has to state exactly the target. When `Target.lean` restates an upstream definition under its own name, the two are different constants and applying the theorem directly fails with a type mismatch. First prove in the solution that the restated definition equals the upstream one, by induction through the defining equations for a recursive definition, and then transfer the theorem. [A merged solution with such a bridge](https://github.com/lean4human/L4H-20261210-061948-F5E8-Rule30Rule22MersenneSignPattern/blob/main/lean/proofs/proposition/Solution.lean)

To reproduce the verified run, replace `dev` with `8ec9d308d732c0a05e77de302dd3a39139443d17` on the first line. The original fork input includes the full target and solution. [Linux verification](https://github.com/the-omega-institute/mathesis/actions/runs/47692429437)

## Copy to your own AI

> Work on this paper’s TARGET_ID. First apply lean/skills/lean4human-formalize/SKILL.md
> to choose where to develop the proof. Read lean/targets.json, its source
> locator, lean/targets/TARGET_ID/Target.lean and the installed standards.
> Explain what must be proved and which admitted facts may be used. Complete
> lean/proofs/TARGET_ID/Solution.lean and optional helpers in that target's Modules
> directory. Preserve the exact target, source, environment and trusted CI. Use
> wishpool_solution for the exact proposition or wishpool_disproof for its
> negation. For a named-answer target, define wishpool_answer and prove
> wishpool_solution for that answer. Submit no sorry, proof holes or new axioms. Review the complete Git
> diff and report actual checks and remaining failures. A local check or an AI's
> statement of success is not a trusted proof receipt. Open an ordinary proof PR
> only when authorized by the contributor.

## Copy to the proof PR description

The contributor confirms they license their original contributions under CC BY 4.0 in the PR body. Record any third-party sources and applicable licenses. The PR author completes the declaration. [Content contribution terms](../PROJECT.md#content-contribution-terms)

```text
Target ID:
Direction: proof / disproof
Exact target digest (lean/targets.json):
Proof idea and helper files:
Checks actually run (or "trusted CI pending"):
Source/target/environment/workflow changes: none
Remaining limitations, if any:
Third-party sources and licenses, if any:
- [ ] I have the rights to license my original contributions in this proof PR under CC BY 4.0. I grant that license and have identified any incorporated third-party material and its license.
```

- [ ] Changes are limited to this target's `Solution.lean`, optional `Modules/**/*.lean` and, for a first solution in staging, optional `paper/note.tex`.
- [ ] The declaration has the full fixed proposition or its exact negation.
- [ ] Every helper is included; no target/policy edits, holes or new axioms.

These three items are what you can confirm when you open the PR. Reading the
head's **Mathesis paper proof** outcome comes after submission and needs no tick.
Editing a description that contains a workflow run link starts the trusted
checks again.

### Participating agents / 参与 Agent

For an Agent-assisted proof, update, issue, review or comment, follow the repository’s [chrono-harness work-event instructions](../AGENTS.md#collaborationgithub-agent-identity). Put each participant’s concrete work in the original body, for example who checked the target or completed the proof. Each agent uses its existing work event to report its runtime tool and confirmed model for its own action. If a tool, model or role cannot be confirmed, stop before submitting. Read back the original PR body after posting or correcting it. Cite the proof receipt for the mathematical result.

在证明 PR、更新、Issue、评审和评论的原正文中说明每位参与者的具体分工，例如谁完成了证明、谁核对了命题。每个 Agent 按本仓 AGENTS.md 的 chrono-harness 工作事件记录自己的工具和运行时可确认的模型。有一项无法确认时，先停止该次参与。提交或更正后读回原正文。数学结果以原证明回执为准。

## What the trusted CI standard requires

| Check | Actual success / meaningful failure |
| --- | --- |
| Exact trusted input | The base registry, original source blob, fixed target bytes/digest, environment and checker pin bind repository, PR, contributor, base/head and input digest. A stale or changed binding fails. |
| Submission scope | One ready target and its proof/helpers, with an optional staging paper on first submission. A follow-up paper alone earns no new proof credit. A proof mixed with a target, source, dependency, workflow or other target edit fails planning. A maintenance-only green check has no proof shard and awards no proof credit. |
| Restricted execution | The trusted base workflow reads candidate Git objects as data. It runs Lean without credentials in a resource-limited container with a read-only root filesystem and writable scratch space. It drops all capabilities and prevents privilege escalation. Network isolation is optional. Candidate scripts and workflows never execute on the host. |
| Required proof checks | Lean 4 must compile the submission. The checker must match the exact proposition or its negation and allow only permitted standard axioms. A wrong type, `sorry`, a new axiom, [forbidden syntax or imports](#text-rules-checked-before-lean-runs) or a missing container or checker blocks acceptance. |
| Optional checks | The default build omits a second Lean kernel replay and NanoDa. The extra examples are disabled by default. Report a pass only when the same run attempt records that the check ran and succeeded. The presence of `kernel.log` alone does not establish replay. |
| Original evidence | Preserve `plan.json`, `receipt.json`, `kernel.log`, actual workflow/run/attempt and artifact digest. The publisher validates and retains the original assets at `paper-proof-pr-<number>-<head>`; another target/head's receipt cannot substitute. |
| Contribution and credit | A conforming proof needs no repeated mathematical approval. Mathesis consumes the preserved original evidence, attributes the actual contributor and applies existing eligibility/deduplication rules. A green badge alone is not the evidence or a promise of a ranked point. |

For an `open-question`, the verified outcomes are `proved` or `disproved`. A
verified negation of a `written-result` is `source-conflict`: evidence for owner
investigation, not a positive proof of the written result. An infrastructure
failure or pending publication is not a mathematical refutation. Preserve the
original run/attempt; use the existing receipt workflow's recovery input rather
than replacing original proof evidence. Automatic merge, when enabled, still
follows the paper's strict branch gates and happens after evidence preservation.
Tests, fixtures, replays and ineligible self-work do not gain new competitive
points. Existing request aliases retain their original completion/credit rules.

## Worked proof and failures (synthetic; no research credit)

For the harness's existing sample target `∀ n : Nat, n + 0 = n`, a complete
solution is:

```lean
import Target
theorem wishpool_solution : wishpool_target_prop := by
  intro n
  exact Nat.add_zero n
```

`theorem wishpool_solution : True := by trivial` proves the wrong proposition
and must fail even though it elaborates. Leaving `sorry` must fail; adding an
axiom must fail; changing `Target.lean` to make a proof work must fail planning.
The `paper-self-test` step checks synthetic examples such as the correct proof
and the wrong-type proof. It runs only on eligible non-PR runs when
`vars.ENABLE_PAPER_FIXTURES == 'true'`. Leave it disabled for Lean4Human.
Each submission still needs its own target check and original proof receipt.

### 使用 trureturing 定理

题仓默认使用 Mathlib。在本题 `Solution.lean` 的第一行写 `-- trureturing-ref: dev`，即可为这份证明启用官方 trureturing 的 `dev` 分支。也可以将 `dev` 替换为官方分支、标签或完整提交 SHA。把要用的模块导入本题解答或辅助文件。Fork 预检解析上游提交，题仓正式验证使用同一提交。要复验旧证明，可填入原始证明计划中的完整 SHA。上面的欧几里得引理示例只需导入 `D5.S3.Arith.EuclidLemma`，其中用到的素数定义来自 OmegaMath。[完整解答](#use-a-theorem-from-trureturing)

中文：从与题仓受保护的 `main` 同步的 Fork 开始，按上方命令把题仓设为
`origin`，把 Fork 设为 `fork`。在干净主检出按[工作树指南](../.chrono-harness/USAGE.md#managed-proof-worktrees)
新建工作树，保持定时维护关闭。若按旧指南装过定时器，请先按[停用步骤](../.chrono-harness/USAGE.md#disable-an-existing-timer)处理该克隆。
保留创建回执，核对工作树路径、提交和登记相符，状态为 `active` 后再进入工作树。
保留原件，旧题仓缺少配置时先由维护者升级。所有编辑器和任务都结束且成果已保全后，
回主检出执行 `finish` 交接。交接成功后手动运行一次 `maintain`，核对清理报告。

选择一个已就绪的目标，阅读完整命题、用途和原始来源。可使用自己的
编辑器或 AI，修改该目标的 Solution.lean 和 Modules 辅助证明文件，向题仓提交普通 PR。
预发布题仓的首解 PR 还可附一份自足的 UTF-8 文件 `paper/note.tex`，最大 256 KiB。
首解合入后补稿，从当前 `main` 另开只改该文件的 PR，引用原解答和回执，保留署名和许可。无需先去上游认领；浏览器编辑器只是可选工具。
PR 作者在正文确认对原创贡献采用 CC BY 4.0，并列出纳入的第三方材料及其许可。[内容共创协议](../PROJECT.md#内容共创协议)

提交前注意检查器的文本规则：它在运行 Lean 之前按词扫描 `Solution.lean`，
注释也算。`namespace`、`section`、`end`、`constant`、`init`、`set_option`、
`attribute`、`notation`、`export` 等词，任何 `#` 字符，以及含有 `import`
字样却不是单独一条导入的行（例如注释里的 important），都会导致预检失败。
[完整列表](#text-rules-checked-before-lean-runs)

题仓必须用 Lean 4 编译解答，核对证明的目标恰好是原命题或其否定，并检查所用公理是否在许可范围内。
容器不带凭据，根文件系统只读，临时工作区可写。容器移除全部 Linux 权能，禁止提权，
限制为 5 GiB 内存、2 个 CPU 和 128 个进程，不强制断网。

默认构建关闭 NanoDa 和二次 Lean 内核回放。额外样例 `paper-self-test` 只在符合条件的
非 PR 运行中且 `vars.ENABLE_PAPER_FIXTURES == 'true'` 时执行，Lean4Human 保持关闭。
仅有 `kernel.log` 不能证明执行过回放。未执行的检查不能记为通过。
Fork 预检和样例结果都不能代替当前提交的正式证明回执。

查看当前提交的 Mathesis paper proof 正式检查，核对同一次运行、同一次尝试的
`plan.json`、`proof-output/receipt.json` 和 `proof-output/kernel.log`。
失败后在同一 PR 修正。贡献归属和榜单资格按现有规则处理。
