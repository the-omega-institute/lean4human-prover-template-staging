# Maintaining the proof workspace

**English** · [简体中文](#简体中文)

Template maintainers must follow the [website contract v1](https://github.com/the-omega-institute/lean4human/blob/dev/spec/template-contract.zh.md). Changes require explicit user authorization for the specific PR and revision. The template repository checks the initial registry, both repository answer files, the proof and publication workflows and the guard itself. Generated topic repositories keep their normal contribution workflow.

- English is the default for documentation maintained in this repository. When editing the README or this guide, update its Chinese section and keep both language links working. The site language order is set in `site.toml`.
- The template ships with an empty `lean/targets.json`. In each downstream repository, a maintainer supplies one proposition, all its hypotheses and a precise source location that can be pinned. The maintainer registers that target `P` through Mathesis. The solution can start empty. Contributors may prove `P` or `¬ P`.
- The two upstream reference books live under `books/`. The `[books].hide` setting in `site.toml` excludes them from checks and publication. Authors can start with the Mathesis manuscript or the standalone Lean demo. [Sample manuscript](docs/layer-mathesis/manuscript/note.tex) · [Lean demo](lean/demo/)
- This repository maintains the workspace README. Generated topics inherit the installed proof workspace. The Mathesis `fill` and `front` commands generate the README for a paper repository as part of paper publication.
- `template.toml` and `template-manifest.json` record the installed Books template. The Mathesis source and manifest are in `template.d/`. Each topic repository holds its target and proof. Use `./tbook pin` to write `trureturing.lock.json`. The Mathesis installer pins the Lean workspace environment.

The workspace was originally installed from [Books v1.31.0](https://github.com/the-omega-institute/trureturing-books-template/tree/6dcdb62dce8a87f7a05541cca9382d79bdf45e16) and [Mathesis 0.8.6](https://github.com/mathesis-papers/paper-template/tree/9454665cd7b6332e2b0d43c4b161be4b7fb7c180).

## Formalization and collaboration

The shared Books instructions govern book publication. In a Lean4Human workspace, the protocol below governs Lean target preparation and proof contributions under `lean/`.

For Lean formalization, proofs, disproofs and proof repair, read and apply the topic repository’s `lean/skills/lean4human-formalize/SKILL.md` before writing Lean. Contributors who can merge into trureturing develop the proof there and call the merged result from the topic. Others develop the proof in the topic. Mathesis checks the exact target on both paths. An opted-in proof resolves the selected official trureturing revision. Fork and topic verification use the same commit. When preparing that dependency, the checker looks up the latest published trureturing compiler cache for the imported modules. Lake reuses matching artifacts and builds missing or changed modules from the pinned sources. [Select a proof revision](lean/PROOF_SUBMISSION.md#use-a-theorem-from-trureturing) · [Formalization skill](lean/skills/lean4human-formalize/SKILL.md)

| Work | Repository and acceptance |
| --- | --- |
| Shared skill or contribution protocol | Open a PR against the Lean4Human prover template’s `main`. Explain how a newly generated topic uses the change and link the selected checks. Shared Books convention changes belong in the Books template. |
| Admit or revise a proposition | Use the topic maintainer’s target workflow. Record the original source, exact statement, assumptions and Mathesis admission evidence. [Proposition worksheet](lean/PROPOSITION.md) |
| Prove or disprove an admitted proposition | Check existing issues and PRs before extended work. Coordinate overlapping proof approaches in the existing issue. Fork the topic repository and submit a PR from its protected default branch with the target’s solution and allowed Lean helpers. In staging, optionally include [one solution paper](docs/layer-lean4human/SOLUTION-PAPER.md) in that first PR or submit it alone after acceptance. Report the target, direction, checks and original Mathesis receipt when available. [Proof submission](lean/PROOF_SUBMISSION.md) |

The portal automatically merges eligible proof and disproof PRs after CI passes. Once the first one lands, its author and contributors with write access to the topic repository can submit updates. The template itself uses its ordinary contribution checks. [Topic merge rules](#merge-rules-for-proof-prs)

### Content contribution terms

Contributors license their original proof or disproof, Lean helpers and accompanying original explanation submitted in a proof PR under Creative Commons Attribution 4.0 International (CC BY 4.0). Anyone may share or adapt those contributions, including commercially. When sharing, give appropriate credit, include a link to the license, and indicate if changes were made. Proof credit in Lean4Human follows the original verified PR and receipt. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The PR author confirms the license in the PR body. Cite external papers, proofs and code. If the PR incorporates material from someone else, identify the source and applicable license, include any required notices and confirm that the terms allow its inclusion. Each contributor grants the license for the rights they control. [Proof PR instructions](lean/PROOF_SUBMISSION.md#copy-to-the-proof-pr-description)

## Merge rules for proof PRs

After using GitHub's **Use this template**, set the repository identity in the empty `lean/targets.json` and in both copies of `.chrono-harness/template-answers.yml` (at the root and under `lean/engineering/`). Check the installed layout from the repository root. This initialization applies to a fresh repository with no targets, solutions or credentials. Verify the repository and target ownership before opening proof submissions. [Setup commands](README.md#set-up-a-workspace)

Register one target as `written-result` for a result asserted by the source or `open-question` for a question posed by the source. Complete the Mathesis source review and target elaboration before marking it `ready`. The Lean4Human portal creates each topic directly from this template's `main` and checks that its initial tree matches that revision.

The topic's `.github/workflows/paper-proof.yml` runs from the protected default branch. It reads the registered proposition and environment at the base revision and verifies the submitted solution and Lean helpers. The original run preserves `plan.json`, `proof-output/receipt.json` and `proof-output/kernel.log`. The raw receipt gives the mathematical verdict for the fixed proposition. [Proof workflow](.github/workflows/paper-proof.yml) · [Submission guide](lean/PROOF_SUBMISSION.md)

For a Lean4Human topic, keep two active GitHub rulesets on `main`. **Lean4Human proof-only main** requires merge commits through pull requests and the strict **Lean4Human proof-only merge** status from the portal App. Its bypass list is empty. **Lean4Human App-only topic merges** restricts updates to `main` and grants the portal App bypass only for pull request merges.

The portal automatically submits the merge after it verifies the Lean receipt and checks the current PR, base, head and tree. It confirms the landed commit through GitHub. A publishing administrator can reconcile an archived run by sending an empty POST to `/api/v1/admin/problems/{problemId}/proof-attempts/{run}/{attempt}/merge`. The response includes the confirmed `mergeCommitSha`. [Portal merge procedure](https://github.com/the-omega-institute/lean4human/issues/133)

The first verified proof or disproof PR merged into protected `main` makes its author the topic maintainer, identified by GitHub’s numeric user ID. After that merge, the App accepts updates from the first author or someone with write, maintain or admin access to the topic repository. It closes other authors’ existing, new and reopened PRs targeting `main`. Start each update from current protected `main` and change `lean/proofs/<id>/Solution.lean` or Lean helper modules under `lean/proofs/<id>/Modules/`. The workflow reruns Lean against the same admitted proposition. The replacement proof needs its own original receipt. A workflow run that only elaborates the target yields no proof receipt. [Proof gate registration](lean/engineering/proof-gate.json)

The protected registry sets `allow_solution_updates` for Lean4Human topics. New repositories get that setting and the pinned proof and publication workflows from this template. For an existing topic, keep the App's required status enabled throughout migration. The older checker rejects the new registry field. Update the checker pin and both matching workflows before enabling `allow_solution_updates` in the protected registry. Each migration PR needs the portal App's required status. Retain the existing target, toolchain and original receipt links. Verify the workflow on the landed `main`.

This template selects Mathesis’s optional `paper-init --fork-precheck` profile when generating the two installed workflows. For a topic already using `allow_solution_updates`, enable fork prechecks after the portal recognizes the new Mathesis pin. Use a maintenance PR to update the registry pin, install the matching proof and publication workflows. The proof workflow includes the **Fork proof precheck** job. Start the next contribution from the landed default branch. Contributors with an older fork can fetch upstream and rebase their proof branch on that commit before pushing. The fork must have Actions enabled for the push to start the precheck.

For a checker upgrade, run `mathesis-proof-harness paper-init <empty-directory> <owner/repo> main <checker-commit> mathlib --fork-precheck` using the binary built from that commit. Copy the generated `paper-proof.yml` and `paper-publish.yml` into the maintenance branch and update `harness_revision` in its existing registry. Compare the generated `lean/environment/` with the topic’s environment before submitting an upgrade that keeps the same profile. Read back the maintenance merge commit and revalidate any pending proof on that base using its existing PR. Keep the original proof run, plan, receipt and kernel log together when recording the result. [Portal maintenance admission](https://github.com/the-omega-institute/lean4human/issues/508)

Lean4Human creates a topic with a `preparing` registry entry and a fixed `Target.lean`. An authorized reviewer reads the frozen manuscript and its exact Lean statement through the site review API, then submits the source proposal and a clause-by-clause audit. The site records the audit through a maintenance PR. For an existing preparing topic, first install the portal-supported checker and its generated proof and publication workflows in a maintenance PR. Keep the originally recorded source revision, manuscript digest, Lean file and target digest. Then submit the review for that topic. Once it confirms the admitted bytes and default-branch Lean elaboration, contributors can submit proofs. [Publication and review](https://github.com/the-omega-institute/lean4human/issues/213)

For the two portal pushes that freeze the manuscript and register its preparing target, the proof workflow reads the registry at the push and its parent. When it recognizes the publication, the reviewer can proceed while the workflow skips the Lean job. The final review PR and its admitted default-branch commit each run the Lean check.

The Books and Mathesis paper layers defer book, file and layout checks on draft PRs. Marking a PR ready starts these checks on the bound head.

Pages publishes a topic after a successful default-branch run of **Paper target contribution** at the admitted revision. The Pages workflow checks the original run attempt and its elaboration and upload steps. A manual Pages run uses the successful push for the selected default-branch revision. Scheduled Books maintenance, including declaration verification and preview releases, runs in the prover template. The prover template verifies installation on its own default-branch pushes in Template file checks. Its acceptance command checks that installation and Pages deployment for the landed revision. Topic contributors use the paper proof and publication workflows.

### Register future proof files

The template reserves four paths for the portal's fixed target ID, `proposition`. They cover the proposal, audit, solution and Lean helpers. Staging topics additionally reserve `paper/note.tex` for the optional solution paper. The portal can admit a source without rewriting the root FILEMAP. For a manually registered target with another ID, add both proof selectors below to the existing `reserved_files` array, replacing `TARGET_ID` with that target's key. Register its source and admission evidence before opening proof submissions. Keep its solution absent until the first proof PR.

```json
{
  "reserved_files": [
    {
      "selector": {"path": "lean/proofs/TARGET_ID/Solution.lean"},
      "owner": "verification",
      "surface": "product",
      "cost": "unmeasured",
      "verification": {"role": "data", "roots": []},
      "edges": [{"kind": "runtime-input", "to": "file:.github/workflows/paper-proof.yml"}]
    },
    {
      "selector": {"directory": "lean/proofs/TARGET_ID/Modules", "suffix": ".lean"},
      "owner": "verification",
      "surface": "product",
      "cost": "unmeasured",
      "verification": {"role": "data", "roots": []},
      "edges": [{"kind": "runtime-input", "to": "file:.github/workflows/paper-proof.yml"}]
    }
  ]
}
```

The native **Template file checks** form concrete rows for regular tracked files at each Git endpoint. For example, the first contribution can add `Solution.lean` and `Modules/Helpers/Bounds.lean` for that target in a proof-only PR. The rows carry the owner, workflow dependency and native classification. The Lean files are input data for the native checker. The topic’s **Paper target contribution** workflow runs Lean and preserves the mathematical receipt. Keep both reservations in the root FILEMAP through template upgrades. [Proof submission guide](lean/PROOF_SUBMISSION.md)

## Contributing

For a proof or disproof of a ready target, follow the proof submission guide. For a change to the target, toolchain or decision workflow, use the maintainer instructions. The Books template supplies the shared contribution conventions. [Submit a proof](lean/PROOF_SUBMISSION.md) · [Maintain a target](#merge-rules-for-proof-prs) · [Shared conventions in Chinese](CONTRIBUTING.md)

### Issues and research

Search existing issues before filing a bug, feature request or content correction. Use a title such as `fix(epub): keep tables within the page`. Describe the location, current behavior, expected result and evidence needed to verify the change. For a chapter, include the book, edition, chapter path and environment ID. For a tool, give the command, version and relevant diagnostics. Link cross-repository work in both repositories.

Before undertaking extended research, such as developing a proof or searching for counterexamples, look for an existing issue and open PR on the same question. Record your scope and expected result in the appropriate issue, opening one if needed. Agree on a division of work when scopes overlap. Record the result or handoff there, and close the issue when the work it tracks is complete. Submit requests to formalize book results in English using the Books template's request format. [Formalization request instructions](docs/FORMALIZATION-REQUESTS.md) · [Request tracker](https://github.com/the-omega-institute/trureturing-requests/issues)

### Branches and pull requests

Create a branch from the latest `origin/main`. Use `<type>/<topic>`, with lowercase letters, digits and single hyphens in the topic. For example, `docs/17-proof-guide` is a documentation branch. The regular types are `feat`, `fix`, `docs`, `refactor`, `perf`, `test`, `build`, `ci`, `chore` and `revert`. Template updates use `template-update/<version>` or `template-update/<layer>/<version>`, and trureturing pin updates use `trureturing-bump/<sha12>`.

Use `type(scope): summary` for commits and the PR title. The scope is optional. A breaking change can add `!` before the colon and explain the migration in the body. Open the PR against `main` with a title of at most 100 characters. Describe the problem, changes, checks run and migration. Link the issue with `Closes #123` when merging completes it. Use `Refs` and the full URL for work in another repository. A small fix can explain in the PR why it has no issue.

For book edits, place the material where it belongs in the argument, align the editions and explain the position of new sections or chapters. Follow the book's limits on page length and nesting. Long technical developments belong in topic-specific appendices. [Authoring manual in Chinese](docs/AUTHORING.md)

Preview the affected checks with `./tbook test --list`, then run the selected tests with `./tbook test`. For chapter-text-only edits, run `./tbook check --book <slug>` locally and report which selected suites CI will run. For output changes, build the affected formats. Broad browser suites run in the CI matrix. Record the actual results and any checks still pending.

Wait for the applicable CI checks and reviews. Use squash merge for ordinary changes. Template updates that must preserve upstream-owned deletions in history use a merge commit. [Template upgrade instructions in Chinese](docs/UPGRADING.md)

### Repository settings

Each repository configures its own branch protection and variables. Protect `main`, require PRs for administrators as well, keep the bypass list empty, and disable force-pushes and branch deletion. The prover template registers **Check**, **PR conventions** and **check**. Generated topics use the portal proof gate and the checks selected for that repository. Dependabot version update PRs are disabled in this template and in new topics created from it. The PR conventions check reads the title and branch name. To grandfather existing PR names, set `PR_CONVENTIONS_SINCE` once to the UTC cutoff. New repositories can leave it unset.

For Lean4Human topics, the proof merge rule takes effect after the proposition is admitted. [Merge rules for proof PRs](#merge-rules-for-proof-prs)

## 简体中文

模板维护者须遵守[网站契约 v1](https://github.com/the-omega-institute/lean4human/blob/dev/spec/template-contract.zh.md)。未经用户对具体 PR 和提交的显式授权，不得改变契约。模板仓检查初始登记、两份仓库应答、证明和发布工作流及保护入口。生成的题仓沿用原投稿流程。

[English](#maintaining-the-proof-workspace) · **简体中文**

- 本仓维护的文档以英文为默认语言。修改 README 或维护约定时，同步对应的中文章节并保留语言切换链接。站点的语言顺序在 `site.toml` 中设置。
- 模板随空的 `lean/targets.json` 发布。每个下游实例由维护者提供一个命题、完整假设和可固定的原文定位，并通过 Mathesis 在该实例登记唯一目标 `P`。解答初始可空，贡献者可以证明 `P` 或 `¬ P`。
- `books/` 保留两本上游参考书源码。`site.toml` 通过 `[books].hide` 将其从书库检查和出版中隐藏。作者样例使用 Mathesis 自带的 `note.tex` 和 `lean/demo/`。
- `README.md` 是本仓的工作区说明，由本仓维护。生成的题仓直接继承已安装的证明工作区。Mathesis 的 `fill` 和 `front` 会生成论文仓库的 README，属于论文目录发布流程。
- 书库基线由 `template.toml` 和 `template-manifest.json` 记录，Mathesis 层的来源及清单由 `template.d/` 记录。每个题仓维护自己的命题和证明。书库的 `trureturing.lock.json` 仅由 `./tbook pin` 写入，Lean 工作区环境由 Mathesis 安装器固定。

工作区最初安装时采用 [书库 v1.31.0](https://github.com/the-omega-institute/trureturing-books-template/tree/6dcdb62dce8a87f7a05541cca9382d79bdf45e16) 与 [Mathesis 0.8.6](https://github.com/mathesis-papers/paper-template/tree/9454665cd7b6332e2b0d43c4b161be4b7fb7c180)。

### 形式化与共创协议

书库的共享规则用于出版。本节适用于 Lean4Human 工作区 `lean/` 下的目标准备与证明贡献。

做 Lean 形式化、证明、否证或修复证明时，先读取并执行题仓的 `lean/skills/lean4human-formalize/SKILL.md`。有 trureturing 合并权限的贡献者在上游完成证明，由题仓调用已合入的定理。其余贡献者在题仓完成证明。两条路径都由 Mathesis 验证同一个固定命题。贡献者可为本次证明启用官方 trureturing，Fork 预检和题仓验证使用同一提交。准备该依赖时，检查器从 trureturing 最新发布的编译缓存中查找导入的模块。Lake 复用匹配的产物，并按锁定源码编译缺失或已变化的模块。[选用版本](lean/PROOF_SUBMISSION.md#使用-trureturing-定理) · [形式化技能](lean/skills/lean4human-formalize/SKILL.md)

| 工作 | 负责仓与验收 |
| --- | --- |
| 共享技能或共创协议 | 向 Lean4Human 题仓模板的 `main` 提 PR，说明新生成的题仓如何使用改动，并附适用检查。共享书库约定在 Books 模板修改。 |
| 准入或修订命题 | 走题仓维护者的目标准入流程，登记原文、精确陈述、假设和 Mathesis 准入证据。[命题准备指南](lean/PROPOSITION.md) |
| 证明或否证已准入命题 | 开展长推理前先查现有 Issue 和 PR。范围重叠时在原 Issue 分工。Fork 题仓，从受保护的默认分支创建工作分支，向题仓提交包含本题解答及允许的 Lean 辅助文件的 PR。预发布题仓可在首解 PR 附[一份解答论文](docs/layer-lean4human/SOLUTION-PAPER.md)，首解合入后另开只含论文的 PR。注明目标、证明方向、实际检查及已取得的 Mathesis 原始回执。[解答提交指南](lean/PROOF_SUBMISSION.md) |

门户 App 自动合入通过 CI 且符合合并条件的证明或否证 PR。首个 PR 合入后，首证作者和对题仓有写权限的贡献者可以提交更新。模板仓自身沿用普通贡献检查。[题仓合并规则](#命题-pr-的合并规则)

#### 内容共创协议

证明 PR 中提交的原创证明或否证、Lean 辅助文件和原创说明采用知识共享署名 4.0 国际许可（CC BY 4.0）。任何人都可以复制、修改和再分发，也可用于商业用途。再分发时须适当署名、附上许可链接，并注明有无修改。Lean4Human 按原 PR 和验证回执记录贡献归属。[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

PR 作者在正文确认授权。引用外部论文、证明和代码时注明来源。提交中纳入他人材料时，标明来源及适用许可，附上许可要求的声明，并确认许可允许纳入。每位贡献者就自己有权许可的内容授予该许可。[证明 PR 提交说明](lean/PROOF_SUBMISSION.md#copy-to-the-proof-pr-description)

### 命题 PR 的合并规则

Lean4Human 门户直接使用本模板的 `main` 生成新题仓，并核对新仓的初始文件树。手动使用 GitHub 的「Use this template」时，先将空的 `lean/targets.json` 和两份 `.chrono-harness/template-answers.yml`（分别位于根目录和 `lean/engineering/`）绑定到新仓，再从仓库根目录运行[布局检查](README.md#初始化与本地检查)。

每个题仓登记一个命题。原文给出结论时登记为 `written-result`，原文提出问题时登记为 `open-question`。完成 Mathesis 来源审核与 Lean 命题检查后标记为 `ready`。题仓从受保护的默认分支执行 `.github/workflows/paper-proof.yml`，读取基线上的命题、环境以及贡献者提交的 Lean 证明。原始运行中的 `plan.json`、`proof-output/receipt.json` 和 `proof-output/kernel.log` 对应受验的 PR、提交和数学结论。[题仓证明工作流](.github/workflows/paper-proof.yml) · [解答提交指南](lean/PROOF_SUBMISSION.md)

Lean4Human 题仓在 `main` 上启用两条 GitHub 规则集。**Lean4Human proof-only main** 要求通过 PR 生成合并提交，启用严格检查，并要求门户 App 签发 **Lean4Human proof-only merge** 状态。这条规则的绕过名单为空。**Lean4Human App-only topic merges** 限定 `main` 的更新权限，仅允许门户 App 在合并 PR 时绕过更新限制。

门户核验 Lean 回执，确认 PR、基线、提交和待合并的文件树后，自动发起合并，再从 GitHub 核实落地提交。发布管理员可使用空请求体调用 `POST /api/v1/admin/problems/{problemId}/proof-attempts/{run}/{attempt}/merge` 核对已归档运行的合并结果。接口返回经确认的 `mergeCommitSha`。[门户合并流程](https://github.com/the-omega-institute/lean4human/issues/133)

首个通过验证并合入受保护 `main` 的证明或否证 PR 决定题仓维护者。门户以该 PR 作者的 GitHub 数字 ID 为准。此后，首证作者或对题仓有 `write`、`maintain`、`admin` 权限的用户可以提交更新。门户关闭其他作者指向 `main` 的在途、新开和重开 PR。每次从当前受保护的 `main` 开始，可更新本题的 `lean/proofs/<id>/Solution.lean` 或 `lean/proofs/<id>/Modules/` 下的 Lean 辅助文件。工作流会用 Lean 重验同一个已准入命题，并为这次更新保存原始回执。仅执行命题演绎的运行不会产生证明回执。[证明准入登记](lean/engineering/proof-gate.json)

Lean4Human 题仓在受保护的登记表设置 `allow_solution_updates`。新题仓从本模板取得该设置及固定的证明与发布工作流。现有题仓迁移时始终保留 App 必需状态。旧检查器拒绝新的登记字段，所以要先升级检查器版本及匹配的两份工作流，再在受保护的登记表启用 `allow_solution_updates`。每次迁移 PR 都需要门户 App 签发必需状态。保留已有命题、工具链及历史回执链接，在落地后的 `main` 核验工作流。

本模板在生成两份工作流时显式启用 Mathesis 的 `paper-init --fork-precheck` 选项。对已启用 `allow_solution_updates` 的题仓，先确认门户已认可新版 Mathesis 检查器，再提维护 PR。更新登记表里的检查器版本，安装与该版本对应的证明和发布工作流。证明工作流包含 **Fork proof precheck** 任务。维护 PR 合入后，新贡献从该默认分支开始。已有 fork 的贡献者可拉取上游，把解答分支变基到这个提交，在自己的 fork 启用 Actions 后再推送。

升级检查器时，使用从目标提交构建的二进制运行 `mathesis-proof-harness paper-init <空目录> <owner/repo> main <检查器提交> mathlib --fork-precheck`。将生成的 `paper-proof.yml` 和 `paper-publish.yml` 装入维护分支，并更新现有登记表的 `harness_revision`。沿用相同环境时，提交维护 PR 前逐个比较生成的 `lean/environment/` 文件和现有题仓文件。读回维护合并 SHA，使用原证明 PR 在该基线重新验证。记录结果时附上原始运行、计划、回执和内核日志。 [门户维护准入](https://github.com/the-omega-institute/lean4human/issues/508)

Lean4Human 建仓时登记 `preparing` 并固定 `Target.lean`。有审核权限的人通过独立审核接口读取冻结原稿，提交原文与 Lean 的逐项核对。站点通过维护 PR 保存审核记录。已有准备中题仓先通过维护 PR 安装站点支持的判题器及其生成的证明与发布工作流，保留原先的来源提交、原稿摘要、Lean 文件和命题摘要。随后通过同一接口提交该题的核对结果。站点核验准入文件和默认分支的 Lean 演绎后开放证明投稿。[发布与审核](https://github.com/the-omega-institute/lean4human/issues/213)

门户分两次推送冻结原文和登记准备中的命题。证明工作流读取推送提交及其父提交的登记，识别出这两次写入后跳过 Lean 作业。审核者可以立即核对固定版本。最终审核 PR 和合入后的默认分支提交各自执行 Lean 检查。

书库与 Mathesis 论文层在草稿 PR 上暂缓书库、文件和布局检查。PR 转为可审时，这些检查验证已绑定的提交。

题仓在默认分支的准入提交通过 **Paper target contribution** 后发布 Pages。Pages 核对原始运行尝试、命题演绎和证据上传步骤。手动发布也要读取所选默认分支提交成功的推送验证。计划执行的书库维护、引用声明验证和预发布留在证明模板仓库。模板仓在自身默认分支的文件检查中验证实际安装，落地验收同时检查安装记录和 Pages 部署。题仓贡献者使用论文证明和发布工作流。

模板为门户使用的固定目标键 `proposition` 预留四项登记，涵盖来源提案、审阅记录、解答和 Lean 辅助文件。预发布题仓另为可选论文预留 `paper/note.tex`。门户准入时可以直接使用这些登记。手动登记其他目标键时，将示例中的两项证明预留追加到已有的 `reserved_files`，并用实际目标键替换 `TARGET_ID`。先登记原文和准入证据，首次证明 PR 再提交解答。**Template file checks** 核对文件登记，**Paper target contribution** 用 Lean 核验证明并保存回执。[登记示例](#register-future-proof-files)

本模板及从它新建的题仓默认关闭 Dependabot 版本更新 PR。

贡献者可查阅[中文贡献规范](CONTRIBUTING.md)或[英文贡献说明](#contributing)。
