"""Behaviour at the native FILEMAP and release evidence boundaries."""
import hashlib
import json
import runpy
import os
from pathlib import Path
import subprocess
import tempfile
from textwrap import dedent
import unittest
from unittest.mock import call, patch
from types import SimpleNamespace

from ci import harness_accept as accept, harness_check as check, testing


class Tree:
    def __init__(self, rows, *files):
        self.data = {check.REGISTRY: {"schema_version": 2, "files": [row(check.REGISTRY), *rows],
                                      "execution_plans": {"test:tbook": {}, "test:template-manifest": {}}}}
        self.files = {check.REGISTRY, *files}
        self.file_modes = dict.fromkeys(self.files, "100644")
        self.objects = dict.fromkeys(self.files, "fixed-blob")

    def json(self, path):
        return self.data[path]

    def read(self, path):
        return json.dumps(self.data[path])


def row(path, target="test:tbook"):
    return {"path": path, "owner": "template", "cost": "unmeasured",
            "edges": [{"kind": "test-execution", "to": target}]}


class ProofRuntimeTests(unittest.TestCase):
    def test_tbook_requires_the_documented_minimum_python_before_loading_the_cli(self):
        import tbook
        with patch.object(tbook.sys, "version_info", (3, 10, 19)):
            with self.assertRaisesRegex(SystemExit, "requires Python 3.11 or newer"):
                tbook.require_python()
        for version in ((3, 11, 0), (3, 13, 1)):
            with self.subTest(version=version), patch.object(tbook.sys, "version_info", version):
                tbook.require_python()

    def test_proof_runtime_uses_the_selected_python_and_replays_across_installations(self):
        module = runpy.run_path(str(check.ROOT / ".chrono-harness/verification/proof-python.py"))
        run = module["run"]
        import io
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            expected = None
            for prefix in (root / "first", root / "different prefix"):
                stdlib = prefix / "stdlib"
                stdlib.mkdir(parents=True)
                binary = prefix / "python"
                library = prefix / "libpython"
                binary.write_bytes(b"selected interpreter")
                library.write_bytes(b"loaded CPython")
                member = stdlib / "enum.py"
                member.write_bytes(b"contents")
                with (patch("sys.executable", str(binary)), patch("sysconfig.get_path", return_value=str(stdlib)),
                      patch.dict(run.__globals__, python_library=lambda: library),
                      patch("venv.EnvBuilder.create"), patch("sys.stderr", new_callable=io.StringIO) as stderr,
                      patch("subprocess.run", return_value=SimpleNamespace(returncode=0)) as child,
                      patch.dict(os.environ, PATH=str(prefix), clear=True)):
                    if expected:
                        os.environ["TBOOK_REPLAY_PYTHON_SHA256"] = expected
                    self.assertEqual(run("filemap-inventory", ["sh", "proof"]), 0)
                    self.assertEqual(child.call_args.args[0], ["sh", "proof"])
                    self.assertTrue(child.call_args.kwargs["env"]["TBOOK_PYTHON"].endswith("/bin/python"))
                    actual = stderr.getvalue().split("TBOOK_REPLAY_PYTHON_SHA256=")[-1].strip()
                    self.assertRegex(actual, "^[a-f0-9]{64}$")
                    if expected:
                        self.assertEqual(actual, expected)
                        for path in (member, library, binary):
                            original = path.read_bytes()
                            path.write_bytes(original + b" drift")
                            child.reset_mock()
                            with self.assertRaisesRegex(ValueError, "expected SHA-256"):
                                run("filemap-inventory", ["sh", "proof"])
                            child.assert_not_called()
                            path.write_bytes(original)
                    expected = actual

    def test_proof_rejects_unsupported_interpreter_before_starting_child(self):
        runtime = runpy.run_path(str(check.ROOT / ".chrono-harness/verification/proof-python.py"))
        with patch("sys.version_info", (3, 10)), patch("subprocess.run") as child:
            with self.assertRaisesRegex(ValueError, "requires Python 3.11"):
                runtime["run"]("filemap-inventory", ["proof"])
            child.assert_not_called()


class XcodeRegistrationTests(unittest.TestCase):
    def test_shipped_apple_inputs_follow_the_selected_xcode(self):
        config = json.loads((check.ROOT / ".chrono-harness/config-macos-aarch64.json").read_text())
        inputs = {entry["id"]: entry for entry in config["environment"]["inputs"]}
        for name in ("clang", "ld"):
            tool = inputs["apple-" + name]
            self.assertIs(tool.get("xcrun_tool"), True, name)
            self.assertEqual(tool["location"], name)

        aliases = [entry for entry in inputs.values() if "sdk_alias" in entry]
        self.assertTrue(aliases)
        for entry in aliases:
            alias = entry["sdk_alias"]
            members = [entry["location"], alias["sdk_root"], alias["resolved"]]
            members.extend(link["path"] for link in alias["links"])
            for member in members:
                with self.subTest(input=entry["id"], member=member):
                    self.assertFalse(Path(member).is_absolute(), "the selected SDK supplies the installation root")


class FilemapTests(unittest.TestCase):
    def test_fixed_book_suite_selects_the_recorded_image_and_both_git_identities(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pin = root / ".chrono-harness/ci/book-runtime-image"
            pin.parent.mkdir(parents=True)
            image = "ghcr.io/example/book@sha256:" + "a" * 64
            pin.write_text(image + "\n")
            with patch.object(check.subprocess, "run") as run:
                check.fixed_book_command(root, "b" * 40, "c" * 40, "owner/library", ["./tbook", "test"])
                calls = [invocation.args[0] for invocation in run.call_args_list]
                self.assertEqual(calls[1][-1], f"{'b' * 40}:refs/heads/base")
                self.assertEqual(calls[2][-1], f"{'c' * 40}:refs/heads/book")
                for fetch in run.call_args_list[1:3]:
                    self.assertEqual(fetch.kwargs["env"]["GIT_NO_LAZY_FETCH"], "0")
                self.assertNotIn("env", run.call_args_list[-1].kwargs)
                argv = calls[-1]
                self.assertEqual(argv[0], "/usr/bin/docker")
                self.assertIn(image, argv)
                self.assertEqual(argv[-4:], ["c" * 40, "https://github.com/owner/library.git", "./tbook", "test"])
                self.assertIn('git remote set-url origin "$2"', argv[argv.index("-c") + 1])
                with self.assertRaisesRegex(ValueError, "public GitHub"):
                    check.fixed_book_command(root, "b" * 40, "c" * 40, "token@example.com/owner/library", ["node"])
                self.assertEqual(argv.count("--volume"), 1)
                self.assertTrue(argv[argv.index("--volume") + 1].endswith("/source.git:/source:ro"))
                self.assertNotIn(str(root), " ".join(argv))
                self.assertIn("--read-only", argv)
                scratch = [argv[i + 1] for i, arg in enumerate(argv) if arg == "--tmpfs"]
                self.assertIn("/opt/tbook/node_modules/.vite", scratch)
                self.assertIn("none", argv)
                self.assertTrue(all(entry.kwargs["check"] for entry in run.call_args_list))
                pin.write_text("ghcr.io/example/book:latest")
                with self.assertRaisesRegex(ValueError, "pinned by SHA-256"):
                    check.fixed_book_command(root, "b" * 40, "c" * 40, "owner/library", ["./tbook", "test"])
                self.assertEqual(run.call_count, 4)

    def test_registered_actions_restore_the_repository_used_for_template_checks(self):
        base, head = "a" * 40, "b" * 40
        source = "publisher/books-template"
        for repo in (source, "writer/books"):
            with (self.subTest(repo=repo),
                  patch.object(check.plan, "git", return_value=head.encode()),
                  patch.object(check.template, "_origin_repo", return_value=repo),
                  patch.object(check.template.TemplateConfig, "load", return_value=SimpleNamespace(repo=source)),
                  patch.object(check, "fixed_book_command") as command,
                  patch.object(check.sys, "platform", "linux"),
                  patch.object(check.sys, "argv", ["harness-check", "--base", base, "--head", head,
                                                    "--book-action", "inspect"]),
                  patch.object(check.os, "chdir")):
                check.main()
                args = command.call_args.args
                self.assertEqual(args[:4], (check.ROOT, base, head, repo))
                self.assertEqual(args[4][-4:], ["./tbook", "template", "list", "--json"])
                self.assertEqual("template manifest --check" in " ".join(args[4]), repo == source)

    def test_native_file_check_installs_only_tools_for_selected_tests(self):
        args = SimpleNamespace(base="HEAD^", full=False, list=False, slow=False)
        npm = ["npm", "ci", "--no-audit", "--no-fund"]
        chromium = ["./node_modules/.bin/playwright", "install", "--with-deps", "chromium"]
        for source, units, browsers, suites, setup in (
            ("ci", [], [], [], []),
            ("ci", ["ordinary"], [], [], [npm]),
            ("ci", [], ["browser"], [], [npm, chromium]),
            ("ci", [], [], ["scene"], [npm, chromium]),
            ("local", [], ["browser"], [], []),
        ):
            selected = dict(unit_tests=units, browser_tests=browsers, suites=suites, layer_manifests=[])
            with (self.subTest(source=source, selected=selected),
                  patch.dict(os.environ, CHRONO_CHECK_SOURCE=source, GITHUB_EVENT_NAME="push"),
                  patch.object(testing, "working_changes", return_value=(SimpleNamespace(sha="base"), None, [])),
                  patch.object(testing.template, "_origin_repo", return_value="library"),
                  patch.object(check.plan, "impact", return_value=selected),
                  patch.object(testing, "run_tests") as tests,
                  patch.object(testing.subprocess, "run") as run):
                self.assertEqual(testing.local(args), 0)
                commands = [call.args[0] for call in run.call_args_list]
                self.assertEqual(commands[:len(setup)], setup)
                self.assertEqual(len(commands), len(setup) + bool(suites))
                if npm in setup:
                    self.assertEqual(run.call_args_list[0].kwargs["env"]["PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD"], "1")
                if suites:
                    self.assertEqual(commands[-1][:2], ["node", "tools/node/viz-test.mjs"])
                self.assertEqual(tests.call_args_list, [call(units), call(browsers, required=True)])

    def test_registered_book_action_defers_only_to_the_matching_required_pr_check(self):
        repo, base, head, merge = "owner/books", "a" * 40, "b" * 40, "c" * 40
        workflow = ".github/workflows/ci.yml"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / workflow).parent.mkdir(parents=True)
            (root / workflow).write_text("managed workflow")
            manifest = testing.template.Manifest("template", "1", {workflow: testing.template.file_entry(root / workflow)})
            (root / testing.template.MANIFEST_NAME).write_text(manifest.to_json())
            policy = root / ".chrono-harness/pr-policy.json"
            policy.parent.mkdir()
            policy.write_text('{"required_checks":["Check"]}')
            event = root / "event"
            pr = {"base": {"sha": base, "repo": {"full_name": repo}},
                  "head": {"sha": head, "repo": {"full_name": "fork/books"}}}
            event.write_text(json.dumps({"pull_request": pr}))
            env = {"CHRONO_CHECK_SOURCE": "ci", "GITHUB_EVENT_NAME": "pull_request", "GITHUB_REPOSITORY": repo,
                   "GITHUB_EVENT_PATH": str(event), "CHRONO_WORKFLOW_REVISION": merge}
            parents = f"{merge} {base} {head}".encode()

            def check_action(delegated, git_outputs=(), platform="linux", ancestor=False, **changes):
                with (patch.dict(os.environ, {**env, **changes}, clear=True), patch.object(check, "ROOT", root),
                      patch.object(check.os, "chdir"), patch.object(check.plan, "ancestor", return_value=ancestor) as ancestry,
                      patch.object(check.plan, "git", side_effect=[merge.encode(), *git_outputs]),
                      patch.object(check.sys, "argv", ["harness-check", "--base", base, "--head", merge, "--book-action", "test"]),
                      patch.object(check.sys, "platform", platform), patch.object(check, "fixed_book_command") as command,
                      patch.object(check.subprocess, "run") as native, patch("builtins.print") as output):
                    check.main()
                    if ancestor:
                        ancestry.assert_called_once_with(root, pr["base"]["sha"], base)
                    if platform == "darwin":
                        command.assert_not_called()
                        native.assert_called_once()
                        self.assertEqual(native.call_args.args[0], ["./tbook", "test", "--base", base])
                        self.assertEqual(native.call_args.kwargs["env"]["TBOOK_NATIVE_BOOK_CHECK"], "1")
                    elif delegated:
                        command.assert_not_called()
                        self.assertIn(f"{base}..{merge}", output.call_args.args[0])
                        self.assertIn("Check", output.call_args.args[0])
                    else:
                        command.assert_called_once_with(root, base, merge, repo, ["./tbook", "test", "--base", base])

            for reported_merge in (merge, None, "d" * 40):
                pr["merge_commit_sha"] = reported_merge
                event.write_text(json.dumps({"pull_request": pr}))
                check_action(True, [parents, b"", b""])
            pr["base"]["sha"] = "e" * 40
            event.write_text(json.dumps({"pull_request": pr}))
            check_action(True, [parents, b"", b""], ancestor=True)
            check_action(False, [parents])
            del pr["base"]["sha"]
            event.write_text(json.dumps({"pull_request": pr}))
            check_action(False, [parents])
            pr["base"]["sha"] = base
            event.write_text(json.dumps({"pull_request": pr}))
            check_action(False, [parents, b"", b""], platform="darwin")
            check_action(False, [b"wrong parents"])
            check_action(False, [parents], CHRONO_WORKFLOW_REVISION=head)
            check_action(False, [parents, b"changed workflow or policy"])
            check_action(False, [parents, b"", b"dirty"])
            check_action(False, GITHUB_EVENT_NAME="push")
            check_action(False, GITHUB_EVENT_NAME="workflow_dispatch")
            check_action(False, CHRONO_CHECK_SOURCE="local")
            check_action(False, GITHUB_EVENT_PATH="")
            (root / workflow).write_text("custom workflow")
            check_action(False)
            (root / workflow).write_text("managed workflow")
            policy.write_text('{"required_checks":[]}')
            check_action(False)

    def test_native_test_entry_runs_explicit_requests_and_defers_ordinary_pr_tests(self):
        selected = dict(unit_tests=["unit"], browser_tests=["browser"], suites=["scene"], layer_manifests=["layer"])
        for request in ("auto", "list", "full", "slow"):
            args = SimpleNamespace(base="base", list=request == "list", full=request == "full", slow=request == "slow")
            with (self.subTest(request=request), patch.dict(os.environ, clear=True),
                  patch.object(testing, "working_changes", return_value=(SimpleNamespace(sha="base"), None, [])),
                  patch.object(testing.template, "_origin_repo", return_value="owner/books"),
                  patch.object(check.plan, "impact", return_value=selected) as select,
                  patch.object(testing, "pr_check_owns_tests", return_value=True) as owns,
                  patch.object(testing, "check_layer_manifests") as layers,
                  patch.object(testing, "run_tests") as tests, patch.object(testing.subprocess, "run") as run):
                self.assertEqual(testing.local(args), 0)
                if request == "auto":
                    owns.assert_called_once()
                    select.assert_not_called()
                else:
                    owns.assert_not_called()
                    select.assert_called_once()
                if request in ("slow", "full"):
                    layers.assert_called_once()
                    self.assertEqual(tests.call_args_list, [call(["unit"]), call(["browser"], required=True)])
                    self.assertEqual("--slow" in run.call_args.args[0], args.slow)
                else:
                    layers.assert_not_called()
                    tests.assert_not_called()
                    run.assert_not_called()

    def test_changed_edges_and_deleted_files_reach_the_native_judge(self):
        added = "pages/developer/index.html"
        old = Tree([row("old"), row("shared")], "old", "shared")
        new = Tree([row("shared", "test:template-manifest"), row(added)], "shared", added)
        with patch.object(check.subprocess, "run") as run:
            run.return_value.stdout = '{"selected_tests":["test:tbook","test:template-manifest"]}'
            result = check.selection(old, new, [check.REGISTRY, "old", added])
        self.assertEqual(run.call_args.args[0], ["chrono-judge-filemap", "closure-v1"])
        query = json.loads(run.call_args.kwargs["input"])
        self.assertEqual({s["id"] for s in query["seeds"]}, {check.REGISTRY, "old", "shared", added})
        self.assertIn({"from":"file:old","kind":"test-execution","to":"test:tbook"}, query["base"])
        self.assertIn({"from":"file:" + added,"kind":"test-execution","to":"test:tbook"}, query["candidate"])
        self.assertEqual(len(result["selected_tests"]), 2)

    def test_sibling_only_change_uses_each_endpoint_view_and_seeds_the_changed_row(self):
        source = ".chrono-harness/filemap.project.json"
        nested = ".chrono-harness/other/filemap.ignored.json"
        old = Tree([row(source), row(nested)], "page.html", source, nested)
        new = Tree([row(source), row(nested)], "page.html", source, nested)
        for tree, target in [(old, "test:tbook"), (new, "test:template-manifest")]:
            tree.data[source] = {"files": [row("page.html", target)]}
        def reply(tree):
            merged = {**tree.json(check.REGISTRY), "files": tree.json(check.REGISTRY)["files"] + tree.json(source)["files"]}
            return subprocess.CompletedProcess([], 0, stdout=json.dumps({
                "filemap": merged, "file_origins": {"page.html": {"path": source, "pointer": "/files/0"}}}))
        selected = {"selected_tests": ["test:tbook", "test:template-manifest"]}
        with patch.object(check.subprocess, "run", side_effect=[
            reply(old), reply(new), subprocess.CompletedProcess([], 0, stdout=json.dumps(selected)),
        ]) as run:
            self.assertEqual(check.selection(old, new, [source]), selected)
        for call, tree in zip(run.call_args_list[:2], [old, new]):
            self.assertEqual(call.args[0], ["chrono-judge-registration", "filemap-view-v1"])
            self.assertEqual(json.loads(call.kwargs["input"]), {
                "path": check.REGISTRY, "documents": {check.REGISTRY: tree.json(check.REGISTRY), source: tree.json(source)}})
        query = json.loads(run.call_args_list[-1].kwargs["input"])
        self.assertEqual({seed["id"] for seed in query["seeds"]}, {source, "page.html"})
        self.assertIn({"from": "file:page.html", "kind": "test-execution", "to": "test:tbook"}, query["base"])
        self.assertIn({"from": "file:page.html", "kind": "test-execution", "to": "test:template-manifest"}, query["candidate"])

    def test_candidate_requires_a_row_for_each_path_and_a_path_for_each_row(self):
        page = "pages/developer/index.html"
        registered = Tree([row(page)], page)
        cases = [
            (Tree([]), Tree([], page), [page]),
            (registered, Tree([], page), [check.REGISTRY]),
            (registered, Tree([row(page)]), [page]),
        ]
        with patch.object(check.subprocess, "run") as run:
            for old, new, changes in cases:
                with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, page):
                    check.selection(old, new, changes)
            run.assert_not_called()

    def test_forward_registration_repair_keeps_edges_and_seeds_both_added_rows(self):
        profile = ".chrono-harness/ci/check.json"
        source = ".chrono-harness/filemap.publication.json"
        en, zh = "books/title/en/appendix.md", "books/title/zh/appendix.md"
        old = Tree([row(profile), row(source)], profile, source, en, zh)
        new = Tree([row(profile), row(source)], profile, source, en, zh)
        old.data[source] = {"files": []}
        new.data[source] = {"files": [row(en), row(zh)]}
        def execute(argv, *, input, **kwargs):
            query = json.loads(input)
            if argv == ["chrono-judge-registration", "filemap-view-v1"]:
                docs = query["documents"]
                return subprocess.CompletedProcess(argv, 0, stdout=json.dumps({
                    "filemap": {**docs[check.REGISTRY], "files": docs[check.REGISTRY]["files"] + docs[source]["files"]},
                    "file_origins": {p: {"path": source, "pointer": "/files/0"} for p in (en, zh)}}))
            self.assertEqual(argv, ["chrono-judge-filemap", "closure-v1"])
            self.assertEqual({seed["id"] for seed in query["seeds"]}, {source, en, zh})
            self.assertEqual(query["base"], check.edges({r["path"]: r for r in old.data[check.REGISTRY]["files"]}))
            for path in (en, zh):
                self.assertIn({"from": "file:" + path, **row(path)["edges"][0]}, query["candidate"])
            self.assertTrue(kwargs["check"])
            return subprocess.CompletedProcess(argv, 0, stdout='{"selected_tests":["test:tbook"]}')
        with patch.object(check.subprocess, "run", side_effect=execute) as run:
            result = check.selection(old, new, [source])
        self.assertEqual(run.call_count, 3)
        self.assertEqual(result["selected_tests"], ["test:tbook"])
        self.assertEqual(result["forward_file_registration"]["original_unregistered_files"], [en, zh])

    def test_forward_registration_preserves_existing_row_shards(self):
        first = ".chrono-harness/filemap.first.json"
        second = ".chrono-harness/filemap.second.json"
        tracked = [first, second, "listed.md", "missing.md"]
        old = Tree([row(first), row(second)], *tracked)
        new = Tree([row(first), row(second)], *tracked)
        old.data[first] = {"files": [row("listed.md")]}
        old.data[second] = {"files": []}
        new.data[first] = {"files": []}
        new.data[second] = {"files": [row("listed.md"), row("missing.md")]}
        before = {p: row(p) for p in old.files - {"missing.md"}}
        after = {**before, "missing.md": row("missing.md")}
        with self.assertRaisesRegex(ValueError, "unregistered path in base: missing.md.*existing file row moved"):
            check.forward_registration(old, new, before, after, [first, second])

    def test_forward_registration_rejects_incomplete_or_noninventory_repairs(self):
        profile = ".chrono-harness/ci/check.json"
        en, zh = "missing.en.md", "missing.zh.md"
        def inputs():
            old = Tree([row(profile)], profile, en, zh)
            new = Tree([row(profile), row(en), row(zh)], profile, en, zh)
            return old, new
        for case in ("incomplete", "row-edit", "metadata", "content", "add", "delete", "mode", "symlink", "identity", "oid-content", "missing-oid"):
            old, new = inputs()
            before = {r["path"]: r for r in old.data[check.REGISTRY]["files"]}
            after = {r["path"]: r for r in new.data[check.REGISTRY]["files"]}
            changed = {check.REGISTRY}
            if case == "incomplete": del after[zh]
            if case == "row-edit": after[profile] = row(profile, "test:template-manifest")
            if case == "metadata": new.data[check.REGISTRY]["execution_plans"]["test:extra"] = {}
            if case == "content": changed.add(en)
            if case == "add": new.files.add("added")
            if case == "delete": new.files.remove(zh)
            if case == "mode": new.file_modes[profile] = "100755"
            if case == "symlink": old.file_modes[en] = new.file_modes[en] = "120000"
            if case == "identity": del new.objects
            if case == "oid-content": new.objects[en] = "different-blob"
            if case == "missing-oid": del new.objects[en]
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, "unregistered path in base: missing.en.md"):
                check.forward_registration(old, new, before, after, changed)
        old, new = inputs()
        new.data[check.REGISTRY]["files"] = old.data[check.REGISTRY]["files"]
        with patch.object(check.subprocess, "run") as run, self.assertRaisesRegex(ValueError, "unregistered path in candidate"):
            check.selection(old, new, [check.REGISTRY])
        run.assert_not_called()

    def test_native_baseline_requires_registration_but_legacy_adoption_accepts_partial_map(self):
        profile = ".chrono-harness/ci/check.json"
        old = Tree([], "old-book.md")
        new = Tree([row(profile), row("old-book.md")], profile, "old-book.md")
        with patch.object(check.subprocess, "run") as run:
            run.return_value.stdout = '{"selected_tests":["test:tbook"]}'
            check.selection(old, new, [profile, check.REGISTRY])
            self.assertEqual(run.call_count, 1)
            old.files.add(profile)
            old.data[check.REGISTRY]["files"].append(row(profile))
            with self.assertRaisesRegex(ValueError, "old-book.md"):
                check.selection(old, new, [check.REGISTRY])
            self.assertEqual(run.call_count, 1)

    def test_future_rows_use_each_endpoint_mode_map_and_protected_declarations(self):
        solution = "lean/proofs/chosen/Solution.lean"
        helper = "lean/proofs/chosen/Modules/Nested/Helper.lean"
        old = Tree([])
        new = Tree([], solution, helper)
        for tree in (old, new):
            tree.data[check.REGISTRY]["reserved_files"] = [
                {"selector": {"path": solution}, "owner": "template", "surface": "product",
                 "cost": "unmeasured", "edges": row(solution)["edges"]},
                {"selector": {"directory": "lean/proofs/chosen/Modules", "suffix": ".lean"},
                 "owner": "template", "surface": "product", "cost": "unmeasured", "edges": row(helper)["edges"]},
            ]

        def view(tree):
            return {
                "filemap": {**tree.json(check.REGISTRY), "files": [
                    row(p) for p in sorted(tree.files) if p in (check.REGISTRY, solution, helper)
                ]},
                "file_origins": {
                    p: {"path": check.REGISTRY, "pointer": f"/reserved_files/{index}"}
                    for index, p in enumerate((solution, helper)) if p in tree.files
                },
            }

        def execute(args, *, input, **kwargs):
            query = json.loads(input)
            if args[0] == "chrono-judge-registration":
                self.assertEqual(args[1], "filemap-tree-view-v1")
                endpoint = new if solution in query["tree"] else old
                self.assertEqual(query["tree"], endpoint.file_modes)
                self.assertEqual(query["documents"], endpoint.data)
                if query["tree"].get(solution) == "120000":
                    raise subprocess.CalledProcessError(2, args)
                return subprocess.CompletedProcess(args, 0, stdout=json.dumps(view(endpoint)))
            self.assertEqual(args, ["chrono-judge-filemap", "closure-v1"])
            for path in (solution, helper):
                self.assertIn({"from": "file:" + path, **row(path)["edges"][0]}, query["candidate"])
            return subprocess.CompletedProcess(args, 0, stdout='{"selected_tests":["test:tbook"]}')

        with patch.object(check.subprocess, "run", side_effect=execute):
            self.assertEqual(check.selection(old, new, [solution, helper]), {"selected_tests": ["test:tbook"]})
            new.data[check.REGISTRY]["reserved_files"].reverse()
            with self.assertRaisesRegex(ValueError, "reservation.*" + solution):
                check.selection(old, new, [check.REGISTRY, solution])
            new.data[check.REGISTRY]["reserved_files"].reverse()
            other = "lean/proofs/other/Solution.lean"
            new.files.add(other)
            new.file_modes[other] = "100644"
            with self.assertRaisesRegex(ValueError, "unregistered path.*" + other):
                check.selection(old, new, [solution, helper, other])
            new.files.remove(other)
            del new.file_modes[other]
            new.file_modes[solution] = "120000"
            with self.assertRaises(subprocess.CalledProcessError):
                check.selection(old, new, [solution])

    def test_book_test_target_must_have_a_plan_at_the_same_endpoint(self):
        source = ".chrono-harness/filemap.project.json"
        test_id = "test:rotor-readout"
        book = Tree([row(source)], source, "rotor.js")
        book.data[source] = {"files": [row("rotor.js", test_id)],
                             "execution_plans": {test_id: {"operations": ["verify.rotor"]}}}
        merged = {**book.json(check.REGISTRY),
                  "files": [*book.json(check.REGISTRY)["files"], *book.data[source]["files"]],
                  "execution_plans": {**book.json(check.REGISTRY)["execution_plans"],
                                      **book.data[source]["execution_plans"]}}
        with patch.object(check, "filemap_view", return_value={"filemap": merged, "file_origins": {}}):
            rows, *_ = check.registry(book, required=True)
            self.assertEqual(rows["rotor.js"]["edges"], [{"kind": "test-execution", "to": test_id}])
            del merged["execution_plans"][test_id]
            with self.assertRaisesRegex(ValueError, "rotor.js.*" + test_id):
                check.registry(book, required=True)

    def test_unknown_edges_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown.py"):
            check.registry(Tree([row("unknown.py", "test:missing")], "unknown.py"), required=True)

    def test_working_inventory_includes_git_symlinks_to_directories(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "skills").mkdir()
            (root / "alias").symlink_to("skills", target_is_directory=True)
            with patch.object(testing.subprocess, "check_output", return_value=b"alias\0deleted\0"):
                self.assertEqual(testing.WorkingTree(root).files, {"alias"})


class AcceptanceTests(unittest.TestCase):
    def test_acceptance_binding_uses_the_origin_host_and_canonical_repository(self):
        metadata = b'{"full_name":"owner/books","default_branch":"trunk"}'
        for origin in ("https://GitHub.COM/Owner/Books.git", "git@github.com:Owner/Books.git",
                       "ssh://git@ssh.github.com:443/Owner/Books.git/"):
            with (self.subTest(origin=origin),
                  patch.object(accept.Path, "read_text", return_value='{"required_checks":["Check"]}'),
                  patch.object(accept.subprocess, "check_output", side_effect=[origin + "\n", metadata]) as command):
                self.assertEqual(accept.acceptance_binding(), ("owner/books", "trunk", ["Check"]))
                self.assertEqual(command.call_args_list, [
                    call(["git", "remote", "get-url", "origin"], text=True),
                    call(["gh", "api", "repos/Owner/Books"]),
                ])

        with (patch.object(accept.Path, "read_text", return_value='{"required_checks":["Check"]}'),
              patch.object(accept.subprocess, "check_output",
                           side_effect=["https://example.org/github.com/Owner/Books.git"])):
            with self.assertRaisesRegex(ValueError, "origin remote"):
                accept.acceptance_binding()

        with (patch.object(accept.Path, "read_text", return_value='{"required_checks":["Check"]}'),
              patch.object(accept.subprocess, "check_output",
                           side_effect=["https://github.com/owner/old.git", metadata])):
            with self.assertRaisesRegex(ValueError, "no longer matches the origin remote"):
                accept.acceptance_binding()

    def test_acceptance_rejects_malformed_and_ambiguous_check_names(self):
        for policy in (
            {"required_checks": "Check"},
            {"required_checks": ["Check\n"]},
            {"required_checks": ["Check"], "additional_required_checks_by_repository": {"owner/books": [" "]}},
            {"required_checks": ["Check"], "additional_required_checks_by_repository": {
                "owner/books": ["check"], "Owner/Books": ["other"]}},
        ):
            with (self.subTest(policy=policy),
                  patch.object(accept.Path, "read_text", return_value=json.dumps(policy)),
                  patch.object(accept.subprocess, "check_output", side_effect=[
                      "https://github.com/owner/books", b'{"full_name":"owner/books","default_branch":"trunk"}']),
                  self.assertRaisesRegex(ValueError, "invalid .*checks")):
                accept.acceptance_binding()

    def test_pr_acceptance_checks_deployment_and_registered_native_jobs(self):
        prover = "the-omega-institute/lean4human-prover-template"
        sha = "a" * 40
        for repo, branch, common, supplemental, native in (
            ("owner/books", "trunk", ["Check"], {}, False),
            ("owner/books", "trunk", ["Check", "check"], {}, True),
            ("owner/books", "trunk", ["Check"], {"OWNER/BOOKS": ["check"]}, True),
            ("owner/books", "trunk", ["Check"], {"owner/other": ["check"]}, False),
            (prover, "main", ["Check", "check"], {}, True),
        ):
            policy = json.dumps({"required_checks": common, "additional_required_checks_by_repository": supplemental})
            metadata = json.dumps({"full_name": repo, "default_branch": branch}).encode()
            pr = json.dumps({"merged": True, "base": {"ref": branch, "repo": {"full_name": repo}},
                             "merge_commit_sha": sha, "html_url": "pr", "head": {"sha": "b" * 40}}).encode()
            origin = f"git@github.com:{repo}.git\n"
            def read_policy(path, *, encoding=None):
                self.assertEqual(path, Path(".chrono-harness/pr-policy.json"))
                return policy

            with (self.subTest(repo=repo, common=common, supplemental=supplemental),
                  patch.object(accept.Path, "read_text", autospec=True, side_effect=read_policy),
                  patch.object(accept.sys, "argv", ["harness-accept", "--pr", "7"]),
                  patch.object(accept.subprocess, "check_output",
                               side_effect=[origin, metadata, pr, origin, metadata]) as command,
                  patch("builtins.print") as output,
                  patch.object(accept, "verify_run", return_value="success") as verify):
                accept.main()
                expected = []
                if native:
                    expected.append(call(repo, branch, sha, "file-checks.yml", "check",
                                         "Require native result and assigned shard jobs"))
                if repo == prover:
                    expected.append(call(repo, branch, sha, "file-checks.yml", "Select standalone book tests",
                                         "Verify the prover publisher installation"))
                expected.append(call(repo, branch, sha, "pages.yml", "Deploy", "Deploy to GitHub Pages"))
                self.assertEqual(verify.call_args_list, expected)
                receipt = json.loads(output.call_args.args[0])
                self.assertEqual("setup" in receipt, repo == prover)
                self.assertEqual("file_checks" in receipt, native)
                verify.reset_mock()
                with patch.object(accept.sys, "argv", ["harness-accept", "--landed", sha]):
                    accept.main()
                binding = [call(["git", "remote", "get-url", "origin"], text=True), call(["gh", "api", f"repos/{repo}"])]
                self.assertEqual(command.call_args_list,
                                 [*binding, call(["gh", "api", f"repos/{repo}/pulls/7"]), *binding])
                verify.assert_called_once_with(repo, branch, sha, "file-checks.yml", "check",
                                               "Require native result and assigned shard jobs")

    def test_wrong_installed_version_stops_before_release_lookup(self):
        with patch.object(accept, "file_at", return_value=b'[template]\nrepo="test/books"\nversion="1.0.0"'):
            with self.assertRaisesRegex(ValueError, "has template 1.0.0"):
                accept.verify_release("test/consumer", "a"*40, "v2.0.0")

    def test_covering_pages_requires_ancestry_and_preserves_landed_paths(self):
        landed, deployed = "a" * 40, "b" * 40
        with patch.object(accept.subprocess, "run") as run, patch.object(accept.subprocess, "check_output") as diff:
            run.return_value.returncode = 1
            with self.assertRaisesRegex(ValueError, "descendant"):
                accept.verify_covering_tree(landed, deployed)
            diff.assert_not_called()
            run.return_value.returncode = 0
            diff.side_effect = [b"old\0new\0", b"chapter\0", b"old\0new\0", b"old\0"]
            accept.verify_covering_tree(landed, deployed)
            with self.assertRaisesRegex(ValueError, "old"):
                accept.verify_covering_tree(landed, deployed)
            self.assertEqual(run.call_args.args[0], ["git", "merge-base", "--is-ancestor", landed, deployed])
            self.assertEqual(diff.call_args_list[0].args[0][-3:], [landed + "^1", landed, "--"])
            self.assertEqual(diff.call_args_list[1].args[0][-3:], [landed, deployed, "--"])


    def test_covering_pages_preserves_the_cited_statement_after_a_neighbor_changes(self):
        landed, deployed = "a" * 40, "b" * 40
        path = "books/example/zh/chapter.md"
        opening = '::: {.theorem #thm-a title="A" status="written-proof" proof="p"}'
        cited = '::: {.theorem #thm-a title="A" lean="D5/Example/Source.Result"}'
        prior = f"{opening}\nThe exact statement.\n:::\n\nBefore.\n"
        merged = prior.replace(opening, cited)
        live = merged.replace("Before.", "After.")

        def verify(result, covering, *, release=False):
            def git(args):
                if args[1] == "diff":
                    return f"{path}\0".encode()
                self.assertEqual(args[1], "show")
                return {
                    f"{landed}^1:{path}": prior,
                    f"{landed}:{path}": result,
                    f"{deployed}:{path}": covering,
                }[args[2]].encode()

            with patch.object(accept.subprocess, "run") as ancestor, \
                 patch.object(accept.subprocess, "check_output", side_effect=git):
                ancestor.return_value.returncode = 0
                accept.verify_covering_tree(landed, deployed, release=release)

        verify(merged, live)
        with self.assertRaisesRegex(ValueError, path):
            verify(merged, live.replace("The exact statement.", "A different claim."))
        with self.assertRaisesRegex(ValueError, path):
            verify(merged, "~~~text\n" + live + "~~~\n")
        with self.assertRaisesRegex(ValueError, path):
            verify(merged.replace("Before.", "Also edited."), live)
        with self.assertRaisesRegex(ValueError, path):
            verify(merged, live, release=True)

    def test_covering_pages_preserves_exact_chapter_paragraph_edits(self):
        prior = ("# Chapter\n\nOpening context.\n\nFollowing context.\n\n"
                 "Older conclusion.\n\nClosing context.\n\n## Other section\n\nEarlier text.\n")
        merged = prior.replace(
            "Opening context.\n\n",
            "Opening context.\n\nFirst finding.\n\n第二项结果。\n\nThird finding.\n\n"
        ).replace("Older conclusion.", "Revised conclusion.")
        live = merged.replace("Earlier text.", "Later text.").replace(
            "# Chapter\n\n", "# Chapter\n\nNew introduction.\n\n")
        self.assertTrue(accept.covers_prose_edits(prior, merged, live))
        for bad in (
            live.replace("第二项结果。\n\n", ""),
            live.replace("Revised conclusion.", "Older conclusion."),
            live.replace("First finding.", "Changed finding."),
            live + "\nFirst finding.\n",
            live.replace("Opening context.", "Changed context."),
            live.replace("First finding.\n\n第二项结果。", "第二项结果。\n\nFirst finding."),
            live.replace("# Chapter", "# Different chapter"),
            "~~~markdown\n" + live + "~~~\n",
            "<!--\n" + live + "-->\n",
            "<div hidden>\n\n" + live + "\n</div>\n",
        ):
            with self.subTest(deployed=bad):
                self.assertFalse(accept.covers_prose_edits(prior, merged, bad))
        self.assertFalse(accept.covers_prose_edits(prior, prior, live))

    def test_covering_pages_keeps_prose_under_the_same_setext_heading(self):
        landed, deployed = "a" * 40, "b" * 40
        path = "books/example/zh/chapter.md"
        block = "Left anchor.\n\nNew claim.\n\nRight anchor.\n\n"

        for positive, negative, newline, unambiguous in (
            ("Positive results\n---", "Negative results\n---", "\n", True),
            ("Positive results\n---", "Negative results\n---", "\r\n", True),
            ("Positive results\n  ---  ", "  ## Negative results", "\n", True),
            ("Positive results\n===\n\n## Results", "Negative results\n===\n\n## Results", "\n", True),
            ("Positive\nresults\n---", "Negative\nresults\n---", "\n", False),
            ("Results\n---", "Results\n---", "\n", False),
        ):
            merged = f"# Chapter\n\n{positive}\n\n{block}Other text.\n\n{negative}\n\nEarlier text.\n"
            prior = merged.replace("New claim.", "Old claim.")
            moved = merged.replace(block, "").replace("Earlier text.", block + "Earlier text.")
            unrelated = merged.replace("Earlier text.", "Later text.")

            def verify(covering, *, release=False):
                with (patch.object(accept.subprocess, "run", return_value=SimpleNamespace(returncode=0)),
                      patch.object(accept.subprocess, "check_output", side_effect=[
                          f"{path}\0".encode(), f"{path}\0".encode(),
                          *(text.replace("\n", newline).encode() for text in (prior, merged, covering)),
                      ])):
                    accept.verify_covering_tree(landed, deployed, release=release)

            with self.subTest(positive=positive, negative=negative, newline=newline, edit="move"):
                with self.assertRaisesRegex(ValueError, path):
                    verify(moved)
            if unambiguous:
                with self.subTest(positive=positive, negative=negative, newline=newline, edit="unrelated"):
                    verify(unrelated)
                    with self.assertRaisesRegex(ValueError, path):
                        verify(unrelated, release=True)

    def test_covering_pages_respects_rendered_section_boundaries(self):
        landed, deployed = "a" * 40, "b" * 40
        path = "books/example/zh/chapter.md"
        block = "Left anchor.\n\nNew claim.\n\nRight anchor.\n\n"
        fixtures = [
            ("list_top_level",
             "# Positive\n\n- Note.\n\n  Shared label\n  ===\n\n{block}Other text.\n\n# Negative\n\nLater text.\n",
             "# Positive\n\nOther text.\n\n# Negative\n\n- Note.\n\n  Shared label\n  ===\n\n{block}Later text.\n",
             False),
            ("repeated_sections",
             "# Chapter\n\n Results\n---\n\n{block}First section text.\n\nResults\n---\n\nSecond section text.\n",
             "# Chapter\n\nResults\n---\n\nFirst section text.\n\n Results\n---\n\n{block}Second section text.\n",
             False),
            ("thematic_break",
             "# Chapter\n\n- Note.\n---\n\n{block}Other text.\n\n## Negative\n\nEarlier text.\n",
             "# Chapter\n\n- Note.\n---\n\n{block}Other text.\n\n## Negative\n\nLater text.\n",
             True),
        ]
        _, merged, live, covers = fixtures[1]
        fixtures.append(("repeated_sections_mixed_atx_setext", merged.replace(" Results\n---", "## Results"),
                         live.replace(" Results\n---", "## Results"), covers))
        _, merged, _, _ = fixtures[0]
        fixtures.append(("list_heading_retains_outer_section", merged,
                         merged.replace("Later text.", "Unrelated change."), True))
        fixtures.extend([
            ("same_rendered_title_with_entity",
             "# Chapter\n\n## Résultats\n\n{block}First section text.\n\n## R&eacute;sultats\n\nSecond section text.\n",
             "# Chapter\n\n## R&eacute;sultats\n\nFirst section text.\n\n## Résultats\n\n{block}Second section text.\n",
             False),
            ("thematic_break_after_link_definition",
             "# Chapter\n\n## Positive\n\n[note]: https://example.org\n---\n\n{block}Other text.\n\n## Negative\n\nLater text.\n",
             "# Chapter\n\n## Positive\n\nOther text.\n\n## Negative\n\n[note]: https://example.org\n---\n\n{block}Later text.\n",
             False),
        ])
        _, merged, _, _ = fixtures[-1]
        unrelated = merged.replace("Later text.", "Unrelated change.")
        fixtures.append(("link_definition_break_retains_section", merged, unrelated, True))
        fixtures.append(("unique_rendered_entity_title", merged.replace("Positive", "R&eacute;sultats"),
                         unrelated.replace("Positive", "R&eacute;sultats"), True))
        fixtures.append(("unmodelled_inline_heading", merged.replace("Positive", "Positive *results*"),
                         unrelated.replace("Positive", "Positive *results*"), False))
        definition = '[note]: https://example.org "Multi\nline title"'
        fixtures.append(("unmodelled_link_definition", merged.replace("[note]: https://example.org", definition),
                         unrelated.replace("[note]: https://example.org", definition), False))
        # mdBook 0.5.4 drops smart dashes, ellipses and quotes from automatic ids.
        # In particular, every run of two or more literal hyphens becomes Unicode
        # dashes, whereas a single ASCII hyphen remains part of the id.
        collisions = [
            ("same_rendered_title_with_smart_punctuation", "## Results --- follow-up",
             "## Results &mdash; follow-up"),
            ("smart_en_dash", "## Results -- follow-up", "Results &ndash; follow-up\n---"),
            ("smart_dash_without_spaces", "## Follow---up", "## Followup"),
            ("smart_ellipsis", "## Results ... follow-up", "## Results &hellip; follow-up"),
            ("smart_double_quotes", '## Results "positive"', "## Results &ldquo;positive&rdquo;"),
            ("smart_single_quotes", "## Results 'positive'", "## Results &lsquo;positive&rsquo;"),
            ("smart_apostrophe", "## Author's results", "## Author&rsquo;s results"),
        ]
        # All residue classes of pulldown-cmark's long dash runs.
        collisions.extend((f"smart_dash_run_{count}", f"## Results {'-' * count} follow-up",
                           "## Results — follow-up") for count in range(4, 10))
        for name, first, second in collisions:
            fixtures.append((name,
                             f"# Chapter\n\n{first}\n\n{{block}}First section text.\n\n{second}\n\nSecond section text.\n",
                             f"# Chapter\n\n{second}\n\nFirst section text.\n\n{first}\n\n{{block}}Second section text.\n",
                             False))
        for name, heading, other, covers in (
            ("single_hyphen_remains_distinct", "Results - follow-up", "Results -- follow-up", True),
            ("unique_smart_dash_title", "Results --- follow-up", "Other results", True),
            ("unique_smart_quotes_ellipsis", 'Results "positive" ...', "Other results", True),
            ("smart_dash_next_to_entity", "Results --&mdash;- follow-up", "Results -- follow-up", True),
            ("escaped_dash_requires_exact", r"Results \--- follow-up", "Other results", False),
            ("numeric_dash_entity_requires_exact", "Results &#45;&#45; follow-up", "Other results", False),
            ("code_dash_requires_exact", "Results `---` follow-up", "Other results", False),
        ):
            merged = f"# Chapter\n\n## {heading}\n\n{{block}}First section text.\n\n## {other}\n\nSecond section text.\n"
            fixtures.append((name, merged, merged.replace("Second section text.", "Unrelated change."), covers))
        merged = ("# Chapter\n\n## Positive\n\n{block}First section text.\n\n"
                  "## Results --- follow-up\n\nOther text.\n\n## Results &mdash; follow-up\n\nLater text.\n")
        fixtures.append(("unrelated_smart_dash_duplicates", merged,
                         merged.replace("Later text.", "Unrelated change."), True))
        for name, merged_template, live_template, covers in fixtures:
            merged, live = (template.format(block=block) for template in (merged_template, live_template))
            prior = merged.replace("New claim.", "Old claim.")

            def verify(*, release=False, exact=False):
                reads = {
                    ("git", "diff", "--no-renames", "--name-only", "-z", landed + "^1", landed, "--"): f"{path}\0",
                    ("git", "diff", "--no-renames", "--name-only", "-z", landed, deployed, "--"):
                        "" if exact else f"{path}\0",
                    ("git", "show", f"{landed}^1:{path}"): prior,
                    ("git", "show", f"{landed}:{path}"): merged,
                    ("git", "show", f"{deployed}:{path}"): merged if exact else live,
                }
                with (patch.object(accept.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as ancestry,
                      patch.object(accept.subprocess, "check_output",
                                   side_effect=lambda argv: reads[tuple(argv)].encode()) as git_read):
                    try:
                        accept.verify_covering_tree(landed, deployed, release=release)
                    finally:
                        ancestry.assert_called_once_with(["git", "merge-base", "--is-ancestor", landed, deployed])
                        if release or exact:
                            self.assertEqual(git_read.call_args_list, [
                                call(list(args)) for args in reads if args[1] == "diff"
                            ])

            with self.subTest(fixture=name, release=False):
                if covers:
                    verify()
                else:
                    with self.assertRaisesRegex(ValueError, path):
                        verify()
            with self.subTest(fixture=name, release=True):
                with self.assertRaisesRegex(ValueError, path):
                    verify(release=True)
            with self.subTest(fixture=name, exact=True):
                verify(exact=True)

    def test_covering_chapter_retains_exact_proof_block_edits(self):
        before = ("# Chapter\n\n<a id=\"earlier-result\"></a>\n\n"
                  "::: {.proof}\nAn unlabelled proof.\n:::\n\n"
                  "::: {.proof #pf-one}\nThe two cases exhaust the choices.\n:::\n\n"
                  "## Another section\n\nAn earlier paragraph.\n")
        landed = before.replace("exhaust the choices.",
                                "exhaust the choices. [Cases](lean:D5/Example.cases)")
        deployed = landed.replace("An earlier paragraph.", "A revised paragraph.")
        path = "books/example/en/chapter.md"

        def covered(original, accepted, live):
            reads = {f"landed^1:{path}": original, f"landed:{path}": accepted,
                     f"deployed:{path}": live}
            with patch.object(accept.subprocess, "check_output",
                              side_effect=lambda argv: reads[argv[2]].encode()):
                return accept.covers_chapter_changes("landed", "deployed", path)

        self.assertTrue(covered(before, landed, deployed))
        for invalid in (
            deployed.replace("D5/Example.cases", "D5/Example.other"),
            deployed.replace("The two", "The three"),
            deployed + "\n::: {.proof #pf-one}\nDuplicate.\n:::\n",
            "~~~markdown\n" + deployed + "~~~\n",
            "<!--\n" + deployed + "-->\n",
            "<div hidden>\n\n" + deployed + "\n</div>\n",
        ):
            with self.subTest(deployed=invalid):
                self.assertFalse(covered(before, landed, invalid))
        self.assertFalse(covered(before, landed.replace("# Chapter", "# Edited"), deployed))
        self.assertFalse(covered(before, landed.replace("An unlabelled proof.", "Changed."), deployed))

    def test_covering_pages_checks_prose_before_the_preserved_lock(self):
        landed, deployed = "a" * 40, "b" * 40
        path = "books/example/zh/chapter.md"
        prior = "# Chapter\n\nBefore.\n\nAfter.\n\n## Other\n\nLater.\n"
        merged = prior.replace("Before.\n\n", "Before.\n\nNew finding.\n\n")
        live = merged.replace("Later.", "Elsewhere.")
        identity = dict(schema="trureturing-books.lock.v1", repo="test/math", branch="dev",
                        commit="c" * 40, declarations={})
        accepted_lock = dict(identity, declarations={"added": {"kind": "theorem"}})
        live_lock = dict(identity, declarations={**accepted_lock["declarations"], "later": {}})
        paths = (path + "\0trureturing.lock.json\0").encode()

        def verify(chapter, lock, *, release=False):
            def git(args):
                if args[1] == "diff":
                    return paths
                self.assertEqual(args[1], "show")
                documents = {
                    f"{landed}^1:{path}": prior,
                    f"{landed}:{path}": merged,
                    f"{deployed}:{path}": chapter,
                    f"{landed}^1:trureturing.lock.json": json.dumps(identity),
                    f"{landed}:trureturing.lock.json": json.dumps(accepted_lock),
                    f"{deployed}:trureturing.lock.json": json.dumps(lock),
                }
                return documents[args[2]].encode()

            with patch.object(accept.subprocess, "run") as ancestor, \
                 patch.object(accept.subprocess, "check_output", side_effect=git):
                ancestor.return_value.returncode = 0
                accept.verify_covering_tree(landed, deployed, release=release)

        verify(live, live_lock)
        with self.assertRaisesRegex(ValueError, path):
            verify(live.replace("New finding.", "Different finding."), live_lock)
        with self.assertRaisesRegex(ValueError, "trureturing.lock.json"):
            verify(live, identity)
        with self.assertRaisesRegex(ValueError, path):
            verify(live, live_lock, release=True)

    def test_covering_pages_keeps_the_landed_lock_declaration_changes(self):
        landed, deployed = "a" * 40, "b" * 40
        old_pin, landed_pin, new_pin = "c" * 40, "d" * 40, "e" * 40
        lock = b"trureturing.lock.json\0"
        identity = dict(schema="trureturing-books.lock.v1", repo="test/math", branch="dev")
        prior = dict(identity, commit=old_pin, declarations={"removed": {}, "revised": {"line": 1}})
        merged = dict(identity, commit=old_pin, declarations={"added": {}, "revised": {"line": 2}})
        live = dict(identity, commit=new_pin, declarations={**merged["declarations"], "later": {}})

        def verify(before, result, deployed_lock, *statuses, release=False):
            with patch.object(accept.subprocess, "run") as run, \
                 patch.object(accept.subprocess, "check_output") as output, \
                 patch.object(accept, "gh_json",
                              side_effect=[{"status": status} for status in statuses]) as compare:
                run.return_value.returncode = 0
                output.side_effect = [lock, lock, *(json.dumps(r).encode() for r in
                                                    (before, result, deployed_lock))]
                accept.verify_covering_tree(landed, deployed, release=release)
            return compare

        verify(prior, merged, live, "ahead").assert_called_once_with(
            f"repos/test/math/compare/{old_pin}...{new_pin}?per_page=1")
        verify(prior, merged, dict(live, commit=old_pin), "diverged").assert_not_called()
        for changed in ({}, {"added": {}, "revised": {"line": 2}, "removed": {}}):
            with self.subTest(declarations=changed), self.assertRaisesRegex(ValueError, "trureturing.lock.json"):
                verify(prior, merged, dict(live, declarations=changed), "ahead")
        with self.assertRaisesRegex(ValueError, "trureturing.lock.json"):
            verify(prior, merged, live, "diverged")
        advanced = dict(merged, commit=landed_pin)
        self.assertEqual(verify(prior, advanced, live, "ahead", "ahead").call_args_list, [
            call(f"repos/test/math/compare/{old_pin}...{landed_pin}?per_page=1"),
            call(f"repos/test/math/compare/{landed_pin}...{new_pin}?per_page=1"),
        ])
        verify(prior, advanced, dict(live, commit=landed_pin), "ahead").assert_called_once_with(
            f"repos/test/math/compare/{old_pin}...{landed_pin}?per_page=1")
        with self.assertRaisesRegex(ValueError, "trureturing.lock.json"):
            verify(prior, advanced, live, "diverged")
        with self.assertRaisesRegex(ValueError, "trureturing.lock.json"):
            verify(prior, advanced, dict(live, commit=old_pin), "ahead", "behind")
        with self.assertRaisesRegex(ValueError, "trureturing.lock.json"):
            verify(prior, advanced, dict(live, declarations={"revised": {"line": 2}}))
        with self.assertRaisesRegex(ValueError, "trureturing.lock.json"):
            verify(prior, advanced, live, release=True)


def inventory_observations():
    """Exercise the Python adapter for the decisions checked by the Verus proof."""
    import tbook
    for major, minor in ((2, 99), (3, 10), (3, 11), (3, 13), (4, 0)):
        with patch.object(tbook.sys, "version_info", (major, minor)):
            try:
                tbook.require_python()
            except SystemExit:
                supported = False
            else:
                supported = True
            print("python", f"{major}.{minor}", str(supported).lower())
    for required in (False, True):
        for extra_file in (False, True):
            for extra_row in (False, True):
                files = ["common", "unregistered"] if extra_file else ["common"]
                rows = [row("common"), row("absent")] if extra_row else [row("common")]
                try:
                    check.registry(Tree(rows, *files), required=required)
                    outcome = "Accept"
                except ValueError as error:
                    expected_errors = {
                        f"{check.REGISTRY}: unregistered path in candidate: unregistered": "UnregisteredPath",
                        f"{check.REGISTRY}: registered path absent from candidate: absent": "AbsentPath",
                    }
                    outcome = expected_errors[str(error)]
                print("registry", str(required).lower(), str(extra_file).lower(), str(extra_row).lower(), outcome)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "plain").touch()
        (root / "dir").mkdir()
        (root / "file-link").symlink_to("plain")
        (root / "dir-link").symlink_to("dir", target_is_directory=True)
        (root / "dangling").symlink_to("absent")
        paths = ["plain", "dir", "file-link", "dir-link", "dangling", "absent"]
        listed = ("\0".join(paths) + "\0").encode()
        with patch.object(testing.subprocess, "check_output", return_value=listed):
            observed = testing.WorkingTree(root).files
        for path in paths:
            print("working", path, str(path in observed).lower())

    for name in ("file-checks", "pages", "unrecognized-workflow"):
        path = f".github/workflows/{name}.yml"
        print("maintenance", name, str(check.plan._harness_maintenance(path)).lower())

    from itertools import product
    from test_verification import gha_if

    workflow = (check.ROOT / ".github/workflows/template-release.yml").read_text()
    publish = workflow.split("\n  publish:\n", 1)[1].split("    runs-on:", 1)[0]
    guard = " ".join(publish.split("    if: >-", 1)[1].split())
    statuses = ("success", "skipped", "failure", "cancelled")
    for cancelled, verify, site, ci, reused in product((False, True), statuses, statuses, statuses, (False, True)):
        context = {"needs.verify.result": verify, "needs.site.result": site, "needs.ci.result": ci,
                   "needs.verify.outputs.verified_ci": "123" if reused else ""}
        allowed = gha_if(guard, event="push", ref="refs/tags/v1", context=context, cancelled=cancelled)
        print("release", str(cancelled).lower(), verify, site, ci, str(reused).lower(), str(allowed).lower())


def check_managed_program_status(paths):
    import hashlib
    import os
    from tbook import template

    root = check.ROOT
    for name in paths:
        path = root / name
        if path.is_symlink():
            expected = template.Entry(hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest(), template.MODE_LINK)
        else:
            mode = template.MODE_EXEC if path.stat().st_mode & 0o111 else template.MODE_FILE
            expected = template.Entry(hashlib.sha256(path.read_bytes()).hexdigest(), mode)
        if template.file_entry(path) != expected:
            raise AssertionError(f"incorrect installed template fingerprint for {name}")


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--inventory-observations"]:
        inventory_observations()
    elif sys.argv[1:2] == ["--managed-program-status"]:
        check_managed_program_status(sys.argv[2:])
    else:
        unittest.main()
