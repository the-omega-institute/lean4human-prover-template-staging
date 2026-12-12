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
