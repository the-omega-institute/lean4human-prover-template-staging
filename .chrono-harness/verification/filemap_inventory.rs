use vstd::prelude::*;

verus! {

#[derive(Debug, PartialEq, Eq)]
enum Inventory {
    Accept,
    UnregisteredPath,
    AbsentPath,
}

// These inputs are emptiness observations of the two differences computed by Python.
fn inventory(required: bool, unregistered: bool, absent: bool) -> (result: Inventory)
    ensures
        (result is Accept) == (!required || (!unregistered && !absent)),
        (result is UnregisteredPath) == (required && unregistered),
        (result is AbsentPath) == (required && !unregistered && absent),
{
    if required && unregistered { Inventory::UnregisteredPath }
    else if required && absent { Inventory::AbsentPath }
    else { Inventory::Accept }
}

// Equate the two difference observations with equality for arbitrary path sets.
proof fn inventory_agrees_with_sets<P>(files: Set<P>, rows: Set<P>)
    ensures (files =~= rows) == ((files - rows).is_empty() && (rows - files).is_empty()),
{
    if (files - rows).is_empty() && (rows - files).is_empty() {
        assert forall|p: P| files.contains(p) <==> rows.contains(p) by {
            if files.contains(p) && !rows.contains(p) { assert((files - rows).contains(p)); }
            if rows.contains(p) && !files.contains(p) { assert((rows - files).contains(p)); }
        }
    } else if files =~= rows {
        assert((files - rows) =~= Set::<P>::empty());
        assert((rows - files) =~= Set::<P>::empty());
    }
}

fn working_path(regular_file: bool, symlink: bool) -> (listed: bool)
    ensures listed == (regular_file || symlink),
{
    regular_file || symlink
}

#[derive(Clone, Copy)]
enum Workflow { FileChecks, Pages, Unknown }

fn maintenance_workflow(workflow: Workflow) -> (maintenance: bool)
    ensures maintenance == (workflow is FileChecks),
{
    match workflow {
        Workflow::FileChecks => true,
        Workflow::Pages | Workflow::Unknown => false,
    }
}

// The image build installs the npm lock and launches the browser shipped in FROM.
fn matching_driver(image: &String, package: &String, locked: &String) -> (ok: bool)
    ensures ok == (image@ == package@ && package@ == locked@),
{
    image == package && package == locked
}

// Release publication needs a verified template and a complete example site. A skipped
// CI job is admissible only when the version check found a successful CI run for the tag.
fn release_allowed(cancelled: bool, verified: bool, built: bool, ci_passed: bool, ci_skipped: bool,
                   prior_ci: bool) -> (allowed: bool)
    ensures
        allowed ==> !cancelled && verified && built,
        allowed && !ci_passed ==> ci_skipped && prior_ci,
        !cancelled && verified && built && (ci_passed || ci_skipped && prior_ci) ==> allowed,
{
    !cancelled && verified && built && (ci_passed || ci_skipped && prior_ci)
}

fn supported_python(major: u32, minor: u32) -> (supported: bool)
    ensures supported == (major > 3 || (major == 3 && minor >= 11)),
{
    major > 3 || (major == 3 && minor >= 11)
}

fn expectations() {
    let accepted = inventory(true, false, false);
    assert(accepted is Accept);
    let row_removed = inventory(true, true, false);
    assert(row_removed is UnregisteredPath);
    let file_deleted = inventory(true, false, true);
    assert(file_deleted is AbsentPath);
    let renamed = inventory(true, true, true);
    assert(renamed is UnregisteredPath);
    let legacy = inventory(false, true, true);
    assert(legacy is Accept);
    let directory_link = working_path(false, true);
    assert(directory_link);
    let deleted = working_path(false, false);
    assert(!deleted);
}

}

// Check the proof's observable decisions at the real Python selection and
// filesystem boundaries. The fixed inputs let the driver run without Git.
#[verifier::external]
fn main() {
    let recipe = include_str!("../../tools/container/Dockerfile");
    let image = recipe.lines()
        .find_map(|line| line.strip_prefix("FROM mcr.microsoft.com/playwright:v"))
        .expect("Playwright base image")
        .split_once('-').expect("Playwright version and distribution").0.to_owned();
    let npm = std::process::Command::new("node")
        .args(["-p", "require('./package.json').devDependencies['playwright-chromium'] + ' ' + require('./package-lock.json').packages['node_modules/playwright-chromium'].version"])
        .output().expect("read Playwright package and lock");
    assert!(npm.status.success(), "{}", String::from_utf8_lossy(&npm.stderr));
    let versions = String::from_utf8(npm.stdout).expect("npm versions");
    let (package, locked) = versions.trim_end().split_once(' ').expect("two npm versions");
    assert!(matching_driver(&image, &package.to_owned(), &locked.to_owned()),
        "Playwright image {image}, npm package {package}, and npm lock {locked} must match");
    // These managed programs pass through the Books template updater. Check the bytes
    // classified by its status command and include them in the native compiler receipt.
    let managed_programs = [
        (".chrono-harness/check-template-host.sh", include_bytes!("../check-template-host.sh").as_slice()),
        (".chrono-harness/ci/bootstrap.sh", include_bytes!("../ci/bootstrap.sh").as_slice()),
        (".chrono-harness/install-tools.sh", include_bytes!("../install-tools.sh").as_slice()),
        (".chrono-harness/setup.sh", include_bytes!("../setup.sh").as_slice()),
        (".chrono-harness/verification/check-copier.py", include_bytes!("check-copier.py").as_slice()),
        (".chrono-harness/verification/template_setup.rs", include_bytes!("template_setup.rs").as_slice()),
        (".config/mise/conf.d/selected-chrono-harness.toml", include_bytes!("../../.config/mise/conf.d/selected-chrono-harness.toml").as_slice()),
        (".config/mise/conf.d/template-bootstrap.toml", include_bytes!("../../.config/mise/conf.d/template-bootstrap.toml").as_slice()),
        (".github/roadmap.cjs", include_bytes!("../../.github/roadmap.cjs").as_slice()),
        (".github/workflows/dependabot-auto-merge.yml", include_bytes!("../../.github/workflows/dependabot-auto-merge.yml").as_slice()),
        (".github/workflows/stable-dependencies.yml", include_bytes!("../../.github/workflows/stable-dependencies.yml").as_slice()),
        ("tools/ci/harness_release.py", include_bytes!("../../tools/ci/harness_release.py").as_slice()),
        ("tools/tests/test_stable_dependencies.py", include_bytes!("../../tools/tests/test_stable_dependencies.py").as_slice()),
    ];
    let mut observation = std::process::Command::new("python3");
    observation.args(["-B", "tools/tests/test_harness.py", "--managed-program-status"]);
    for (path, compiled) in managed_programs {
        assert_eq!(std::fs::read(path).expect(path).as_slice(), compiled, "{path} changed since compilation");
        observation.arg(path);
    }
    let status = observation.env("PYTHONPATH", "tools").output().expect("inspect managed book programs");
    assert!(status.status.success(), "{}", String::from_utf8_lossy(&status.stderr));
    for (path, compiled) in [
        ("package.json", include_bytes!("../../package.json").as_slice()),
        ("package-lock.json", include_bytes!("../../package-lock.json").as_slice()),
        ("tools/container/Dockerfile", recipe.as_bytes()),
        ("tools/container/prepare.py", include_bytes!("../../tools/container/prepare.py").as_slice()),
        (".github/actions/setup/action.yml", include_bytes!("../../.github/actions/setup/action.yml").as_slice()),
        (".github/workflows/toolchain-image.yml", include_bytes!("../../.github/workflows/toolchain-image.yml").as_slice()),
        (".github/workflows/ci.yml", include_bytes!("../../.github/workflows/ci.yml").as_slice()),
        (".github/workflows/lean-verify.yml", include_bytes!("../../.github/workflows/lean-verify.yml").as_slice()),
        (".github/workflows/template-sync.yml", include_bytes!("../../.github/workflows/template-sync.yml").as_slice()),
        (".github/workflows/trureturing-bump.yml", include_bytes!("../../.github/workflows/trureturing-bump.yml").as_slice()),
        (".github/workflows/pages.yml", include_bytes!("../../.github/workflows/pages.yml").as_slice()),
        ("tools/ci/resolve-toolchain.sh", include_bytes!("../../tools/ci/resolve-toolchain.sh").as_slice()),
        (".github/workflows/template-release.yml", include_bytes!("../../.github/workflows/template-release.yml").as_slice()),
        (".github/workflows/release.yml", include_bytes!("../../.github/workflows/release.yml").as_slice()),
        (".chrono-harness/verification/check.sh", include_bytes!("check.sh").as_slice()),
        (".chrono-harness/verification/proof-runtime.sh", include_bytes!("proof-runtime.sh").as_slice()),
        (".chrono-harness/verification/proof-python.py", include_bytes!("proof-python.py").as_slice()),
        (".github/workflows/book-exports.yml", include_bytes!("../../.github/workflows/book-exports.yml").as_slice()),
        ("tools/ci/book_exports.py", include_bytes!("../../tools/ci/book_exports.py").as_slice()),
        ("tools/tests/test_ci_book_exports.py", include_bytes!("../../tools/tests/test_ci_book_exports.py").as_slice()),
        ("tools/ci/file_shards.py", include_bytes!("../../tools/ci/file_shards.py").as_slice()),
        ("tools/tests/test_file_shards.py", include_bytes!("../../tools/tests/test_file_shards.py").as_slice()),
        ("tools/tbook/__init__.py", include_bytes!("../../tools/tbook/__init__.py").as_slice()),
        ("tools/tbook/__main__.py", include_bytes!("../../tools/tbook/__main__.py").as_slice()),
        ("tools/tbook/doctor.py", include_bytes!("../../tools/tbook/doctor.py").as_slice()),
        ("tools/ci/harness_check.py", include_bytes!("../../tools/ci/harness_check.py").as_slice()),
        ("tools/ci/run.py", include_bytes!("../../tools/ci/run.py").as_slice()),
        ("tools/tests/test_ci_transport.py", include_bytes!("../../tools/tests/test_ci_transport.py").as_slice()),
        ("tools/ci/plan.py", include_bytes!("../../tools/ci/plan.py").as_slice()),
        ("theme/film/build.py", include_bytes!("../../theme/film/build.py").as_slice()),
        ("theme/film/common.py", include_bytes!("../../theme/film/common.py").as_slice()),
        ("theme/film/film.sh", include_bytes!("../../theme/film/film.sh").as_slice()),
        ("theme/film/mix.py", include_bytes!("../../theme/film/mix.py").as_slice()),
        ("tools/ci/films.py", include_bytes!("../../tools/ci/films.py").as_slice()),
        ("tools/tbook/film.py", include_bytes!("../../tools/tbook/film.py").as_slice()),
        ("tools/tbook/film_inputs.py", include_bytes!("../../tools/tbook/film_inputs.py").as_slice()),
        ("tools/tests/test_film.py", include_bytes!("../../tools/tests/test_film.py").as_slice()),
        ("tools/tests/test_pin_sources.py", include_bytes!("../../tools/tests/test_pin_sources.py").as_slice()),
        ("tools/tests/test_ci_performance.py", include_bytes!("../../tools/tests/test_ci_performance.py").as_slice()),
        ("tools/tbook/github.py", include_bytes!("../../tools/tbook/github.py").as_slice()),
        ("tools/tbook/lean.py", include_bytes!("../../tools/tbook/lean.py").as_slice()),
        ("tools/tbook/requests.py", include_bytes!("../../tools/tbook/requests.py").as_slice()),
        ("tools/tests/test_github.py", include_bytes!("../../tools/tests/test_github.py").as_slice()),
        ("tools/ci/testing.py", include_bytes!("../../tools/ci/testing.py").as_slice()),
        ("tools/tests/test_harness.py", include_bytes!("../../tools/tests/test_harness.py").as_slice()),
        ("tools/tests/test_verification.py", include_bytes!("../../tools/tests/test_verification.py").as_slice()),
        ("tools/tests/test_ci_viz_slow.py", include_bytes!("../../tools/tests/test_ci_viz_slow.py").as_slice()),
    ] {
        assert_eq!(std::fs::read(path).expect(path).as_slice(), compiled, "{path} changed since compilation");
    }
    let mut expected = Vec::new();
    for (major, minor) in [(2, 99), (3, 10), (3, 11), (3, 13), (4, 0)] {
        expected.push(format!("python {major}.{minor} {}", supported_python(major, minor)));
    }
    for required in [false, true] {
        for extra_file in [false, true] {
            for extra_row in [false, true] {
                let outcome = inventory(required, extra_file, extra_row);
                expected.push(format!("registry {required} {extra_file} {extra_row} {outcome:?}"));
            }
        }
    }
    for (name, file, link) in [("plain", true, false), ("dir", false, false),
        ("file-link", true, true), ("dir-link", false, true), ("dangling", false, true),
        ("absent", false, false)] {
        expected.push(format!("working {name} {}", working_path(file, link)));
    }
    for (name, workflow) in [("file-checks", Workflow::FileChecks),
        ("pages", Workflow::Pages), ("unrecognized-workflow", Workflow::Unknown)] {
        expected.push(format!("maintenance {name} {}", maintenance_workflow(workflow)));
    }
    let statuses = ["success", "skipped", "failure", "cancelled"];
    for cancelled in [false, true] {
        for verify in statuses {
            for site in statuses {
                for ci in statuses {
                    for reused in [false, true] {
                        let allowed = release_allowed(cancelled, verify == "success", site == "success",
                            ci == "success", ci == "skipped", reused);
                        expected.push(format!("release {cancelled} {verify} {site} {ci} {reused} {allowed}"));
                    }
                }
            }
        }
    }
    let result = std::process::Command::new("python3")
        .args(["-B", "tools/tests/test_harness.py", "--inventory-observations"])
        .env("PYTHONPATH", "tools")
        .output().expect("run inventory observations");
    assert!(result.status.success(), "{}", String::from_utf8_lossy(&result.stderr));
    assert_eq!(String::from_utf8(result.stdout).unwrap().lines().collect::<Vec<_>>(), expected);
    let impact = std::process::Command::new("python3")
        .args(["-B", "-m", "unittest", "test_ci_performance.AffectedPlanTest.test_collaboration_ownership_additions_do_not_select_publication_outputs",
            "test_ci_performance.FilmLockImpactTest", "test_film.VideoUnitTest",
            "test_pin_sources.PinSources.test_film_current_basis_does_not_rewrite_historical_provenance",
            "test_ci_performance.PostBuildSelectionTest", "test_ci_transport.BrowserShardTests", "test_file_shards", "test_ci_book_exports",
            "test_template.NoBooksTests.test_release_plan_skips_only_the_current_repository_layer_version",
            "test_verification.ExportRegressionWorkflowTests"])
        .env("PYTHONPATH", "tools:tools/tests")
        .output().expect("run workflow impact regression");
    assert!(impact.status.success(), "{}", String::from_utf8_lossy(&impact.stderr));
    let toolchain = std::process::Command::new("python3")
        .args(["-B", "-m", "unittest",
            "test_github.EvidenceRequestsTest", "test_harness.ProofRuntimeTests",
            "test_verification.BuildCacheWorkflowTests.test_pr_toolchain_uses_a_published_digest_and_falls_back_for_missing_inputs",
            "test_verification.BuildCacheWorkflowTests.test_image_build_prepares_stills_for_the_example_tests",
            "test_verification.BuildCacheWorkflowTests.test_pdf_and_epub_jobs_see_the_same_system_fonts",
            "test_verification.BuildCacheWorkflowTests.test_chromium_install_is_bounded_and_cleans_up_on_linux",
            "test_verification.BuildCacheWorkflowTests.test_system_package_installation_has_apt_deadlines"])
        .env("PYTHONPATH", "tools:tools/tests")
        .output().expect("run book toolchain matrix regression");
    assert!(toolchain.status.success(), "{}", String::from_utf8_lossy(&toolchain.stderr));
    println!("Inventory decisions match Python for 8 registry, 6 filesystem, 16 baseline, 4 component installation 4 workflow classification cases and 256 template release publication cases.");
}
