"""Prove guards read from the installed Mathesis workflows using the host Verus."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

import yaml

HOST = Path(__file__).resolve().parents[2]
WORKFLOWS = HOST / ".github/workflows"
PROOF = WORKFLOWS / "paper-proof.yml"
PUBLISH = WORKFLOWS / "paper-publish.yml"
REGISTRY = HOST / "lean/targets.json"

# Each input denotes the result of the corresponding Actions comparison on the
# actual payload. Complementary comparisons share one input. String folding,
# absent properties and truthiness of GitHub values belong to Actions.
ATOMS = {
    "github.event_name == 'pull_request_target'": "pr",
    "github.event_name != 'pull_request_target'": "!pr",
    "github.event_name == 'push'": "push",
    "github.event_name == 'workflow_dispatch'": "manual",
    "github.event_name != 'workflow_dispatch'": "!manual",
    "github.event_name == 'workflow_run'": "completion",
    "github.event_name != 'workflow_run'": "!completion",
    "github.event.pull_request.head.repo.id == github.event.pull_request.base.repo.id": "same_repo",
    "github.event.pull_request.head.repo.id != github.event.pull_request.base.repo.id": "!same_repo",
    "github.event.pull_request.draft": "draft",
    "github.event.action != 'edited'": "!edited",
    "github.event.changes.body": "body_changed",
    "contains(github.event.pull_request.body, '/actions/runs/')": "run_link",
    "github.event.repository.fork": "fork",
    "github.ref_type == 'branch'": "branch",
    "github.event.deleted": "deleted",
    "needs.initial.result == 'success'": "classified",
    "needs.initial.outputs.preparation == 'true'": "preparation",
    "github.ref == format('refs/heads/{0}', github.event.repository.default_branch)": "default_branch",
    "needs.admission.result == 'success'": "gate_success",
    "needs.admission.outputs.admitted == 'true'": "admitted",
    "steps.gate.outputs.noop != 'true'": "!noop",
    "steps.gate.outputs.existing != 'true'": "!existing",
    "steps.base.outputs.proof == 'true'": "solution_delta",
    "steps.plan.outputs.maintenance == 'true'": "maintenance",
    "steps.plan.outputs.maintenance == 'false'": "solution",
    "steps.plan.outcome == 'success'": "planned",
    "steps.cache.outputs.cache-hit == 'true'": "cache_hit",
    "steps.cache.outputs.cache-hit != 'true'": "!cache_hit",
    "vars.ENABLE_PAPER_FIXTURES == 'true'": "fixtures_enabled",
    "'false' == 'true'": "false",
    "fromJSON('false')": "false",
    "steps.headcheck.outputs.check_id != ''": "has_check",
    "github.event.pull_request.merged == true": "merged",
    "github.event.workflow_run.conclusion == 'success'": "origin_success",
    "github.event.workflow_run.event == 'pull_request_target'": "origin_pr",
    "github.event.workflow_run.event == 'push'": "origin_push",
    "github.event.workflow_run.event == 'workflow_dispatch'": "origin_manual",
    "steps.origin.outputs.produced == 'true'": "has_evidence",
    "always()": "true",
    "cancelled()": "cancelled",
}

# Independent postconditions for the business decisions. 'prior' models the
# implicit success() inserted by Actions in the absence of a status function.
ADMISSION = "prior && pr && !draft && !same_repo && (!edited || (run_link && body_changed))"
INITIAL = "prior && push && !deleted && !fork && default_branch"
OFFICIAL = """!cancelled && !(classified && preparation) && (if pr { !draft && ((!edited && same_repo) || (admitted && gate_success)) }
    else { default_branch && !fork })"""
FORK = "prior && fork && branch && !deleted && (push || manual)"
PRESERVE = "prior && (manual || merged || (completion && origin_success && (origin_pr || origin_push || origin_manual)))"

PROOF_STEP = "Check the submitted proof against the fixed target"
CHECK_STEPS = {
    "Attach the contribution gate to the actual PR head": "prior && pr",
    "Read candidate Git objects and select the target": "prior && pr",
    "Restore only an exact trusted foundation cache": "prior && (push || manual)",
    "Load the cached Mathlib environment": "prior && cache_hit",
    "Prepare the pinned environment": "prior && !cache_hit",
    "Save trusted foundations only from the protected default branch": "prior && push && !cache_hit",
    "actions/cache/save": "prior && push && !cache_hit",
    "Configure the disposable runner for Comparator namespaces": "false",
    "Exercise real proof acceptance and rejection": "prior && fixtures_enabled && !pr",
    PROOF_STEP: "prior && pr && solution",
    "Extract target statements for maintenance validation": "prior && (!pr || maintenance)",
    "Preserve actual inputs and receipts": "!pr || planned",
    "Clean disposable sources and build scratch": "true",
    "Publish the result for this proof revision": "has_check",
}
FORK_STEPS = {
    "Read the fork commit and current upstream base": "prior",
    "Free disposable runner space": "prior && solution_delta",
    "actions/checkout": "prior && solution_delta",
    "dtolnay/rust-toolchain": "prior && solution_delta",
    "Build the pinned checker and prepare the exact solution": "prior && solution_delta",
    "Prepare the pinned environment": "prior && solution_delta",
    'Verified against ${{ steps.base.outputs.sha }} ${{ steps.input.outputs.upstream_marker }}': "prior && solution_delta",
}

class WorkflowLoader(yaml.BaseLoader):
    """Reject ambiguous duplicate keys before interpreting the deployed document."""

    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep)
        if len(mapping) != len(node.value):
            raise ValueError(f"Duplicate workflow key at {node.start_mark}")
        return mapping


def translate(expression):
    rest = expression.strip()
    parts = []
    status = False
    while rest:
        for token in (*ATOMS, "&&", "||", "!", "(", ")"):
            if rest.startswith(token):
                parts.append(ATOMS.get(token, token))
                status |= token in ("always()", "cancelled()")
                rest = rest[len(token):].lstrip()
                break
        else:
            raise ValueError(f"Unsupported Actions expression near {rest!r}")
    result = " ".join(parts) or "true"
    return result if status else f"prior && ({result})"


def guard(name, obj, expected):
    actual = translate(obj.get("if", ""))
    words = set(re.findall(r"[a-z_]+", actual + " " + expected)) - {"if", "else", "true", "false"}
    params = ", ".join(f"{word}: bool" for word in sorted(words))
    return f"fn {name}({params}) -> (run: bool)\n    ensures run == ({expected}),\n{{ {actual} }}\n"


def step_guards(name, job, policies, unconditional=()):
    seen = set()
    for i, step in enumerate(job["steps"]):
        label = step.get("name") or step.get("uses", "").partition("@")[0]
        if label in policies:
            if label in seen:
                raise ValueError(f"Duplicate {name} step {label!r}")
            seen.add(label)
            yield guard(f"{name}_step_{i}", step, policies[label])
        elif label in unconditional:
            yield guard(f"{name}_step_{i}", step, "prior")
        else:
            raise ValueError(f"Unclassified {name} step {label!r}")
    if seen != policies.keys():
        raise ValueError(f"Missing {name} steps {policies.keys() - seen}")


def check_checker_revision(jobs, revision):
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("lean/targets.json must pin the full Mathesis commit")
    for job_name, job in jobs.items():
        refs = [
            step["with"].get("ref")
            for step in job["steps"]
            if step.get("uses", "").startswith("actions/checkout@")
            and step.get("with", {}).get("repository") == "the-omega-institute/mathesis"
        ]
        if refs != [revision]:
            raise ValueError(f"{job_name} must check out Mathesis exactly once at {revision}, got {refs}")


def source(proof, publish, revision):
    def require(value, explanation):
        if not value:
            raise ValueError(explanation)
    pr_actions = ["opened", "synchronize", "reopened", "ready_for_review", "edited"]
    require(proof["on"] == {"pull_request_target": {"types": pr_actions}, "push": "", "workflow_dispatch": ""},
            "unexpected proof events or PR recovery actions")
    require(set(publish["on"]) == {"workflow_dispatch", "workflow_run", "pull_request_target"} and
            publish["on"]["workflow_run"] == {"workflows": [proof["name"]], "types": ["completed"]} and
            publish["on"]["pull_request_target"] == {"types": ["closed"]} and
            set(publish["on"]["workflow_dispatch"]["inputs"]) == {"pull_request", "elaboration_run", "elaboration_attempt"},
            "unexpected receipt producer, terminal event or manual recovery inputs")
    jobs = proof["jobs"]
    require(set(jobs) == {"initial", "admission", "check", "fork_precheck"} and set(publish["jobs"]) == {"preserve"},
            "unclassified workflow job")
    admission, check, fork = (jobs[k] for k in ("admission", "check", "fork_precheck"))
    preserve = publish["jobs"]["preserve"]
    initial = jobs["initial"]
    check_checker_revision({
        "admission": admission, "check": check, "fork_precheck": fork, "preserve": preserve,
    }, revision)
    require(initial["permissions"] == {"contents": "read"} and
            initial["outputs"] == {"preparation": '${{ steps.registry.outputs.preparation }}'} and
            initial["steps"][0]["id"] == "registry", "unexpected publication registry input or permissions")
    require(check["needs"] == ["initial", "admission"] and all("needs" not in j for j in (initial, fork, admission, preserve)) and
            admission["outputs"] == {
                "admitted": '${{ steps.gate.outputs.admitted }}',
                "upstream_binding": '${{ steps.gate.outputs.upstream_binding }}',
            } and check["env"] == {
                "FORK_PROOF_ADMITTED": '${{ needs.admission.outputs.admitted }}',
                "FORK_UPSTREAM_BINDING": '${{ needs.admission.outputs.upstream_binding }}',
            }, "incorrect fork admission or upstream revision binding")
    require(fork["permissions"] == {"contents": "read"} and
            all("uses" not in s or "upload-artifact" not in s["uses"] for s in fork["steps"]),
            "unexpected fork privilege or evidence upload")
    # Bind symbolic producer facts to the installed archive step and its query
    # against the original run attempt. Network and jq semantics remain external.
    evidence_step = next(s for s in check["steps"] if s.get("name") == "Preserve actual inputs and receipts")
    require(evidence_step["uses"].split("@")[0] == "actions/upload-artifact" and
            set(evidence_step["with"]["path"].splitlines()) == {
                '${{ runner.temp }}/plan.json', '${{ runner.temp }}/proof-output/receipt.json',
                '${{ runner.temp }}/proof-output/kernel.log', '${{ runner.temp }}/proof-output/elaboration.json',
            } and evidence_step["with"]["if-no-files-found"] == "error", "unexpected original evidence files")
    origin = preserve["steps"][0]
    require(origin["id"] == "origin" and origin["env"]["ORIGIN_RUN"] == '${{ github.event.workflow_run.id }}'
            and origin["env"]["ORIGIN_ATTEMPT"] == '${{ github.event.workflow_run.run_attempt }}'
            and origin["env"]["ORIGIN_EVENT"] == '${{ github.event.workflow_run.event }}'
            and origin["env"]["PR_NUMBER"] == '${{ github.event.pull_request.number }}',
            "publisher uses a different run or attempt")
    script = [line for line in origin["run"].splitlines() if not line.lstrip().startswith("#")]
    require(script[0] == "set -euo pipefail" and script[1] == 'if [[ "$GITHUB_EVENT_NAME" == pull_request_target ]]; then'
            and script[script.index("fi") + 1:] == [
        'case "$ORIGIN_EVENT" in',
        f"  pull_request_target) evidence_step='{PROOF_STEP}' ;;",
        "  push|workflow_dispatch) evidence_step='Extract target statements for maintenance validation' ;;",
        "  *) exit 1 ;;",
        "esac",
        'produced=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$ORIGIN_RUN/attempts/$ORIGIN_ATTEMPT/jobs?per_page=100" |',
        """  jq -r --arg step "$evidence_step" '""",
        '    def needs_receipt_publisher($evidence_step):',
        f'      [.jobs[] | select(.name == "{check["name"]}")] |',
        '      if length != 1 then true',
        '      else .[0] |',
        '        (.conclusion == "skipped" or',
        '         any(.steps[]?;',
        f'           (.name == $evidence_step or .name == "{evidence_step["name"]}") and',
        '           .conclusion == "skipped")) | not',
        '      end;',
        """    needs_receipt_publisher($step)')""",
        'echo "produced=$produced" >> "$GITHUB_OUTPUT"',
    ], "publisher must defer unknown step results to the original proof or elaboration verifier")
    policies = [
        guard("initial", initial, INITIAL),
        *step_guards("initial", initial, {"Identify a generated publication awaiting source review": "prior"}),
        guard("admission", admission, ADMISSION), guard("official", check, OFFICIAL),
        guard("fork_precheck", fork, FORK), guard("preserve", preserve, PRESERVE),
        *step_guards("admission", admission, {
            "Read the fork proof result": "prior",
            "Report the result on the submitted commit": "!noop && !existing",
        }, {"actions/checkout"}),
        *step_guards("official", check, CHECK_STEPS, {
            "actions/checkout",
            "dtolnay/rust-toolchain", "Build the trusted checker", "Extract the pinned foundation from Git data",
        }),
        *step_guards("fork", fork, FORK_STEPS),
        *step_guards("preserve", preserve, {
            "Select a run that produced paper evidence": "prior && !manual",
            "actions/checkout": "prior && (manual || has_evidence)",
            "dtolnay/rust-toolchain": "prior && (manual || has_evidence)",
            "": "prior && (manual || has_evidence)",
            "Preserve the original receipt with exact execution provenance": "prior && (manual || has_evidence)",
        }),
    ]
    return "use vstd::prelude::*;\nverus! {\n" + "\n".join(policies) + "}\n"


def verify():
    with tempfile.TemporaryDirectory(prefix="paper-workflows-") as temp:
        path = Path(temp) / "installed.rs"
        proof, publish = [yaml.load(f.read_bytes(), Loader=WorkflowLoader) for f in (PROOF, PUBLISH)]
        revision = json.loads(REGISTRY.read_bytes())["harness_revision"]
        path.write_text(source(proof, publish, revision), encoding="utf-8")
        subprocess.run([HOST / ".chrono-harness/bin/verus", "--crate-type=lib", "--no-cheating",
                        "--no-external-by-default", path], cwd=temp, check=True)


if __name__ == "__main__":
    verify()
