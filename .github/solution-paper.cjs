'use strict';

const fs = require('node:fs');
const {createHash} = require('node:crypto');
const {execFileSync} = require('node:child_process');
const {isUtf8} = require('node:buffer');

const NOTE = 'paper/note.tex';
const SOLUTION = 'lean/proofs/proposition/Solution.lean';
const REGISTRY = 'lean/targets.json';
const TARGET = 'lean/targets/proposition/Target.lean';
const MAX_PDF = 16 * 1024 * 1024;
const APP = 'lean4human-staging[bot]';
const topic = /^L4H-[0-9]{8}-[0-9]{6}-[0-9A-F]{4}(?:[0-9A-F]{2}){0,6}-(?=[A-Za-z0-9-]*[A-Za-z])[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$/;
const oid = value => typeof value === 'string' && /^[0-9a-f]{40}$/.test(value);
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const publisher = a => a?.type === 'Bot' && a.id === 41898282 && a.login === 'github-actions[bot]';
const regular = e => e?.type === 'blob' && e.mode === '100644' && oid(e.sha);

function check(ok, message) {
  if (!ok) throw Error(message);
}

// Read Git objects only. In particular, the Contents API can follow symlinks.
async function input(github, ctx) {
  const {repo, payload:e} = ctx;
  const {before,after} = e;
  const name = repo.owner + '/' + repo.repo;
  check(ctx.eventName === 'push' && ctx.ref === 'refs/heads/main' && e.ref === ctx.ref &&
    e.forced === false && e.deleted === false && e.created === false &&
    oid(before) && oid(after) && ctx.sha === after && before !== after &&
    ctx.actor === APP && e.sender.login === APP && e.sender.type === 'Bot' && e.sender.id === 366727284 &&
    repo.owner === 'lean4human-staging' && topic.test(repo.repo) && repo.repo.length <= 100 &&
    e.repository.full_name === name && e.repository.fork === false, 'Not a staging topic merge');

  const {repos,git} = github.rest;
  const {data:meta} = await repos.get(repo);
  const origin = meta.template_repository;
  check(meta.id === e.repository.id && meta.full_name === name && meta.default_branch === 'main' &&
    meta.fork === false && origin?.is_template && origin.id === 1494331159 &&
    origin.full_name === 'the-omega-institute/lean4human-prover-template-staging', 'Wrong topic origin');

  const {data:merge} = await git.getCommit({...repo,commit_sha:after});
  const head = merge.parents[1]?.sha;
  check(merge.sha === after && merge.parents.length === 2 && merge.parents[0].sha === before &&
    oid(head) && head !== before, 'Expected the App merge and its first parent');
  const {data:pulls} = await repos.listPullRequestsAssociatedWithCommit({...repo,commit_sha:after});
  check(pulls.length === 1 && pulls[0].merged_at && pulls[0].merge_commit_sha === after &&
    pulls[0].base.repo.id === meta.id && pulls[0].base.ref === 'main' &&
    pulls[0].base.sha === before && pulls[0].head.sha === head, 'Wrong merged PR');

  async function tree(tree_sha) {
    const {data} = await git.getTree({...repo,tree_sha,recursive:'1'});
    check(data.truncated === false, 'Truncated tree');
    return new Map(data.tree.filter(x => x.type !== 'tree' || x.path === NOTE).map(x => [x.path,x]));
  }
  const [base,merged] = await Promise.all([tree(before),tree(after)]);
  const changed = [...new Set([...base.keys(),...merged.keys()])].filter(path =>
    base.get(path)?.sha !== merged.get(path)?.sha || base.get(path)?.mode !== merged.get(path)?.mode);
  if (!changed.includes(NOTE)) return null;
  const note = merged.get(NOTE);
  check(regular(note) && note.size > 0 && note.size <= 256 * 1024, 'Invalid paper file or size');
  const submitted = (await tree(head)).get(NOTE);
  check(regular(submitted) && submitted.sha === note.sha, 'Merged note differs from the PR paper');
  check(regular(merged.get(SOLUTION)) &&
    changed.every(path => regular(merged.get(path)) && (path === NOTE || path === SOLUTION ||
      /^lean\/proofs\/proposition\/Modules\/(?:[^/]+\/)*[^/]+\.lean$/.test(path))) &&
    (regular(base.get(SOLUTION)) ? changed.length === 1 : changed.includes(SOLUTION)),
    'Expected first solution with paper, or paper alone after the solution');

  async function read(entry) {
    check(regular(entry), 'Expected a regular input');
    const {data} = await git.getBlob({...repo,file_sha:entry.sha});
    check(data.sha === entry.sha && data.encoding === 'base64' && data.size === entry.size, 'Wrong blob');
    const bytes = Buffer.from(data.content,'base64');
    check(bytes.length === entry.size && isUtf8(bytes) && !bytes.includes(0), 'Invalid UTF-8 input');
    return bytes;
  }
  const [tex,registry,target] = await Promise.all([read(note), read(base.get(REGISTRY)), read(base.get(TARGET))]);
  const r = JSON.parse(registry);
  const p = r.targets.proposition;
  check(r.schema === 'mathesis.paper-targets.v1' && r.repository === name && r.branch === 'main' &&
    Object.keys(r.targets).length === 1 && (!Object.hasOwn(r,'primary') || r.primary === 'proposition') &&
    p?.state === 'ready' && ['open-question','written-result'].includes(p.kind) &&
    p.target_digest === sha256(target), 'Wrong frozen proposition');
  return {repo,tag:'solution-paper-' + after,tex,fields:{schema:'lean4human.solution-paper.v1',
    repository:name,commit:after,target_digest:p.target_digest,tex_sha256:sha256(tex)}};
}

function bundle(paper, dir, pdf_sha256, zip) {
  const cwd = fs.mkdtempSync(dir + '/source-');
  try {
    fs.writeFileSync(cwd + '/note.tex',paper.tex,{mode:0o644});
    fs.utimesSync(cwd + '/note.tex',946684800,946684800);
    zip('zip',['-X','-0','-q','source.zip','note.tex'],{cwd,env:{TZ:'UTC',PATH:'/usr/bin:/bin'}});
    const source = fs.readFileSync(cwd + '/source.zip');
    const manifest = Buffer.from(JSON.stringify({...paper.fields,pdf_sha256,source_sha256:sha256(source)}) + '\n');
    return {'source.zip':source,'manifest.json':manifest};
  } finally {
    fs.rmSync(cwd,{recursive:true,force:true});
  }
}

async function optional(request) {
  try { return (await request()).data; }
  catch (error) { if (error.status !== 404) throw error; }
}

async function tagExists(git, {repo,tag,fields}) {
  const ref = 'tags/' + tag;
  const existing = await optional(() => git.getRef({...repo,ref}));
  if (!existing) return false;
  check(existing.ref === 'refs/' + ref && existing.object.type === 'commit' &&
    existing.object.sha === fields.commit, 'Conflicting paper tag');
  return true;
}

function verify(paper, release, files, draft) {
  const {tag,fields} = paper;
  check(typeof draft === 'boolean' && release.tag_name === tag && release.target_commitish === fields.commit &&
    publisher(release.author) && release.draft === draft && release.prerelease === false &&
    release.body === sha256(files['manifest.json']), 'Conflicting paper release');
  const names = new Set();
  for (const a of release.assets) {
    check(Object.hasOwn(files,a.name) && !names.has(a.name) && a.state === 'uploaded' &&
      publisher(a.uploader) && a.size === files[a.name].length &&
      a.digest === 'sha256:' + sha256(files[a.name]), 'Conflicting paper asset');
    names.add(a.name);
  }
  check(draft || names.size === Object.keys(files).length, 'Incomplete public release');
  return names;
}

// A successful retry of a public version needs no new compiler or write job.
// GitHub reports the digest of each uploaded byte stream.
async function prepare(github, ctx, dir, zip = execFileSync) {
  const paper = await input(github,ctx);
  if (!paper) return false;
  const {repos,git} = github.rest;
  const release = await optional(() => repos.getReleaseByTag({...paper.repo,tag:paper.tag}));
  if (release && !release.draft) {
    check(await tagExists(git,paper), 'Missing public tag');
    const pdf = release.assets.find(a => a.name === 'paper.pdf');
    check(pdf?.size > 0 && pdf.size <= MAX_PDF && /^sha256:[a-f0-9]{64}$/.test(pdf.digest),
      'Invalid published PDF metadata');
    const files = bundle(paper,dir,pdf.digest.slice(7),zip);
    check(release.assets.length === 3 && publisher(pdf.uploader) && pdf.state === 'uploaded','Bad PDF');
    verify(paper,{...release,assets:release.assets.filter(a => a !== pdf)},files,false);
    return false;
  }
  fs.writeFileSync(dir + '/note.tex',paper.tex,{flag:'wx'});
  return true;
}

// Reconstruct both source assets from Git on the fresh publishing runner.
// No user-supplied filename, command or repository selector.
async function publish(github, ctx, dir, digest, zip = execFileSync) {
  const paper = await input(github,ctx);
  check(paper,'No new paper');
  const {repo,tag,fields} = paper;
  const {repos,git} = github.rest;
  const namesInTransfer = fs.readdirSync(dir + '/transfer');
  check(namesInTransfer.length === 1 && /^paper-[1-9][0-9]*\.pdf$/.test(namesInTransfer[0]),
    'Unexpected artifact contents');
  const path = dir + '/transfer/' + namesInTransfer[0];
  const info = fs.lstatSync(path);
  check(info.isFile() && info.size > 0 && info.size <= MAX_PDF,'Invalid PDF file');
  const pdf = fs.readFileSync(path);
  check(pdf.subarray(0,5).equals(Buffer.from('%PDF-')) && sha256(pdf) === digest,'Bad PDF transfer');
  const files = {'paper.pdf':pdf,...bundle(paper,dir,digest,zip)};

  const tagged = await tagExists(git,paper);
  const matches = (await github.paginate(repos.listReleases,{...repo,per_page:100}))
    .filter(r => r.tag_name === tag);
  check(matches.length <= 1 && (!tagged || matches.length === 1), 'Ambiguous release or unrelated tag');
  let release = matches[0];
  if (!release) {
    release = (await repos.createRelease({...repo,tag_name:tag,target_commitish:fields.commit,
      name:tag,body:sha256(files['manifest.json']),draft:true,prerelease:false})).data;
  }
  const names = verify(paper,release,files,release.draft);
  if (!release.draft) {
    check(tagged, 'Missing public tag');
    return;
  }
  const release_id = release.id;
  const types = {'paper.pdf':'application/pdf','source.zip':'application/zip','manifest.json':'application/json'};
  for (const [name,data] of Object.entries(files)) {
    if (!names.has(name)) await repos.uploadReleaseAsset({...repo,release_id,name,data,
      headers:{'content-type':types[name],'content-length':data.length}});
  }
  const draft = (await repos.getRelease({...repo,release_id})).data;
  check(verify(paper,draft,files,true).size === 3,'Incomplete draft');
  if (!tagged) await git.createRef({...repo,ref:'refs/tags/' + tag,sha:fields.commit});
  check(await tagExists(git,paper),'Missing release tag');
  await repos.updateRelease({...repo,release_id,draft:false,prerelease:false,make_latest:'false'});
  const published = (await repos.getReleaseByTag({...repo,tag})).data;
  check(published.id === release_id && await tagExists(git,paper),'Release changed during publication');
  verify(paper,published,files,false);
}

module.exports = {prepare,publish};
