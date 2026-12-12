'use strict';

const { createHash } = require('node:crypto');
const { isDeepStrictEqual } = require('node:util');
const { schema } = require('./problem-input.json');
const TEMPLATE = 'the-omega-institute/lean4human-prover-template';
// Both copies carry the same upstream identity in the target registry and harness answers.
const ORIGINS = new Map([
  ['lean4human', {id:1479728351, name:TEMPLATE, actorId:363727369, login:'lean4human[bot]'}],
  ['lean4human-staging', {id:1494331159, name:TEMPLATE + '-staging', actorId:366727284, login:'lean4human-staging[bot]'}]
]);
const INPUT = 'problem.json';
const REGISTRY = 'lean/targets.json';
const ANSWERS = ['.chrono-harness/template-answers.yml', 'lean/engineering/.chrono-harness/template-answers.yml'];
const PREPARATION = 'lean/preparation/portal-publication/';
const TARGET = 'lean/targets/proposition/Target.lean';
const GENERATE = 'Generate Lean4Human manuscript';
const REGISTER = 'Register Lean4Human manuscript';
const sha256 = text => createHash('sha256').update(text).digest('hex');
const oid = text => typeof text === 'string' && /^[0-9a-f]{40}$/.test(text);
const text = value => typeof value === 'string' && !value.includes('\0');
// Match Rust str::trim in the portal, including U+0085 and excluding U+FEFF.
const nonblank = value => /\P{White_Space}/u.test(value);
const json = value => JSON.stringify(value, null, 2) + '\n';

function check(condition, message) {
  if (!condition) throw new Error(message);
}

function validate(input, repository, before) {
  check(text(schema) && input.schema === schema && input.repository === repository &&
    input.base === before && oid(before) && oid(input.templateTree), 'Invalid frozen input identity');
  check([input.title, input.statement, input.source, input.assumptions, input.lean].every(text) &&
    nonblank(input.title) && nonblank(input.lean) && (input.paperCitation === null || text(input.paperCitation)),
    'Invalid manuscript');
  const { registration: reg, manuscript: rev } = input;
  if (reg !== null) {
    check(['open-question', 'written-result'].includes(reg.kind) && Array.isArray(reg.authors) &&
      reg.authors.every(text) && text(reg.locator) && text(reg.priorCredit) &&
      reg.value && reg.reading && typeof reg.reading === 'object', 'Invalid registration');
  }
  if (rev !== null) {
    check(reg && oid(rev.previousRevision) &&
      [rev.showRegistrationKind, rev.showChineseTitle, rev.showValues].every(value => typeof value === 'boolean') &&
      [rev.chineseSource, rev.chineseAssumptions].every(value => value == null || text(value)), 'Invalid correction');
  }
}

function attribution({registration: reg, manuscript: rev}) {
  if (!rev) return '';
  let result = '\n## Source attribution\n\nAuthors: ' + reg.authors.join(', ') +
    '\n\nLocation: ' + reg.locator + '\n\n';
  if (rev.showRegistrationKind) result += 'Registration kind: \x60' + reg.kind + '\x60\n\n';
  result += reg.priorCredit + '\n\nPrevious manuscript commit: \x60' + rev.previousRevision + '\x60\n';
  for (const [heading, value] of [
    ['中文题名', rev.showChineseTitle ? reg.reading.zh?.title : null],
    ['中文题面', reg.reading.zh?.statement],
    ['中文假设', rev.chineseAssumptions],
    ['中文来源说明', rev.chineseSource],
    ['Mathematical value', rev.showValues ? reg.value.en : null],
    ['中文价值说明', rev.showValues ? reg.value.zh : null]
  ]) {
    if (value != null) {
      check(text(value), 'Invalid manuscript section');
      result += '\n## ' + heading + '\n\n' + value + '\n';
    }
  }
  return result;
}

function render(input, guide) {
  const sections = [
    ['Original statement', input.statement],
    ['Source or original work', input.source],
    ['Definitions and assumptions', input.assumptions]
  ];
  const credits = attribution(input);
  let manuscript = '# ' + input.title + '\n';
  for (const [label, value] of sections) {
    manuscript += '\n## ' + label + '\n\n' + (nonblank(value) ? value : 'None supplied.') + '\n';
  }
  manuscript += credits + '\n[Portal preparation and Lean input](' + PREPARATION + 'README.md)\n\n';
  manuscript += input.paperCitation === null ? guide : '## Original paper\n\n' + input.paperCitation;
  let preparation = '# Lean4Human publication\n\n**Status: preparing**\n\n';
  preparation += input.registration
    ? 'The portal freezes the statement below and registers the exact [Lean target](../../targets/proposition/Target.lean). The [Mathesis worksheet](../../PROPOSITION.md) describes source review and admission.\n'
    : 'The portal froze the input below with [Target.lean](Target.lean). Use these files to prepare the target and review it against the original source. Admission requires the source details, proposal, independent audit, owner merge and pinned elaboration described in the [Mathesis worksheet](../../PROPOSITION.md).\n';
  for (const [label, value] of [['Title', input.title], ...sections]) {
    preparation += '\n## ' + label + '\n\n';
    preparation += nonblank(value)
      ? value.split(/\r\n|\r|\n/).map(line => '    ' + line + '\n').join('')
      : 'None supplied.\n';
  }
  const files = {
    'README.md': manuscript,
    [PREPARATION + 'README.md']: preparation + credits,
    [PREPARATION + 'Target.lean']: input.lean
  };
  if (input.registration) files[TARGET] = input.lean;
  return files;
}

function entry(input, revision, manuscript) {
  const reg = input.registration;
  return {
    kind: reg.kind, state: 'preparing', target_digest: sha256(input.lean),
    source: {
      revision, path: 'README.md', sha256: sha256(manuscript), authors: reg.authors,
      locator: reg.locator, prior_credit: reg.priorCredit
    },
    reading: reg.reading
  };
}

function decode(blob) {
  check(blob.encoding === 'base64' && typeof blob.content === 'string', 'Unavailable file');
  return new TextDecoder('utf-8', {fatal:true, ignoreBOM:true}).decode(Buffer.from(blob.content, 'base64'));
}

function bot(actor, id, login) {
  return actor?.type === 'Bot' && actor.id === id && actor.login === login;
}

function signed(commit, id, name) {
  return bot(commit.author, id, name) &&
    commit.commit.verification?.verified === true && commit.parents.length === 1;
}

async function generate(github, ctx) {
  const repo = ctx.repo;
  const origin = ORIGINS.get(repo.owner);
  const name = repo.owner + '/' + repo.repo;
  const event = ctx.payload;
  const {before, after} = event;
  check(ctx.eventName === 'push' && event.ref === 'refs/heads/main' && ctx.ref === event.ref &&
    !event.forced && !event.created && !event.deleted && oid(after) && ctx.sha === after &&
    origin && !event.repository.fork &&
    event.repository.full_name === name && bot(event.sender, origin.actorId, origin.login),
    'Not a portal push');
  const {repos, git} = github.rest;
  const commit = async ref => {
    const {data} = await repos.getCommit({...repo, ref, per_page:100});
    check(oid(ref) && data.sha === ref, 'Wrong commit');
    return data;
  };
  const file = async (ref, path) => {
    const {data} = await repos.getContent({...repo, ref, path});
    check(data.type === 'file' && data.path === path, 'Wrong file');
    return decode(data);
  };
  const [{data: meta}, inputCommit, base] = await Promise.all([repos.get(repo), commit(after), commit(before)]);
  check(meta.id === event.repository.id && meta.full_name === name && meta.default_branch === 'main' &&
    !meta.fork && meta.template_repository?.id === origin.id &&
    meta.template_repository.full_name === origin.name && meta.template_repository.is_template === true,
    'Wrong template repository');
  check(signed(inputCommit, origin.actorId, origin.login) && inputCommit.parents[0].sha === before &&
    inputCommit.commit.message === 'Publish Lean4Human problem.json' &&
    inputCommit.files.length === 1 && inputCommit.files[0].filename === INPUT,
    'Expected one signed portal file');
  const input = JSON.parse(await file(after, INPUT));
  validate(input, name, before);
  const registry = JSON.parse(await file(before, REGISTRY));
  check(registry.schema === 'mathesis.paper-targets.v1' && registry.branch === 'main' &&
    registry.auto_merge === false && !Object.hasOwn(registry, 'primary'), 'Not a preparing registry');
  let draft;
  if (input.manuscript === null) {
    check(inputCommit.files[0].status === 'added' && base.parents.length === 0 &&
      base.commit.tree.sha === input.templateTree && registry.repository === TEMPLATE &&
      isDeepStrictEqual(registry.targets, {}), 'Expected untouched template');
    draft = render(input, await file(before,'README.md'));
    registry.repository = name;
    draft[REGISTRY] = json(registry);
    for (const path of ANSWERS) {
      const original = await file(before, path);
      const lines = original.match(/^repository: .+$/gm);
      check(lines?.length === 1 && ['repository: ' + TEMPLATE, 'repository: "' + TEMPLATE + '"'].includes(lines[0]),
        'Unexpected template answer');
      draft[path] = original.replace(lines[0], lines[0].replace(TEMPLATE,name));
    }
  } else {
    const previous = input.manuscript.previousRevision;
    check(inputCommit.files[0].status === 'modified' && registry.repository === name &&
      signed(base, 41898282, 'github-actions[bot]') && base.commit.message === REGISTER &&
      base.parents[0].sha === previous, 'Expected previous registration');
    const old = JSON.parse(await file(before,INPUT));
    validate(old, name, old.base);
    check(old.registration && old.templateTree === input.templateTree, 'Wrong original template');
    const {data: tree} = await git.getTree({...repo, tree_sha:input.templateTree});
    const readme = tree.tree.find(item => item.path === 'README.md');
    check(tree.sha === input.templateTree && !tree.truncated && readme?.type === 'blob' &&
      readme.mode === '100644' && oid(readme.sha), 'Wrong template guide');
    const guide = decode((await git.getBlob({...repo, file_sha:readme.sha})).data);
    const original = render(old, guide);
    check(isDeepStrictEqual(registry.targets, {proposition:entry(old, previous, original['README.md'])}),
      'Previous registration mismatch');
    const updated = render(input, guide);
    draft = {};
    for (const [path, expected] of Object.entries(original)) {
      check(await file(before,path) === expected, 'Previous manuscript mismatch');
      if (updated[path] !== expected) draft[path] = updated[path];
    }
    check(draft['README.md'], 'Missing correction');
  }

  // Recover only a signed prefix of this exact input's output sequence.
  let head = (await git.getRef({...repo, ref:'heads/main'})).data.object.sha;
  const existing = [];
  while (head !== after) {
    check(existing.length < (input.registration ? 2 : 1), 'Unrelated branch activity');
    const found = await commit(head);
    check(signed(found, 41898282, 'github-actions[bot]'), 'Unverified output');
    existing.unshift(found);
    head = found.parents[0].sha;
  }
  async function apply(headline, changes) {
    const prior = existing.shift();
    if (prior) {
      check(prior.commit.message === headline &&
        isDeepStrictEqual(prior.files.map(f=>f.filename).sort(),Object.keys(changes).sort()),
        'Conflicting generated commit');
      for (const [path, expected] of Object.entries(changes)) {
        check(await file(prior.sha,path) === expected, 'Conflicting generated file');
      }
      return prior.sha;
    }
    const input = {
      branch: {repositoryNameWithOwner:name, branchName:'main'}, expectedHeadOid:head, message:{headline},
      fileChanges:{additions:Object.entries(changes).map(([path, value])=>({
        path, contents:Buffer.from(value).toString('base64')
      }))}
    };
    const result = await github.graphql(
      'mutation($input:CreateCommitOnBranchInput!){createCommitOnBranch(input:$input){commit{oid}}}', {input});
    const sha = result.createCommitOnBranch.commit.oid;
    check(oid(sha), 'Missing generated commit');
    return sha;
  }
  head = await apply(GENERATE, draft);
  if (input.registration) {
    registry.targets = {proposition:entry(input, head, draft['README.md'])};
    await apply(REGISTER, {[REGISTRY]:json(registry)});
  }
}

module.exports = generate;
