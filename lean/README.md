# Prove a result from this paper

1. Choose a ready target in `lean/targets.json`. Read its full statement, mathematical value and source, then the exact proposition in `lean/targets/TARGET_ID/Target.lean`.
2. Fork/clone this paper repository and use your editor or your own AI to complete `lean/proofs/TARGET_ID/Solution.lean` and optional helpers under `lean/proofs/TARGET_ID/Modules/`. Replace `TARGET_ID` with the exact registry key.
3. Open an ordinary pull request to this paper repository with those changes. In staging, the first solution can include [one optional paper](../docs/layer-lean4human/SOLUTION-PAPER.md). After acceptance submit the paper separately. Read **Mathesis paper proof** on the current PR head and correct any rejection in the same PR.

The [proof-submission template](PROOF_SUBMISSION.md) gives the Git commands,
copyable AI task, PR checklist, proof example, meaningful failures and exact CI
and credit behavior. You can submit without a local Rust or Lean build; GitHub's
browser editor is optional. The [useful-proposition template](PROPOSITION.md)
gives owners a concrete statement/source/usefulness worksheet and admission
checklist. Both guides are also copied into prepared local workspaces.

The solution module is `Solution`. Import `Target`, then declare
`theorem wishpool_solution : wishpool_target_prop := by` with a complete proof,
or `theorem wishpool_disproof : ¬ wishpool_target_prop := by` with a complete
proof of the negation. A helper at `Modules/Helpers/Bounds.lean` is imported as
`Helpers.Bounds`. For an open question either direction can resolve the target.
A verified negation of a written result flags a source conflict. No `sorry`,
proof holes or new axioms may remain in a submitted proof.

For a named-answer target, `Target.lean` declares the answer type and
correctness specification. In `Solution.lean`, define
`wishpool_answer : wishpool_answer_type` and prove
`wishpool_solution : wishpool_answer_spec wishpool_answer`.

具名答案题在 `Target.lean` 登记答案类型和正确性条件。请在
`Solution.lean` 中给出 `wishpool_answer`，再证明它满足
`wishpool_answer_spec`。

See the short [Mathesis contribution guide](https://github.com/the-omega-institute/mathesis/blob/develop/docs/CONTRIBUTE.md#prove-a-target-in-its-paper-repository)
for the global task pool and the existing API alternative.
Paper proof PRs need no NyxID API token or shared-request registration. Mathesis
aggregates paper targets and existing requests in one task pool and leaderboard;
paper proof CI does not admit a proof to the optional Trureturing library.

For an optional local editor workspace, follow the
[pinned CLI setup](https://github.com/the-omega-institute/mathesis/blob/develop/sdk/proof-harness/README.md#optional-native-cli-for-paper-workspaces),
then run `mathesis-proof-harness paper-prepare . TARGET_ID` from the repository
root using that binary's full path if it is not on `PATH`. Preparation creates
`lean/.proof-work/TARGET_ID/` with the guides and preserves an existing solution. Its new starter
contains `sorry`; preparation is not proof acceptance. Edit the same proof and
helper files, rerun preparation after adding helper roots, and submit only those
files. Local compilation is optional and does not replace the PR check.

## Maintain the targets

Complete [PROPOSITION.md](PROPOSITION.md): bind the full definitions, quantifiers,
assumptions, conclusions, boundaries and concrete use to the real source commit,
member path, SHA-256 and exact location. Preserve the original proposal and
separate audit, admit them through protected owner maintenance, and preserve
pinned closed-Prop elaboration. A primary target is optional; multiple other
targets can remain open in the same paper. Dependency, source, target and workflow
updates use owner maintenance. Ordinary conforming proof PRs then need no repeated
mathematical approval.

Configure the protected default branch with the **Mathesis paper proof** required check. Successful proof CI preserves its original assets as a release. To enable automatic squash merge, set `auto_merge` in the protected registry and require the check in the repository's strict, up-to-date branch rules. The Actions token must be able to read the applicable settings and merge through the configured gates. Use the receipt workflow's manual recovery input to retry publication for the same PR.
