'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const {createHash} = require('node:crypto');
const paper = require('./solution-paper.cjs');

const hash = b => createHash('sha256').update(b).digest('hex');
const oid = c => c.repeat(40);
const before = oid('a'), head = oid('b'), after = oid('c');
const topic = 'L4H-20261222-132424-7BFB-StagingAddingZero';
const name = 'lean4human-staging/' + topic;
const app = {login:'lean4human-staging[bot]', type:'Bot', id:366727284};
const actions = {login:'github-actions[bot]', type:'Bot', id:41898282};
const note = 'paper/note.tex', solution = 'lean/proofs/proposition/Solution.lean';
const registry = 'lean/targets.json', target = 'lean/targets/proposition/Target.lean';
const text = Buffer.from('TeX 本文\r\n');
const pdf = Buffer.from('%PDF-1.5\nsample\n%%EOF\n');
const tag = 'solution-paper-' + after;
const found = data => ({data});
const missing = () => { throw Object.assign(Error('absent'), {status:404}); };

function fixture(t, supplement = false) {
  const dir = fs.mkdtempSync(os.tmpdir() + '/paper-');
  t.after(() => fs.rmSync(dir, {recursive:true, force:true}));
  fs.mkdirSync(dir + '/transfer');
  fs.writeFileSync(dir + '/transfer/paper-1.pdf', pdf);
  const sender = {...app};
  const repo = {id:42, full_name:name, default_branch:'main', fork:false,
    template_repository:{id:1494331159,full_name:'the-omega-institute/lean4human-prover-template-staging',is_template:true}};
  const ctx = {repo:{owner:'lean4human-staging', repo:topic}, ref:'refs/heads/main',
    actor:app.login, eventName:'push', sha:after, payload:{before, after, sender, repository:{...repo},
      created:false, deleted:false, forced:false, ref:'refs/heads/main'}};
  const pr = {merged_at:'2026-12-22T13:32:00Z', merge_commit_sha:after, base:{repo,sha:before,ref:'main'}, head:{sha:head}};
  const commit = {sha:after, parents:[{sha:before}, {sha:head}]};
  const data = {schema:'mathesis.paper-targets.v1',repository:name,branch:'main',
    targets:{proposition:{kind:'open-question',state:'ready',target_digest:hash('target')}}};
  const blobs = new Map();
  function blob(path, content) {
    const bytes = Buffer.from(content);
    const sha = createHash('sha1').update('blob ' + bytes.length + '\0').update(bytes).digest('hex');
    blobs.set(sha, bytes);
    return {path, sha, size:bytes.length, mode:'100644',type:'blob'};
  }
  const base = [blob(target, 'target'),blob(registry,JSON.stringify(data))];
  if (supplement) base.push(blob(solution, 'accepted'));
  const merged = [...base, blob(note,text)];
  if (!supplement) merged.push(blob(solution,'proof'));
  const calls = [], bytes = new Map();
  const state = {assets:[],writes:[],calls,bytes,repo,ctx,base,merged,commit,pr,dir,blob,data};
  function zip(program,args,options) {
    assert.equal(program,'zip');
    assert.deepEqual(args,['-X','-0','-q','source.zip','note.tex']);
    const source = fs.readFileSync(options.cwd + '/note.tex');
    assert.equal(options.env.TZ,'UTC');
    assert.equal(fs.statSync(options.cwd + '/note.tex').mtimeMs,946684800000);
    fs.writeFileSync(options.cwd + '/source.zip', Buffer.concat([Buffer.from('mock zip'),source]));
  }
  const git = {
    getCommit: () => found(commit),
    getTree: p => found({truncated:!!state.truncated,
      tree:p.tree_sha === before ? base : p.tree_sha === head ? state.headTree || merged : merged}),
    getBlob: p => {
      const raw = blobs.get(p.file_sha);
      return found({sha:p.file_sha,encoding:'base64',size:raw.length,content:raw.toString('base64')});
    },
    getRef: () => state.tag ? found(state.tag) : missing(),
    createRef: p => {
      assert.equal(p.ref,'refs/tags/' + tag);
      assert.equal(p.sha,after);
      assert.equal(state.tag,undefined);
      state.writes.push('tag');
      return found(state.tag = {ref:p.ref,object:{type:'commit',sha:p.sha}});
    }
  };
  const repos = {
    get: () => found(repo),
    listPullRequestsAssociatedWithCommit: p => {
      assert.equal(p.commit_sha,after);
      return found([pr]);
    },
    getReleaseByTag: p => {
      assert.equal(p.tag,tag);
      return state.release?.draft === false ? found(state.release) : missing();
    },
    listReleases: () => found(state.release ? [state.release] : []),
    listReleaseAssets: () => found(state.assets),
    getRelease: () => found(state.release),
    createRelease: p => {
      assert.equal(p.target_commitish,after);
      assert.equal(p.draft,true);
      assert.equal(p.tag_name,tag);
      assert.equal(state.release,undefined);
      state.writes.push('draft');
      return found(state.release = {...p,id:23,author:actions,prerelease:false,assets:state.assets});
    },
    uploadReleaseAsset: p => {
      assert.equal(p.release_id,23);
      assert.equal(state.release.draft,true);
      assert(!bytes.has(p.name));
      state.writes.push(p.name);
      bytes.set(p.name, p.data);
      const asset = {name:p.name, size:p.data.length, state:'uploaded', uploader:actions,
        digest:'sha256:' + hash(p.data)};
      state.assets.push(asset);
      if (state.interrupt === p.name) throw Error('connection lost after upload');
      return found(asset);
    },
    updateRelease: p => {
      assert.equal(p.release_id,23);
      assert.equal(p.draft,false);
      assert.equal(state.assets.length,3);
      assert.equal(state.tag.object.sha,after);
      state.writes.push('publish');
      state.release.draft = false;
      return found(state.release);
    }
  };
  for (const api of [git,repos]) for (const [key,method] of Object.entries(api)) {
    api[key] = p => {
      assert.equal(p.owner,'lean4human-staging');
      assert.equal(p.repo,topic);
      calls.push(key);
      return method(p);
    };
  }
  const github = {rest:{git,repos},paginate:async (method,p) => method(p).data};
  state.prepare = () => paper.prepare(github,ctx,dir,zip);
  state.publish = (digest = hash(pdf)) => paper.publish(github,ctx,dir,digest,zip);
  return state;
}

for (const supplement of [false,true]) {
  test(supplement ? 'note alone after acceptance' : 'solution with note and Lean helper', async t => {
    const f = fixture(t,supplement);
    if (!supplement) f.merged.push(f.blob('lean/proofs/proposition/Modules/A.lean','lemma'));
    assert.equal(await f.prepare(),true);
    assert.deepEqual(fs.readFileSync(f.dir + '/note.tex'),text);
    assert.deepEqual(f.writes,[]);
    await f.publish();
    assert.equal(f.release.draft,false);
    assert.deepEqual([...f.bytes.keys()].sort(), ['manifest.json','paper.pdf','source.zip']);
    assert.deepEqual(f.bytes.get('paper.pdf'),pdf);
    assert.deepEqual(f.bytes.get('source.zip').subarray(8),text);
    assert.deepEqual(JSON.parse(f.bytes.get('manifest.json')), {
      schema:'lean4human.solution-paper.v1',repository:name,commit:after,target_digest:hash('target'),
      tex_sha256:hash(text),pdf_sha256:hash(pdf),source_sha256:hash(f.bytes.get('source.zip'))});
    const writes = [...f.writes];
    assert.equal(await f.prepare(),false);
    await f.publish();
    assert.deepEqual(f.writes,writes);
  });
}
test('missing or unchanged paper skips compilation and release', async t => {
  for (const unchanged of [false,true]) {
    const f = fixture(t);
    if (unchanged) f.base.push(f.merged.find(x => x.path === note));
    else f.merged.splice(2,1);
    assert.equal(await f.prepare(),false);
    assert(!fs.existsSync(f.dir + '/note.tex'));
    assert(!f.calls.includes('getBlob'));
    assert.deepEqual(f.writes,[]);
  }
});
test('exact 256 KiB passes with UTF-8, invalid bytes and size overflow fail', async t => {
  const f = fixture(t);
  f.merged[2] = f.blob(note, Buffer.alloc(262144,65));
  assert.equal(await f.prepare(),true);
  for (const content of [Buffer.alloc(262145,65),Buffer.from([255]),'bad\0text','']) {
    const g = fixture(t);
    g.merged[2] = g.blob(note,content);
    await assert.rejects(g.prepare());
  }
});
test('wrong App, ref, event, topic, template, merge, tree or target never writes', async t => {
  for (const change of [
    f => f.ctx.eventName = 'workflow_dispatch', f => f.ctx.payload.forced = true,
    f => f.ctx.actor = 'somebody', f => f.ctx.payload.sender.id++,
    f => f.ctx.ref = 'refs/heads/test', f => f.ctx.sha = head, f => f.repo.fork = true,
    f => f.ctx.repo.owner = 'lean4human', f => f.repo.template_repository.id++,
    f => f.repo.id++, f => f.commit.parents.reverse(), f => f.commit.parents.pop(),
    f => f.pr.merge_commit_sha = head, f => f.pr.head.sha = before,
    f => f.truncated = true, f => f.merged[2].mode = '120000',
    f => f.merged[2].mode = '100755', f => f.merged[2].type = 'tree',
    f => f.merged.push(f.blob('paper/extra.tex','text')),
    f => f.merged.push(f.blob('.github/solution-paper.cjs','script')),
    f => f.merged.pop(),
    f => {
      f.data.targets.proposition.target_digest = '3'.repeat(64);
      f.base[1] = f.merged[1] = f.blob(registry,JSON.stringify(f.data));
    }
  ]) {
    const f = fixture(t);
    change(f);
    await assert.rejects(f.prepare(),String(change));
    await assert.rejects(f.publish(),String(change));
    assert.deepEqual(f.writes,[]);
  }
});
test('artifact substitution, hostile tag and mismatching published assets fail closed', async t => {
  const f = fixture(t);
  await assert.rejects(f.publish('0'.repeat(64)));
  f.tag = {ref:'refs/tags/' + tag,object:{type:'commit',sha:head}};
  await assert.rejects(f.publish());
  assert.deepEqual(f.writes,[]);
  delete f.tag;
  await f.publish();
  const writes = [...f.writes];
  f.assets[0].digest = 'sha256:' + '7'.repeat(64);
  await assert.rejects(f.prepare());
  await assert.rejects(f.publish());
  assert.deepEqual(f.writes,writes);
});
test('lost acknowledgement resumes only matching draft without replacing any bytes', async t => {
  const f = fixture(t);
  f.interrupt = 'paper.pdf';
  await assert.rejects(f.publish(), /connection lost/);
  assert(f.release.draft);
  const saved = f.assets[0].digest;
  f.assets[0].digest = 'sha256:' + '9'.repeat(64);
  await assert.rejects(f.publish());
  f.assets[0].digest = saved;
  await f.publish();
  assert.equal(f.writes.filter(x => x === 'paper.pdf').length,1);
  assert.equal(f.release.draft,false);
});

test('the merged note must be the PR blob, with no proof edits on a follow-up', async t => {
  const f = fixture(t);
  f.headTree = f.merged.map(x => x.path === note ? f.blob(note, 'different') : x);
  await assert.rejects(f.prepare(), /PR paper/);
  const update = fixture(t,true);
  update.merged.push(update.blob('lean/proofs/proposition/Modules/B.lean','proof update'));
  await assert.rejects(update.prepare(),/paper alone/);
});
test('foreign, extra and missing assets, moved tags and foreign releases are never repaired', async t => {
  for (const tamper of [
    f => f.release.author = app, f => f.assets[0].uploader = app,
    f => f.assets.push({...f.assets[0],name:'extra'}), f => f.assets.pop(),
    f => f.tag.object.sha = head, f => delete f.tag, f => f.release.target_commitish = head,
    f => f.release.prerelease = true
  ]) {
    const f = fixture(t);
    await f.publish();
    const writes = [...f.writes];
    tamper(f);
    await assert.rejects(f.prepare(),String(tamper));
    await assert.rejects(f.publish(),String(tamper));
    assert.deepEqual(f.writes,writes);
  }
});
test('publication refuses extra files, symlinks and an invalid PDF header', async t => {
  for (const tamper of [
    dir => fs.writeFileSync(dir + '/other','unexpected'),
    dir => {
      fs.renameSync(dir + '/paper-1.pdf',dir + '/../moved');
      fs.symlinkSync('../moved',dir + '/paper-1.pdf');
    },
    dir => fs.writeFileSync(dir + '/paper-1.pdf','bad')
  ]) {
    const f = fixture(t);
    tamper(f.dir + '/transfer');
    await assert.rejects(f.publish(hash(fs.readFileSync(f.dir + '/transfer/paper-1.pdf'))));
    assert.deepEqual(f.writes,[]);
  }
});
