---
name: lean4human-formalize
description: Use when preparing a Lean4Human proposition or developing, repairing or checking its proof or disproof. Choose where to formalize by the contributor's merge access to trureturing and verify the exact result in the topic's Mathesis environment.
---

# Formalize a Lean4Human proposition

Read the formalization section of `PROJECT.md`. Topic paths are relative to its repository root. The linked trureturing revision supplies the upstream skills.

1. Identify the source, exact proposition and direction (`P` or `¬ P`). For a new target, follow `lean/PROPOSITION.md`. For a ready target, read its entry in `lean/targets.json`, its fixed `Target.lean` and `lean/PROOF_SUBMISSION.md`.
2. Apply **Echo the statement before proving it** and **Search the library before proving** from the pinned `skills/codex-formalize/SKILL.md`. Match every quantifier, domain, hypothesis and conclusion. Search the topic's pinned Mathlib and trureturing's frozen declarations and OmegaMath. Reuse an exact result already available to the verifier on either route. For slow elaboration, consult `skills/lean-optimize/SKILL.md` and its `references/techniques.md` at the same revision. If the guidance is unavailable, record the missing input and continue with the available source and Lean evidence. [Pinned formalization guidance](https://github.com/the-omega-institute/trureturing/blob/bd3a269e8a59ce4a22434cb53d05e6df7eceb2e1/skills/codex-formalize/SKILL.md)

## Choose where to write the proof

Check the active GitHub account's access to the upstream repository. For example, run `gh repo view the-omega-institute/trureturing --json viewerPermission,defaultBranchRef`. For a write-capable role, also check the destination branch's protection and applicable rules for restrictions on who can merge a PR. Required checks and reviews still apply. Use the topic-local route when merge access is absent or cannot be established with the current credentials.

- **Can merge upstream.** Develop the mathematical proof or disproof in trureturing. Follow the working revision's own formalization skill, issue, PR and freeze procedures. Link the topic and exact target in the upstream work. After merge, record the landed revision, importable module and fully qualified declaration. In the topic's `Solution.lean`, import `Target` and the prepared library module, then apply the declaration to the target's hypotheses. Keep the proof implementation upstream. [Example of a topic calling a D5 theorem](../../PROOF_SUBMISSION.md#use-a-theorem-from-trureturing)
- **Topic-local.** Develop the proof or disproof in `lean/proofs/<id>/Solution.lean` and put any needed helpers under its `Modules/` directory. Work against the admitted environment and submit a proof PR to the topic repository. In staging, [the optional paper](../../../docs/layer-lean4human/SOLUTION-PAPER.md) can accompany the first solution. After acceptance submit the paper alone. This path works with the template's default Mathlib installation.

For an upstream call, import the module containing the merged declaration. Enable the upstream library for this proof by writing `-- trureturing-ref: dev` or another official ref on the first line of `Solution.lean`. When reproducing a prior verification, select its recorded full commit. Keep the admitted target over Mathlib. [Select the proof’s upstream version](../../PROOF_SUBMISSION.md#use-a-theorem-from-trureturing)

## Verify the topic submission

Follow `lean/PROOF_SUBMISSION.md` on either route. Export `wishpool_solution : wishpool_target_prop` or `wishpool_disproof : ¬ wishpool_target_prop` against the fixed target. Report the checks actually run and link the original Mathesis receipt for this PR head when available. For a prepared-library call, inspect its `library_use` revision and referenced declaration. Leave the outcome open until the trusted check establishes it. List third-party sources and licenses in the proof PR and leave the CC BY 4.0 declaration for the contributor to confirm.
