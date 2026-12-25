#![allow(unexpected_cfgs)]
#[cfg(verus_keep_ghost)]
use vstd::prelude::*;

#[cfg_attr(verus_keep_ghost, verus_spec(ok => ensures ok == (selected || installed_registry)))]
pub fn owns_proof_layout(selected: bool, installed_registry: bool) -> bool {
    selected || installed_registry
}

#[cfg_attr(verus_keep_ghost, verus_spec(ok => ensures ok == (
    !selected && proof_owner && topic_layer && regular &&
        (path@ == "problem.json"@ || path@ == "paper/note.tex"@)
)))]
pub fn owns_topic_input(
    selected: bool,
    proof_owner: bool,
    topic_layer: bool,
    regular: bool,
    path: &str,
) -> bool {
    !selected
        && proof_owner
        && topic_layer
        && regular
        && (path == "problem.json" || path == "paper/note.tex")
}

#[cfg(not(verus_keep_ghost))]
const TOPIC_NOTE: &str = "paper/note.tex";

// The directory is justified only by this exact input. WalkDir still checks
// every sibling independently. Never follow a link to inspect the manuscript.
#[cfg(not(verus_keep_ghost))]
pub fn topic_note(
    root: &Path,
    selected: bool,
    proof_owner: bool,
    topic_layer: bool,
) -> Result<bool> {
    let Ok(path) = safe(root, TOPIC_NOTE) else {
        return Ok(false);
    };
    let Ok(m) = path.symlink_metadata() else {
        return Ok(false);
    };
    if !owns_topic_input(selected, proof_owner, topic_layer, m.is_file(), TOPIC_NOTE)
        || !(1..=256 * 1024).contains(&m.len())
    {
        return Ok(false);
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        if m.permissions().mode() & 0o111 != 0 {
            return Ok(false);
        }
    }
    let bytes = fs::read(path)?;
    Ok(std::str::from_utf8(&bytes)
        .is_ok_and(|text| !text.trim().is_empty() && !text.contains('\0')))
}

#[cfg_attr(verus_keep_ghost, verus_spec(ok => ensures ok == (apply && has_moves)))]
pub fn apply_moves(apply: bool, has_moves: bool) -> bool {
    apply && has_moves
}

pub enum Tidy {
    Preserve,
    MoveExample,
    MoveEntry,
}

#[cfg_attr(verus_keep_ghost, verus_spec(action => ensures
    (action matches Tidy::MoveExample) <==> present && unowned_example,
    (action matches Tidy::MoveEntry) <==> present && !unowned_example && !owned,
    (action matches Tidy::Preserve) <==> !present || (!unowned_example && owned),
))]
pub fn tidy_issue(present: bool, unowned_example: bool, owned: bool) -> Tidy {
    if !present {
        Tidy::Preserve
    } else if unowned_example {
        Tidy::MoveExample
    } else if owned {
        Tidy::Preserve
    } else {
        Tidy::MoveEntry
    }
}

#[cfg(not(verus_keep_ghost))]
use crate::{history, paper, proof, util::*};
#[cfg(not(verus_keep_ghost))]
use serde_json::{json as value, Value};
#[cfg(not(verus_keep_ghost))]
use std::{
    collections::BTreeSet,
    fs,
    path::{Path, PathBuf},
    process::Command,
};

#[cfg(not(verus_keep_ghost))]
pub type Issue = (String, String);
#[derive(Clone)]
#[cfg(not(verus_keep_ghost))]
pub struct Layer {
    pub assets: PathBuf,
}
#[cfg(not(verus_keep_ghost))]
impl Layer {
    pub fn new(assets: PathBuf) -> Result<Self> {
        require(
            assets.join("LAYOUT.md").is_file(),
            "Mathesis layer assets are absent",
        )?;
        Ok(Self { assets })
    }
    pub fn rules(&self) -> Result<Value> {
        let text = fs::read_to_string(self.assets.join("LAYOUT.md"))?;
        let body = text
            .split_once("```json\n")
            .and_then(|(_, s)| s.split_once("```"))
            .ok_or_else(|| invalid("LAYOUT.md has no executable JSON rules"))?
            .0;
        Ok(serde_json::from_str(body)?)
    }
    pub fn hook(&self) -> Result<Value> {
        json(&self.assets.join("site-hook.json"))
    }
}
#[cfg(not(verus_keep_ghost))]
fn contains(rules: &Value, key: &str, name: &str) -> bool {
    rules[key]
        .as_array()
        .is_some_and(|a| a.iter().any(|v| v == name))
}
#[cfg(not(verus_keep_ghost))]
pub fn record_path(name: &str, rules: &Value) -> bool {
    contains(rules, "record_files", name)
        || rules["record_directories"].as_array().is_some_and(|a| {
            a.iter().any(|d| {
                d.as_str()
                    .is_some_and(|s| name.starts_with(&(s.to_owned() + "/")))
            })
        })
}
#[cfg(not(verus_keep_ghost))]
pub fn catalog_path(name: &str, rules: &Value) -> bool {
    record_path(name, rules) || contains(rules, "catalog_front", name)
}
#[cfg(not(verus_keep_ghost))]
fn under(name: &str, entry: &str) -> bool {
    if entry.ends_with('/') {
        name.starts_with(entry)
    } else {
        name == entry
    }
}
#[cfg(not(verus_keep_ghost))]
pub fn machinery(root: &Path) -> Result<(BTreeSet<String>, BTreeSet<String>, BTreeSet<String>)> {
    let mut configs = vec![];
    let mut entries = BTreeSet::from([
        "template.toml".to_owned(),
        "template-manifest.json".to_owned(),
    ]);
    let mut metadata = BTreeSet::new();
    let mut paths = vec![root.join("template.toml")];
    paths.extend(
        list(&root.join("template.d"))?
            .into_iter()
            .filter(|p| p.extension().is_some_and(|e| e == "toml")),
    );
    for path in paths {
        let cfg = paper::config(&path)?;
        let managed = cfg["managed"].clone();
        strings(&managed["paths"])?;
        let manifest = if path == root.join("template.toml") {
            root.join("template-manifest.json")
        } else {
            path.with_extension("manifest.json")
        };
        if path != root.join("template.toml") {
            metadata.insert(
                path.strip_prefix(root)
                    .unwrap()
                    .to_string_lossy()
                    .to_string(),
            );
            metadata.insert(
                manifest
                    .strip_prefix(root)
                    .unwrap()
                    .to_string_lossy()
                    .to_string(),
            );
        }
        require(
            manifest.is_file(),
            format!(
                "{}: zone 3 requires its template manifest",
                manifest.display()
            ),
        )?;
        entries.extend(object(&json(&manifest)?["files"])?.keys().cloned());
        configs.push(managed);
    }
    entries.retain(|n| {
        configs.iter().any(|c| {
            strings(&c["paths"])
                .unwrap_or_default()
                .iter()
                .any(|p| under(n, p))
                && !c["exclude"].as_array().is_some_and(|a| {
                    a.iter()
                        .any(|p| p.as_str().is_some_and(|p| n.starts_with(p)))
                })
                && !c["owned"]
                    .as_array()
                    .is_some_and(|a| a.iter().any(|p| p.as_str().is_some_and(|p| under(n, p))))
        })
    });
    let roots = configs
        .iter()
        .flat_map(|c| strings(&c["paths"]).unwrap_or_default())
        .map(|p| p.split('/').next().unwrap().to_owned())
        .collect();
    Ok((entries, roots, metadata))
}
#[cfg(not(verus_keep_ghost))]
pub fn tree_entries(root: &Path, rules: &Value) -> Result<Vec<(PathBuf, String)>> {
    let tracked_result = Command::new("git")
        .arg("-C")
        .arg(root)
        .args(["ls-files", "--cached", "-z"])
        .output();
    let git = tracked_result.as_ref().is_ok_and(|r| r.status.success());
    let tracked: Vec<_> = tracked_result
        .as_ref()
        .ok()
        .filter(|_| git)
        .map(|r| {
            String::from_utf8_lossy(&r.stdout)
                .split('\0')
                .filter(|s| !s.is_empty())
                .map(str::to_owned)
                .collect()
        })
        .unwrap_or_default();
    let mut result = vec![];
    let mut iter = walkdir::WalkDir::new(root)
        .min_depth(1)
        .follow_links(false)
        .sort_by_file_name()
        .into_iter();
    while let Some(entry) = iter.next() {
        let entry = entry.map_err(|e| invalid(e.to_string()))?;
        let name = entry
            .path()
            .strip_prefix(root)
            .unwrap()
            .to_string_lossy()
            .to_string();
        if name == ".git" {
            if entry.file_type().is_dir() {
                iter.skip_current_dir();
            }
            continue;
        }
        let local = contains(rules, "local_only", &name)
            || contains(
                rules,
                "local_only",
                entry.file_name().to_str().unwrap_or(""),
            )
            || matches(
                r"^books/[a-z0-9]+(?:-[a-z0-9]+)*/films/\d{3}-[a-z0-9]+(?:-[a-z0-9]+)*/out$",
                &name,
            );
        let has_tracked = tracked
            .iter()
            .any(|n| n == &name || n.starts_with(&(name.clone() + "/")));
        if name == "lean/.proof-work"
            && !has_tracked
            && git
            && Command::new("git")
                .arg("-C")
                .arg(root)
                .args(["check-ignore", "-q", "--", &name])
                .status()?
                .success()
        {
            iter.skip_current_dir();
            continue;
        }
        if local
            && !has_tracked
            && (!git
                || Command::new("git")
                    .arg("-C")
                    .arg(root)
                    .args(["check-ignore", "-q", "--", &name])
                    .status()?
                    .success())
        {
            if entry.file_type().is_dir() {
                iter.skip_current_dir();
            }
            continue;
        }
        result.push((entry.path().to_owned(), name));
    }
    Ok(result)
}
#[cfg(not(verus_keep_ghost))]
pub fn review_issues(root: &Path, mapping: &Value) -> Result<Vec<Issue>> {
    let paths: Vec<_> = [
        root.join(".mathesis/REVIEW.md"),
        root.join(".mathesis/review.json"),
    ]
    .into_iter()
    .filter(|p| p.exists())
    .collect();
    if paths.len() > 1 {
        return Ok(vec![(
            ".mathesis/review.json".into(),
            "zone 1 permits only one statement review record".into(),
        )]);
    }
    if object(&mapping["results"])?.is_empty() {
        return Ok(vec![]);
    }
    if paths.is_empty() {
        return Ok(vec![(
            ".mathesis/REVIEW.md".into(),
            "zone 1 requires a statement comparison for every mapped result".into(),
        )]);
    }
    let path = &paths[0];
    let name = path
        .strip_prefix(root)
        .unwrap()
        .to_string_lossy()
        .to_string();
    let validate = || -> Result<()> {
        let results = object(&mapping["results"])?;
        if path.extension().is_some_and(|e| e == "json") {
            let review = json(path)?;
            let rows = object(&review["results"])?;
            require(
                rows.keys().collect::<BTreeSet<_>>() == results.keys().collect(),
                "review result ids differ from book mapping",
            )?;
            for (id, row) in rows {
                require(
                    [
                        "comparison_verdict",
                        "compared_public_gid",
                        "comparison_commit",
                    ]
                    .iter()
                    .all(|k| row[*k] == results[id][*k])
                        && row["scope"].as_str().is_some_and(|s| !s.trim().is_empty()),
                    format!("#{id}: comparison/scope differs"),
                )?;
            }
        } else {
            let text = fs::read_to_string(path)?;
            let mut rows = std::collections::BTreeMap::new();
            for line in text.lines() {
                let cells: Vec<_> = line
                    .trim()
                    .trim_matches('|')
                    .split('|')
                    .map(|c| c.trim().trim_matches('`').to_owned())
                    .collect();
                if cells.len() == 5 && results.contains_key(&cells[0]) {
                    require(
                        !rows.contains_key(&cells[0]),
                        format!("#{}: duplicate review row", cells[0]),
                    )?;
                    rows.insert(cells[0].clone(), cells);
                }
            }
            require(
                rows.keys().collect::<BTreeSet<_>>() == results.keys().collect(),
                "review result ids differ from book mapping",
            )?;
            for (id, row) in results {
                let cells = &rows[id];
                require(
                    cells[1] == string(&row["comparison_verdict"])?
                        && cells[2] == row["compared_public_gid"].as_str().unwrap_or("—")
                        && cells[3] == string(&row["comparison_commit"])?
                        && !cells[4].is_empty(),
                    format!("#{id}: comparison/scope differs"),
                )?;
            }
        }
        Ok(())
    };
    Ok(match validate() {
        Ok(()) => vec![],
        Err(e) => vec![(name, format!("zone 1 statement review: {e}"))],
    })
}
#[cfg(not(verus_keep_ghost))]
pub fn issues(layer: &Layer, root: &Path) -> Result<Vec<Issue>> {
    let rules = layer.rules()?;
    let (entries, roots, metadata) = machinery(root)?;
    let local_paths = strings(&rules["local_only"])?;
    let selected = root.join("paper.json").exists();
    // The installed registry owns the standalone proof layout. Its presence is
    // not catalog selection, target admission or proof validation.
    let proof_owner = owns_proof_layout(selected, root.join(proof::REGISTRY).is_file());
    let topic_layer = metadata.contains("template.d/lean4human.toml");
    let p = if selected {
        json(&safe(root, "paper.json")?)?
    } else {
        value!(null)
    };
    let mapping = if selected {
        json(&safe(root, ".mathesis/book.json")?)?
    } else {
        value!(null)
    };
    let selected_slug = if selected {
        string(&mapping["book"])?
    } else {
        ""
    };
    let has_note = topic_note(root, selected, proof_owner, topic_layer)?;
    let mut issues = BTreeSet::new();
    let mut add = |name: &str, rule: &str| {
        issues.insert((name.to_owned(), rule.to_owned()));
    };
    if selected {
        if !slug(selected_slug) {
            add(".mathesis/book.json", "zone 2 has an invalid book slug");
        }
        if mapping["book"] != p["work"]["work"]
            && !mapping["short_slug_reason"]
                .as_str()
                .is_some_and(|s| !s.trim().is_empty())
        {
            add(
                ".mathesis/book.json",
                "zone 2 slug must equal the work id or document short_slug_reason",
            );
        }
    }
    let books = safe(root, "books")?;
    let found: Vec<_> = list(&books)?
        .iter()
        .map(|p| p.file_name().unwrap().to_string_lossy().to_string())
        .collect();
    let examples = strings(&rules["reference_books"])?;
    let references: Vec<_> = found
        .iter()
        .filter(|slug| slug.as_str() != selected_slug && examples.contains(slug))
        .collect();
    if !references.is_empty() {
        let site_path = safe(root, "site.toml")?;
        let site = if site_path.is_file() {
            paper::config(&site_path)?
        } else {
            value!({})
        };
        let hide = &site["books"]["hide"];
        let patterns = if hide.is_null() {
            vec![]
        } else {
            strings(hide)?
        };
        let hides_example_prefix =
            !selected_slug.starts_with("example-") && patterns.iter().any(|p| p == "example-*");
        if selected
            && patterns.iter().any(|pattern| {
                !(examples.contains(pattern) && pattern != selected_slug
                    || pattern == "example-*" && hides_example_prefix)
            })
        {
            add(
                "site.toml",
                "zone 2 [books].hide must cover only reference books when they are present",
            );
        }
        for slug in &references {
            if !hides_example_prefix && !patterns.contains(slug) {
                add(
                    "site.toml",
                    &format!("zone 2 reference book {slug} must be hidden by [books].hide"),
                );
            }
            let path = books.join(slug);
            if !fs::symlink_metadata(&path)?.is_dir()
                || !fs::symlink_metadata(path.join("book.toml")).is_ok_and(|m| m.is_file())
            {
                add(
                    &format!("books/{slug}"),
                    "zone 2 reference book requires a directory and book.toml",
                );
            }
        }
    }
    let paper_books: Vec<_> = found
        .iter()
        .filter(|slug| !references.contains(slug))
        .cloned()
        .collect();
    if paper_books
        != if selected {
            vec![selected_slug.to_owned()]
        } else {
            vec![]
        }
    {
        add(
            "books",
            &format!(
                "zone 2 requires exactly {}; found {paper_books:?}",
                if selected {
                    format!("one book, {selected_slug}")
                } else {
                    "zero paper books in an unfilled template".into()
                }
            ),
        );
    }
    if selected {
        for name in strings(&rules["content"])? {
            let path = books.join(selected_slug).join(&name);
            if !(if name == "book.toml" {
                path.is_file()
            } else {
                path.is_dir()
            }) {
                add(
                    &format!("books/{selected_slug}/{name}"),
                    "zone 2 requires the bilingual content skeleton",
                );
            }
        }
    }
    let mut allowed = roots.clone();
    for key in ["front", "record_files", "record_directories"] {
        allowed.extend(
            strings(&rules[key])?
                .iter()
                .map(|n| n.split('/').next().unwrap().to_owned()),
        );
    }
    allowed.extend([
        "books".to_owned(),
        ".mathesis".to_owned(),
        "formalization".to_owned(),
        proof::AREA.to_owned(),
    ]);
    if selected {
        allowed.extend(strings(&rules["history_directories"])?);
    }
    let generated = if selected {
        json(&safe(root, ".mathesis/generated.json")?)?
    } else {
        value!({"sha256":{}})
    };
    let hashes = object(&generated["sha256"])?;
    let history = if selected {
        match history::files(root, string(&p["work"]["work"])?) {
            Ok(h) => h,
            Err(e) => {
                add(history::HISTORY, &e.to_string());
                value!({})
            }
        }
    } else {
        value!({})
    };
    let history = object(&history)?;
    if selected {
        let names = strings(&generated["generated_paths"])?;
        if names.len() != names.iter().collect::<BTreeSet<_>>().len()
            || names.iter().collect::<BTreeSet<_>>() != hashes.keys().collect()
        {
            add(
                ".mathesis/generated.json",
                "zone 1 generated paths/hash keys differ or are duplicated",
            );
        }
        for name in paper::REQUIRED
            .iter()
            .copied()
            .chain(strings(&rules["catalog_front"])?.iter().map(String::as_str))
        {
            if !hashes.contains_key(name) {
                add(
                    name,
                    "zone 1 required publisher file is absent from the generated manifest",
                );
            }
        }
    }
    for (path, name) in tree_entries(root, &rules)? {
        let parts: Vec<_> = name.split('/').collect();
        let m = fs::symlink_metadata(&path)?;
        let is_file = m.is_file() || m.file_type().is_symlink();
        let machine = entries.contains(&name);
        let proof_directory = proof_owner && m.is_dir() && proof::owned_path(&name);
        let frozen = record_path(&name, &rules) && hashes.contains_key(&name);
        let historic = history.contains_key(&name);
        if parts.len() == 1
            && !allowed.contains(&name)
            && !proof_directory
            && !(has_note && name == "paper" && m.is_dir())
            && !owns_topic_input(selected, proof_owner, topic_layer, m.is_file(), &name)
        {
            add(&name, "four zones: unknown root entry");
        }
        let exempt = name == "paper.pdf"
            || name == "source.archive"
            || name.starts_with("manuscript/")
            || historic;
        if is_file && !m.file_type().is_symlink() && !exempt {
            let limit = if name == proof::REGISTRY {
                proof::REGISTRY_SIZE_LIMIT
            } else {
                rules["size_limit"]
                    .as_u64()
                    .ok_or_else(|| invalid("layout size_limit missing"))?
            };
            if m.len() > limit {
                add(
                    &name,
                    &format!("all zones: exceeds {} MiB", limit / 1024 / 1024),
                );
            }
        }
        let suffix = path
            .extension()
            .map(|s| format!(".{}", s.to_string_lossy().to_lowercase()))
            .unwrap_or_default();
        if is_file && contains(&rules, "built_suffixes", &suffix) && !exempt {
            add(
                &name,
                "all zones: built output must stay outside the repository",
            );
        }
        if !machine && !frozen && !historic {
            let forbidden_dir = strings(&rules["forbidden_directories"])?.iter().any(|d| {
                &name == d || name.starts_with(&(d.clone() + "/")) || parts.contains(&d.as_str())
            });
            let lower = path.file_name().unwrap().to_string_lossy().to_lowercase();
            let forbidden_name = strings(&rules["forbidden_filenames"])?
                .iter()
                .any(|p| glob::Pattern::new(p).is_ok_and(|p| p.matches(&lower)));
            if forbidden_dir || forbidden_name {
                add(
                    &name,
                    "all zones: preparation debris/run records belong outside the repository",
                );
            }
        }
        match parts[0] {
            "books" => {
                if parts.len() == 1 && !m.is_dir() {
                    add(&name, "zone 2 requires books to be a directory");
                }
                if parts.len() > 1
                    && parts[1] != selected_slug
                    && !contains(&rules, "reference_books", parts[1])
                {
                    add(&name, "zone 2 forbids extra books");
                } else if parts.len() > 2 && !contains(&rules, "content", parts[2]) {
                    add(
                        &name,
                        "zone 2 permits only the documented book content entries",
                    );
                } else if is_file && suffix == ".py" && parts.len() > 2 && parts[2] != "figures" {
                    add(
                        &name,
                        "zone 2 permits Python source only as a reusable figure generator",
                    );
                }
            }
            "versions" => {
                if is_file && !historic {
                    add(
                        &name,
                        "zone 1 version snapshot is absent from collection-history",
                    );
                }
            }
            proof::AREA => {
                if !proof_owner {
                    add(
                        &name,
                        "paper proof support requires a selected paper or installed target registry",
                    );
                }
                if parts.len() == 1 && !m.is_dir() {
                    add(&name, "the paper proof area must be a directory");
                }
                if parts.get(1) == Some(&".proof-work") {
                    add(
                        &name,
                        "ignore the local proof workspace and keep it out of Git",
                    );
                }
            }
            _ if proof::workflow_path(&name) => {
                if !proof_owner || !m.is_file() {
                    add(
                        &name,
                        "a selected paper or installed target registry owns this proof workflow file",
                    );
                }
            }
            ".mathesis" => {
                if name != ".mathesis" && !contains(&rules, "record_metadata", &name) {
                    add(
                        &name,
                        "zone 1 permits only the manifest, book mapping and sole statement review",
                    );
                }
            }
            _ if record_path(&name, &rules) => {
                if is_file && !hashes.contains_key(&name) {
                    add(
                        &name,
                        "zone 1 paper-record file is unlisted in .mathesis/generated.json",
                    );
                }
            }
            "formalization" => {
                if parts.len() > 1 {
                    add(&name, "zone 1 permits only formalization/nodes.json");
                }
            }
            "template.d" => {
                if parts.len() > 1 && !metadata.contains(&name) {
                    add(
                        &name,
                        "zone 4 permits only installed layer configs and manifests in template.d/",
                    );
                }
            }
            _ if contains(&rules, "front", &name) => {
                if m.is_dir() {
                    add(&name, "zone 4 front entries must be files");
                }
            }
            _ if machine
                || (has_note && name == TOPIC_NOTE && m.is_file())
                || proof_directory
                || (m.is_dir() && {
                    let prefix = format!("{name}/");
                    entries
                        .iter()
                        .chain(&local_paths)
                        .any(|path| path.starts_with(&prefix))
                }) =>
            {
                ()
            }
            _ if parts.len() > 1 || roots.contains(parts[0]) => add(
                &name,
                "zone 3 path is not listed in an installed template manifest",
            ),
            _ => (),
        }
        if m.file_type().is_symlink() && !machine {
            add(
                &name,
                "paper-owned paths require real files/directories, not symlinks",
            );
        }
    }
    if selected {
        for (name, hash_value) in hashes {
            if !catalog_path(name, &rules) {
                add(
                    name,
                    "zone 1 generated manifest cannot claim content, machinery or unknown paths",
                );
            } else {
                match safe(root, name).and_then(|path| {
                    require(path.is_file(), "generated file absent")?;
                    Ok(hash(&paper::catalog_bytes(root, name)?) == string(hash_value)?)
                }) {
                    Ok(true) => (),
                    Ok(false) => add(
                        name,
                        "zone 1 generated hash mismatch against .mathesis/generated.json",
                    ),
                    Err(e) => add(name, &e.to_string()),
                }
            }
        }
        for (n, r) in review_issues(root, &mapping)? {
            add(&n, &r);
        }
        if root.join("README.md").is_file()
            && fs::read(root.join("README.md"))? != paper::front_bytes(root)?
        {
            add(
                "README.md",
                "zone 4 generated repository guide differs; run mathesis front",
            );
        }
    }
    Ok(issues.into_iter().collect())
}
#[cfg(not(verus_keep_ghost))]
pub fn check(layer: &Layer, root: &Path) -> Result<()> {
    let issues = issues(layer, root)?;
    require(
        issues.is_empty(),
        format!(
            "layout violations:\n{}",
            issues
                .iter()
                .map(|(n, r)| format!("  {n}: {r}"))
                .collect::<Vec<_>>()
                .join("\n")
        ),
    )?;
    println!("Mathesis layout: four zones OK");
    Ok(())
}
#[cfg(not(verus_keep_ghost))]
pub fn tidy(
    layer: &Layer,
    root: &Path,
    apply: bool,
    archive: Option<&Path>,
) -> Result<(Vec<PathBuf>, Vec<Issue>)> {
    let rules = layer.rules()?;
    let (entries, _, _) = machinery(root)?;
    let mapping = root.join(".mathesis/book.json");
    let mapping = if mapping.exists() {
        json(&mapping)?
    } else {
        value!({})
    };
    let selected = mapping["book"].as_str().unwrap_or("");
    let mut moves: Vec<PathBuf> = vec![];
    let mut protected = vec![];
    for (name, rule) in issues(layer, root)? {
        let mut path = root.join(&name);
        let parts: Vec<_> = name.split('/').collect();
        let unowned_example = parts.len() >= 2
            && parts[0] == "books"
            && parts[1].starts_with("example-")
            && parts[1] != selected
            && !contains(&rules, "reference_books", parts[1]);

        let owned = name == "books"
            || name.starts_with("books/")
            || contains(&rules, "record_metadata", &name)
            || name == ".mathesis"
            || name.starts_with(".mathesis/")
            || name.starts_with("formalization/")
            || name == "versions"
            || name.starts_with("versions/")
            || proof::owned_path(&name)
            || record_path(&name, &rules)
            || entries.contains(&name)
            || contains(&rules, "front", &name)
            || name.starts_with("template.d/");
        match tidy_issue(present(&path), unowned_example, owned) {
            Tidy::Preserve => {
                protected.push((name, rule));
                continue;
            }
            Tidy::MoveExample => path = root.join("books").join(parts[1]),
            Tidy::MoveEntry => (),
        }
        if !moves.iter().any(|p| path.starts_with(p)) {
            moves.retain(|p| !p.starts_with(&path));
            moves.push(path);
        }
    }
    moves.retain(|p| !protected.iter().any(|(n, _)| root.join(n).starts_with(p)));
    let archive = archive.map(|p| {
        if p.is_absolute() {
            p.to_owned()
        } else {
            root.join(p)
        }
    });
    if let Some(a) = &archive {
        let parent = a
            .parent()
            .ok_or_else(|| invalid("archive has no parent"))?
            .canonicalize()?;
        let resolved = parent.join(a.file_name().unwrap());
        require(
            !resolved.starts_with(root.canonicalize()?),
            "tidy archive must be outside the repository",
        )?;
        require(
            !present(a),
            "tidy archive already exists; choose a fresh external destination",
        )?;
    }
    moves.sort();
    protected.sort();
    protected.dedup();
    for p in &moves {
        println!(
            "{} {} -> external archive",
            if apply { "MOVE" } else { "WOULD MOVE" },
            p.strip_prefix(root).unwrap().display()
        );
    }
    for (n, r) in &protected {
        println!("PRESERVE {n}: {r}; owner repair required");
    }
    if apply_moves(apply, !moves.is_empty()) {
        let dest = match archive {
            Some(p) => {
                fs::create_dir(&p)?;
                p
            }
            None => tempfile::Builder::new()
                .prefix("mathesis-tidy-")
                .tempdir()?
                .keep(),
        };
        for p in &moves {
            move_path(p, &dest.join(p.strip_prefix(root).unwrap()))?;
        }
        println!(
            "Archived {} entries outside the repository: {}",
            moves.len(),
            dest.display()
        );
    } else if moves.is_empty() {
        println!("Tidy: no movable layout violations");
    }
    Ok((moves, protected))
}
