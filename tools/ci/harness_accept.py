"""Verify a merged books PR, its deployment and optional installed template release."""
import argparse
import base64
from collections import Counter
from difflib import SequenceMatcher
import hashlib
from html.entities import html5
import json
from pathlib import Path
import re
import subprocess
import sys
import tomllib
from urllib.parse import quote, urlencode, urlsplit

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from tbook import pandoc
from tbook.mdscan import Div, Text, parse_blocks, refdef, scan_blocks
from tbook.model import FORMAL


FROZEN_LOCK = "trureturing.lock.json"
NAMED_ENTITY = re.compile(r"&([A-Za-z][A-Za-z0-9]*;)")
INLINE_HEADING_SYNTAX = re.compile(r"[\\`*_~\[\]<>^{}$]|&#")
GITHUB_REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/(?:\.github|[A-Za-z0-9][A-Za-z0-9_.-]*)")


def gh_json(endpoint):
    return json.loads(subprocess.check_output(["gh", "api", endpoint]))


def valid_check_names(names):
    return isinstance(names, list) and all(
        isinstance(name, str) and name.strip() and
        not any(ord(char) < 32 or 127 <= ord(char) < 160 for char in name)
        for name in names
    )


def acceptance_binding():
    policy_path = Path(".chrono-harness/pr-policy.json")
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    origin = subprocess.check_output(["git", "remote", "get-url", "origin"], text=True).strip()
    if "://" not in origin:
        authority, separator, path = origin.partition(":")
        origin = f"ssh://{authority}/{path}" if separator else ""
    url = urlsplit(origin)
    repo = url.path.rstrip("/").removesuffix(".git").lstrip("/")
    if (url.scheme not in {"http", "https", "git", "ssh"} or
            (url.hostname != "github.com" and (url.scheme, url.hostname) != ("ssh", "ssh.github.com")) or
            url.query or url.fragment or not GITHUB_REPOSITORY.fullmatch(repo)):
        raise ValueError("cannot resolve the GitHub repository from the origin remote")
    repository = gh_json(f"repos/{repo}")
    if repository["full_name"].lower() != repo.lower():
        raise ValueError("GitHub repository no longer matches the origin remote")
    repo, branch = repository["full_name"], repository["default_branch"]
    checks = policy["required_checks"]
    scoped = policy.get("additional_required_checks_by_repository", {})
    if not valid_check_names(checks) or not isinstance(scoped, dict):
        raise ValueError(f"{policy_path}: invalid required checks")
    names = set()
    for name, additional in scoped.items():
        if not GITHUB_REPOSITORY.fullmatch(name) or name.lower() in names or not valid_check_names(additional):
            raise ValueError(f"{policy_path}: invalid checks for {name}")
        names.add(name.lower())
        if name.lower() == repo.lower():
            checks = checks + additional
    return repo, branch, checks


def judge(operation, evidence):
    subprocess.run(["chrono-host-release", operation], input=json.dumps(evidence), text=True, check=True)


def file_at(repo, sha, path):
    blob = gh_json(f"repos/{repo}/contents/{path}?ref={sha}")
    return base64.b64decode(blob["content"])


def push_run(repo, branch, sha, workflow):
    query = urlencode({"branch": branch, "head_sha": sha, "event": "push", "per_page": 1})
    runs = gh_json(f"repos/{repo}/actions/workflows/{workflow}/runs?{query}")["workflow_runs"]
    if not runs:
        raise ValueError(f"{repo}: missing {workflow} push for {sha}")
    return runs[0]


def verify_run(repo, branch, sha, workflow, job, step):
    run = push_run(repo, branch, sha, workflow)
    judge("template-run-v1", dict(repository=repo, branch=branch, sha=sha, workflow=workflow, run=run))
    url = f"repos/{repo}/actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs"
    pages = json.loads(subprocess.check_output(["gh", "api", "--paginate", "--slurp", url + "?per_page=100"]))
    jobs = [j for page in pages for j in page["jobs"]]
    judge("template-acceptance-v1", dict(sha=sha, jobs=jobs, required_jobs=[job], step=step))
    return run["html_url"] + f"/attempts/{run['run_attempt']}"


def _records_covered(changed, matching):
    return 0 < changed and matching == changed


def covers_frozen_declaration_changes(landed, deployed):
    def lock_at(sha):
        return json.loads(subprocess.check_output(["git", "show", f"{sha}:{FROZEN_LOCK}"]))

    before, merged, live = (lock_at(sha) for sha in (landed + "^1", landed, deployed))
    fields = {"schema", "repo", "branch", "commit", "pinned_at", "declarations"}
    for lock in (before, merged, live):
        if not isinstance(lock, dict) or set(lock) - fields:
            return False
        if lock.get("schema") != "trureturing-books.lock.v1" or not isinstance(lock.get("declarations"), dict):
            return False
        if not isinstance(lock.get("commit"), str) or not re.fullmatch(r"[0-9a-f]{40}", lock["commit"]):
            return False

    repo = merged.get("repo")
    branch = merged.get("branch")
    if not isinstance(repo, str) or not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo):
        return False
    if not isinstance(branch, str) or not branch:
        return False
    if any(lock.get("repo") != repo or lock.get("branch") != branch for lock in (before, live)):
        return False
    previous, accepted, published = (lock["declarations"] for lock in (before, merged, live))
    absent = object()
    changed = {gid for gid in previous.keys() | accepted.keys()
               if previous.get(gid, absent) != accepted.get(gid, absent)}
    matching = sum(published.get(gid, absent) == accepted.get(gid, absent) for gid in changed)
    if not _records_covered(len(changed), matching):
        return False

    pins = (before["commit"], merged["commit"], live["commit"])
    for earlier, later in zip(pins, pins[1:]):
        if earlier != later and gh_json(
            f"repos/{repo}/compare/{earlier}...{later}?per_page=1"
        )["status"] != "ahead":
            return False
    return True


def covers_lean_citations(before, landed, deployed):
    """Recognize replacements of written-proof attribution by frozen Lean citations."""
    def environments(text):
        return [node for node in parse_blocks(text)
                if isinstance(node, Div) and node.end and node.attrs.id
                and any(kind in FORMAL for kind in node.classes)]

    old_lines, accepted_lines, live_lines = (text.split("\n") for text in (before, landed, deployed))
    if len(old_lines) != len(accepted_lines):
        return False
    changed = [line for line, (old, new) in enumerate(zip(old_lines, accepted_lines), start=1)
               if old != new]
    if not changed:
        return False

    old_at = {node.start: node for node in environments(before)}
    accepted_at = {node.start: node for node in environments(landed)}
    live = environments(deployed)
    written = {"status", "proof", "doi", "repository", "source", "request"}
    for line in changed:
        old, accepted = old_at.get(line), accepted_at.get(line)
        if old is None or accepted is None or old.end != accepted.end:
            return False
        if old.classes != accepted.classes or old.attrs.id != accepted.attrs.id:
            return False
        if old.attrs.get("status") != "written-proof" or old.attrs.get("lean"):
            return False
        if not accepted.attrs.get("lean") or written & accepted.attrs.kv.keys():
            return False
        if ({k: v for k, v in old.attrs.kv.items() if k not in written}
                != {k: v for k, v in accepted.attrs.kv.items() if k != "lean"}):
            return False
        matches = [node for node in live if node.attrs.id == accepted.attrs.id]
        if len(matches) != 1:
            return False
        actual = matches[0]
        if live_lines[actual.start - 1:actual.end] != accepted_lines[line - 1:accepted.end]:
            return False
    return True


def _simple_reference_definition(line):
    """Recognize a complete, title-free CommonMark definition using the manuscript scanner."""
    definition = refdef(line)
    if definition is None or definition["rest"].strip():
        return False
    # The manuscript matcher also permits unfinished titles and approximate destinations.
    return (re.fullmatch(r" {0,3}\[[A-Za-z0-9_-]{1,999}\]:[ \t]*", definition["lead"]) is not None
            and re.fullmatch(r"[^<>()\\\s\x00-\x1f\x7f]+", definition["url"]) is not None)


def covers_prose_edits(before, landed, deployed):
    """Check exact one-line prose paragraphs between unchanged, unique context paragraphs.

    The chapter scanner excludes fenced code, comments and fenced div contents. Each
    affected paragraph must have a blank line on both sides, and remain under the
    same heading. Other edit shapes still require exact files or citation coverage.
    """
    def prose_context(text, lines):
        # The publisher reads with universal newlines. Keep the Git source lines
        # for identities and comparisons, even when analyzing CRLF Markdown.
        source = text.replace("\r\n", "\n")
        if "\r" in source:
            return {}
        chapter = source.split("\n")
        # Raw HTML blocks are outside the manuscript scanner's paragraph model.
        if any(re.match(r"^\s*<(?:/?[A-Za-z]|[!?])", line) for line in chapter):
            return {}
        scan = scan_blocks(chapter)
        contexts = {}
        headings = {}
        occurrences = Counter()

        def enter_heading(level, title, attrs, source_lines):
            # Pages uses mdBook 0.5.4 (pulldown-cmark 0.13.4), which decodes semicolon-terminated
            # named entities in heading text. Unmodelled inline syntax or attributes
            # could alias another heading, so leave those files to the exact check.
            if attrs is not None or INLINE_HEADING_SYNTAX.search(title):
                return False
            # Smart punctuation turns every literal run of 2+ hyphens into en/em
            # dashes, all discarded by the mdBook slug filter. A single hyphen
            # survives. Quotes and ellipses are discarded even in ASCII form.
            # Normalize the source runs before decoding literal entity text.
            shown = re.sub(r"-{2,}", "—", title)
            shown = NAMED_ENTITY.sub(lambda m: html5.get(m[1], m[0]), shown)
            if INLINE_HEADING_SYNTAX.search(shown):
                return False
            for key in tuple(headings):
                if key >= level:
                    del headings[key]
            # Count equivalent headings before comparing the exact Git lines.
            slug = next(iter(pandoc.heading_slugs(shown)), "")
            headings[level] = (slug, source_lines if slug else None)
            occurrences[tuple(key for key, _ in headings.values())] += 1
            return True

        for node in parse_blocks(scan):
            if not isinstance(node, Text):
                continue
            for i, (line, carry, cont) in enumerate(zip(node.lines, node.carry, node.cont),
                                                    node.start - 1):
                if carry != (False, False) or cont or scan.contained[i]:
                    continue
                heading = pandoc.parse_heading(line)
                if heading:
                    if not enter_heading(*heading, (lines[i],)):
                        return {}
                    continue
                start = scan.setext.get(i)
                if start is not None:
                    if chapter[start].lstrip().startswith("["):
                        # pulldown-cmark consumes leading link definitions before
                        # looking for a Setext paragraph. With only definitions
                        # before three or more hyphens, it emits a thematic break.
                        if line.lstrip().startswith("---") and all(
                            _simple_reference_definition(part) for part in chapter[start:i]
                        ):
                            continue
                        # Keep the exact file requirement for unresolved definition syntax.
                        return {}
                    level = 1 if line.lstrip().startswith("=") else 2
                    title = " ".join(part.strip() for part in chapter[start:i])
                    # Multiline titles can make a path ambiguous, but cannot prove coverage.
                    simple = (start == i - 1 and start >= node.start - 1
                              and not pandoc.NOT_PARAGRAPH_RE.match(chapter[start])
                              and scan.carry[start] == (False, False))
                    if not enter_heading(level, title, None, tuple(lines[start:i + 1]) if simple else None):
                        return {}
                    continue
                if (line and line[0].isalpha() and "<!--" not in line
                        and i > 0 and i + 1 < len(lines)
                        and not lines[i - 1].strip() and not lines[i + 1].strip()):
                    contexts[i] = tuple(headings.values())
        result = {}
        for i, context in contexts.items():
            slugs = tuple(slug for slug, _ in context)
            identity = tuple(raw for _, raw in context)
            if None not in identity and all(occurrences[slugs[:n]] == 1 for n in range(1, len(slugs) + 1)):
                result[i] = identity
        return result

    old, accepted, live = (text.split("\n") for text in (before, landed, deployed))
    old_context, accepted_context, live_context = (
        prose_context(text, lines)
        for text, lines in ((before, old), (landed, accepted), (deployed, live))
    )

    def span(lines, start, end):
        left, right = start - 1, end
        while left >= 0 and not lines[left].strip():
            left -= 1
        while right < len(lines) and not lines[right].strip():
            right += 1
        return left, right

    changed = False
    last_end = -1
    for tag, i, j, k, m in SequenceMatcher(None, old, accepted, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if tag == "delete" or not any(line.strip() for line in accepted[k:m]):
            return False
        changed = True
        old_left, old_right = span(old, i, j)
        left, right = span(accepted, k, m)
        if (old_left not in old_context or old_right not in old_context
                or left not in accepted_context or right not in accepted_context
                or old[old_left] != accepted[left] or old[old_right] != accepted[right]):
            return False
        block = accepted[left:right + 1]
        anchor = accepted[left]
        if (old.count(anchor) != 1 or accepted.count(anchor) != 1 or live.count(anchor) != 1
                or old.count(accepted[right]) != 1 or accepted.count(accepted[right]) != 1
                or live.count(accepted[right]) != 1):
            return False
        live_left = live.index(anchor)
        live_right = live_left + len(block) - 1
        if live_left < last_end or live[live_left:live_right + 1] != block:
            return False
        last_end = live_right
        context = accepted_context[left]
        for lines, contexts, first, last in (
            (old, old_context, old_left, old_right),
            (accepted, accepted_context, left, right),
            (live, live_context, live_left, live_right),
        ):
            if any(contexts.get(n) != context for n in range(first, last + 1) if lines[n].strip()):
                return False
        for line in accepted[k:m]:
            if line.strip() and (accepted.count(line) != 1 or live.count(line) != 1):
                return False
        for line in old[i:j]:
            if line.strip() and line not in accepted[k:m] and line in live:
                return False
    return changed


def covers_proof_block_edits(before, landed, deployed):
    """Require every edited proof to appear verbatim in the deployed chapter."""
    def proofs_and_surroundings(text):
        lines = text.splitlines(keepends=True)
        # The manuscript scanner cannot determine the scope of raw HTML wrappers.
        standalone_anchor = r'\s*<a id="[A-Za-z0-9_.:-]+"></a>\s*'
        if any(re.match(r"^\s*<(?:/?[A-Za-z]|[!?])", line)
               and not re.fullmatch(standalone_anchor, line) for line in lines):
            return None
        proofs = {}
        surroundings = []
        cursor = 0
        for block in parse_blocks(text):
            if not isinstance(block, Div) or "proof" not in block.classes:
                continue
            proof_id = block.attrs.id
            if not proof_id:
                continue
            if not block.end or proof_id in proofs:
                return None
            opening = block.start - 1
            surroundings.append(lines[cursor:opening])
            proofs[proof_id] = lines[opening:block.end]
            cursor = block.end
        surroundings.append(lines[cursor:])
        return proofs, surroundings

    revisions = [proofs_and_surroundings(text) for text in (before, landed, deployed)]
    if any(revision is None for revision in revisions):
        return False
    (old, old_surroundings), (accepted, accepted_surroundings), (live, _) = revisions
    if tuple(old) != tuple(accepted) or old_surroundings != accepted_surroundings:
        return False
    edited = [proof_id for proof_id in accepted if accepted[proof_id] != old[proof_id]]
    return bool(edited) and all(live.get(proof_id) == accepted[proof_id] for proof_id in edited)


def covers_chapter_changes(landed, deployed, path):
    revisions = (landed + "^1", landed, deployed)
    try:
        texts = [subprocess.check_output(["git", "show", f"{rev}:{path}"]).decode("utf-8")
                 for rev in revisions]
    except (UnicodeDecodeError, subprocess.CalledProcessError):
        return False
    return (
        covers_lean_citations(*texts)
        or covers_prose_edits(*texts)
        or covers_proof_block_edits(*texts)
    )


def verify_covering_tree(landed, deployed, *, release=False):
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", deployed):
        raise ValueError("--pages-sha requires the full commit SHA from the Pages run")
    ancestry = subprocess.run(["git", "merge-base", "--is-ancestor", landed, deployed])
    if ancestry.returncode:
        raise ValueError(f"cannot verify {deployed} is a descendant of {landed} in local history")

    def changed_paths(base, head):
        raw = subprocess.check_output(["git", "diff", "--no-renames", "--name-only", "-z", base, head, "--"])
        return set(raw.split(b"\0")) - {b""}

    required = changed_paths(landed + "^1", landed)
    if release:
        required.update({b"template.toml", b"template-manifest.json"})
    modified = required & changed_paths(landed, deployed)
    if not release:
        for path in sorted(modified):
            name = path.decode(errors="surrogateescape")
            if re.fullmatch(r"books/[^/]+/[^/]+/[^/]+\.md", name) and covers_chapter_changes(landed, deployed, name):
                modified.remove(path)
        lock = FROZEN_LOCK.encode()
        if modified == {lock} and covers_frozen_declaration_changes(landed, deployed):
            modified.remove(lock)
    if modified:
        names = ", ".join(name.decode(errors="backslashreplace") for name in sorted(modified))
        raise ValueError(f"deployed tree differs on files changed by the PR: {names}")


def verify_release(consumer, sha, tag):
    config = tomllib.loads(file_at(consumer, sha, "template.toml").decode())["template"]
    upstream, version = config["repo"], config["version"]
    if tag != config.get("tag_prefix", "v") + version:
        raise ValueError(f"{consumer}@{sha} has template {version}, requested {tag}")
    ref = quote(tag, safe="")
    release = gh_json(f"repos/{upstream}/releases/tags/{ref}")
    source_sha = gh_json(f"repos/{upstream}/commits/{ref}")["sha"]
    manifest = file_at(upstream, source_sha, "template-manifest.json")
    if manifest != file_at(consumer, sha, "template-manifest.json"):
        raise ValueError("installed template manifest differs from the release")
    raw = subprocess.check_output(["gh", "release", "download", tag, "--repo", upstream,
                                   "--pattern", "build-cache.json", "--output", "-"])
    assets = {"build-cache.json": "sha256:" + hashlib.sha256(raw).hexdigest()}
    for row in json.loads(raw)["entries"]:
        assets[row["asset"]] = "sha256:" + row["sha256"]
    judge("template-release-v1", dict(release=release, tag=tag, draft=False,
                                      prerelease="-" in version, assets=assets))
    return dict(url=release["html_url"], sha=source_sha, assets=len(assets), version=version)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--pr", type=int)
    group.add_argument("--landed", help="verify the landed file checks on a tagged commit before release")
    parser.add_argument("--release", help="also verify the release installed at the merged PR")
    parser.add_argument("--pages-sha", help="a deployed mainline descendant covering a queued Pages run")
    args = parser.parse_args()
    repo, branch, checks = acceptance_binding()
    if args.landed:
        if args.release or args.pages_sha:
            parser.error("--release and --pages-sha require --pr")
        print(verify_run(repo, branch, args.landed, "file-checks.yml", "check", "Require native result and assigned shard jobs"))
        return
    pr = gh_json(f"repos/{repo}/pulls/{args.pr}")
    if not pr["merged"] or pr["base"]["ref"] != branch or pr["base"]["repo"]["full_name"] != repo:
        raise ValueError(f"PR #{args.pr} has not landed on {repo}/{branch}")
    sha = pr["merge_commit_sha"]
    result = {"pr": pr["html_url"], "head": pr["head"]["sha"], "landed": sha}
    if "check" in checks:
        result["file_checks"] = verify_run(repo, branch, sha, "file-checks.yml", "check", "Require native result and assigned shard jobs")
    if repo == "the-omega-institute/lean4human-prover-template":
        result["setup"] = verify_run(repo, branch, sha, "file-checks.yml",
                                     "Select standalone book tests", "Verify the prover publisher installation")
    deployed = args.pages_sha or sha
    if deployed != sha:
        original = push_run(repo, branch, sha, "pages.yml")
        if original["conclusion"] not in {"cancelled", "success"}:
            raise ValueError(f"original Pages run is {original['status']}/{original['conclusion']}: {original['html_url']}")
        verify_covering_tree(sha, deployed, release=bool(args.release))
        result["original_pages"] = {"url": original["html_url"], "conclusion": original["conclusion"]}
    result["pages_sha"] = deployed
    result["pages"] = verify_run(repo, branch, deployed, "pages.yml", "Deploy", "Deploy to GitHub Pages")
    if args.release:
        result["release"] = verify_release(repo, sha, args.release)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
