#![allow(unexpected_cfgs)]
#[cfg(verus_keep_ghost)]
#[path = "../src/lib.rs"]
mod layer;
use layer::{history, layout, paper, policy};
#[cfg(not(verus_keep_ghost))]
use mathesis_layer as layer;
#[cfg(verus_keep_ghost)]
use vstd::prelude::*;

#[cfg_attr(verus_keep_ghost, verus_spec(requires holds))]
fn expect(holds: bool) {
    assert!(holds);
}

#[cfg_attr(not(verus_keep_ghost), test)]
#[cfg_attr(verus_keep_ghost, verus_verify)]
fn topic_input_ownership() {
    use layout::owns_topic_input as owns;
    expect(owns(false, true, true, true, "problem.json"));
    expect(!owns(true, true, true, true, "problem.json"));
    expect(!owns(false, false, true, true, "problem.json"));
    expect(!owns(false, true, false, true, "problem.json"));
    expect(!owns(false, true, true, false, "problem.json"));
    expect(!owns(false, true, true, true, "problem.json.bak"));
    expect(!owns(false, true, true, true, "sub/problem.json"));
    let note = "paper/note.tex";
    expect(owns(false, true, true, true, note));
    expect(!owns(true, true, true, true, note));
    expect(!owns(false, false, true, true, note));
    expect(!owns(false, true, false, true, note));
    expect(!owns(false, true, true, false, note));
    expect(!owns(false, true, true, true, "paper"));
    expect(!owns(false, true, true, true, "paper/Note.tex"));
    expect(!owns(false, true, true, true, "paper/sub/note.tex"));
    expect(!owns(false, true, true, true, "paper/note.tex.bak"));
    expect(!owns(false, true, true, true, "paper/paper.pdf"));
}

#[cfg(not(verus_keep_ghost))]
#[test]
fn topic_note_files() {
    use std::fs;
    let dir = tempfile::tempdir().unwrap();
    let root = dir.path();
    let paper = root.join("paper");
    let note = paper.join("note.tex");
    let admitted = || layout::topic_note(root, false, true, true).unwrap();
    assert!(!admitted());
    fs::create_dir(&paper).unwrap();
    assert!(!admitted());
    fs::create_dir(&note).unwrap();
    assert!(!admitted());
    fs::remove_dir(&note).unwrap();
    for bad in [vec![], vec![0xff], vec![b'a', 0], vec![b'x'; 262145]] {
        fs::write(&note, bad).unwrap();
        assert!(!admitted());
    }
    for blank in [" \t\r\n", "\u{3000}\u{a0}"] {
        fs::write(&note, blank).unwrap();
        assert!(!admitted(), "{blank:?}");
    }
    fs::write(&note, "x").unwrap();
    assert!(admitted());
    assert!(!layout::topic_note(root, true, true, true).unwrap());
    assert!(!layout::topic_note(root, false, false, true).unwrap());
    assert!(!layout::topic_note(root, false, true, false).unwrap());
    fs::write(&note, "π".repeat(131072)).unwrap();
    assert!(admitted());
    #[cfg(unix)]
    {
        use std::os::unix::fs::{symlink, PermissionsExt};
        fs::set_permissions(&note, fs::Permissions::from_mode(0o755)).unwrap();
        assert!(!admitted());
        fs::remove_file(&note).unwrap();
        fs::write(root.join("note.tex"), "x").unwrap();
        symlink("../note.tex", &note).unwrap();
        assert!(!admitted());
        fs::remove_file(&note).unwrap();
        fs::remove_dir(&paper).unwrap();
        symlink(".", &paper).unwrap();
        assert!(!admitted());
    }
}

#[cfg_attr(not(verus_keep_ghost), test)]
#[cfg_attr(verus_keep_ghost, verus_verify)]
fn authoring_and_maintenance() {
    expect(policy::fresh_paper(false, false));
    expect(!policy::fresh_paper(false, true));
    expect(!policy::fresh_paper(true, false));
    expect(policy::may_import(true, "README.md"));
    expect(!policy::may_import(true, "paper.pdf"));
    expect(policy::may_import(false, "paper.pdf"));
    expect(layout::owns_proof_layout(false, true));
    expect(!layout::owns_proof_layout(false, false));
    expect(!layout::apply_moves(false, true));
    expect(layout::apply_moves(true, true));
    match layout::tidy_issue(true, false, true) {
        layout::Tidy::Preserve => (),
        _ => expect(false),
    }
    match layout::tidy_issue(true, true, true) {
        layout::Tidy::MoveExample => (),
        _ => expect(false),
    }
    match layout::tidy_issue(true, false, false) {
        layout::Tidy::MoveEntry => (),
        _ => expect(false),
    }
}

#[cfg_attr(not(verus_keep_ghost), test)]
#[cfg_attr(verus_keep_ghost, verus_verify)]
fn publication_and_recovery() {
    expect(paper::complete_enough(false, false, true));
    expect(!paper::complete_enough(true, false, false));
    expect(!paper::complete_enough(false, true, true));
    expect(paper::complete_enough(true, true, false));
    match policy::release("paper-v2", "v2", "paper-v2", false) {
        policy::Release::Prepare => (),
        _ => expect(false),
    }
    match policy::release("v2", "v2", "paper-v2", true) {
        policy::Release::OutputExists => (),
        _ => expect(false),
    }
    match policy::release("paper-v1", "v2", "paper-v2", false) {
        policy::Release::WrongTag => (),
        _ => expect(false),
    }
    expect(history::may_restore(false, None, "abc"));
    expect(history::may_restore(true, Some("abc"), "abc"));
    expect(!history::may_restore(true, Some("other"), "abc"));
}
