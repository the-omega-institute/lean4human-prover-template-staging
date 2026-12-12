'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const generate = require('./problem-input.cjs');

const topic = 'L4H-20261212-012345-6789-Example';
const name = 'lean4human-staging/' + topic;
const template = 'the-omega-institute/lean4human-prover-template';
const production = { id:1479728351, full_name:template, is_template:true };
const staging = { id:1494331159, full_name:template + '-staging', is_template:true };
const productionApp = {id:363727369, login:'lean4human[bot]', type:'Bot'};
const stagingApp = {id:366727284, login:'lean4human-staging[bot]', type:'Bot'};
const root = '1'.repeat(40);
const tree = '2'.repeat(40);
const registry = 'lean/targets.json';
const target = 'lean/targets/proposition/Target.lean';
const preparation = 'lean/preparation/portal-publication/';
const answers = ['.chrono-harness/template-answers.yml', 'lean/engineering/.chrono-harness/template-answers.yml'];
// These files belong to the original template, even when tests run in a published repository.
const originals = {
  'README.md':'# Template guide\n',
  [answers[0]]:'repository: "' + template + '"\n',
  [answers[1]]:'repository: ' + template + '\n',
  [registry]:JSON.stringify({schema:'mathesis.paper-targets.v1',repository:template,branch:'main',
    auto_merge:false,allow_solution_updates:true,targets:{}})
};
const sha256 = s => createHash('sha256').update(s).digest('hex');

function fixture(owner = 'lean4human-staging', origin = staging) {
  const repo = {owner, repo:topic};
  const name = owner + '/' + topic;
  const problem = {
    schema: 'lean4human.problem.v1', repository: name, templateTree: tree, base: root,
    title: 'Count pairs', statement: 'For every n …', assumptions: '', source: 'Paper, p. 10',
    lean: 'import Mathlib\n\ndef wishpool_target_prop : Prop := True\n', paperCitation: null,
    registration: { kind: 'open-question', authors: ['Author'], locator: 'p. 10',
      priorCredit: 'Original conjecture', reading: {zh:{title:'计数', statement:'对任意 n'}}, value: {zh:'价值'} },
    manuscript: null
  };
  const repository = { id:125, full_name:name, default_branch:'main', fork:false, template_repository:{...origin} };
  const app = owner === 'lean4human' ? productionApp : stagingApp;
  const ctx = { eventName:'push', repo, ref:'refs/heads/main', payload:{repository, ref:'refs/heads/main', forced:false, created:false, deleted:false, sender:{...app}} };
  const files = new Map([[root, {...originals}]]);
  const commits = new Map([[root,{sha:root,parents:[],commit:{tree:{sha:tree}}}]]);
  const writes = [];
  let head = root;
  function commit(changes, id, login, message) {
    const sha = (commits.size+3).toString(16).padStart(40,'0');
    const before = files.get(head);
    files.set(sha,{...before,...changes});
    commits.set(sha,{sha, author:{id,login,type:'Bot'},commit:{message,tree:{sha:'c'.repeat(40)},verification:{verified:true}},
      parents:[{sha:head}],files:Object.keys(changes).map(filename=>({filename,status:filename in before?'modified':'added'}))});
    head = sha;
    return sha;
  }
  function push() {
    ctx.payload.before = head;
    ctx.sha = ctx.payload.after = commit({'problem.json':JSON.stringify(problem)+'\n'},app.id,app.login,'Publish Lean4Human problem.json');
  }
  const github = {
    rest:{
      repos:{
        get:async()=>({data:repository}),
        getCommit:async({ref})=>({data:commits.get(['main','heads/main','refs/heads/main'].includes(ref) ? head : ref)}),
        getContent:async({ref,path})=>{
          assert.match(ref,/^[a-f0-9]{40}$/);
          const text=files.get(ref)[path];
          if(text==null) throw Object.assign(new Error('not found'),{status:404});
          return {data:{path,type:'file',encoding:'base64',content:Buffer.from(text).toString('base64')}};
        }
      },
      git:{
        getRef:async()=>({data:{object:{sha:head}}}),
        getTree:async({tree_sha})=>{assert.equal(tree_sha,tree);return {data:{sha:tree,truncated:false,tree:[{path:'README.md',type:'blob',mode:'100644',sha:'b'.repeat(40)}]}};},
        getBlob:async()=>({data:{encoding:'base64',content:Buffer.from(originals['README.md']).toString('base64')}})
      }
    },
    graphql:async(query,{input})=>{
      assert.match(query,/createCommitOnBranch/);
      assert.deepEqual(input.branch,{repositoryNameWithOwner:name,branchName:'main'});
      assert.equal(input.expectedHeadOid,head);
      const additions=Object.fromEntries(input.fileChanges.additions.map(({path,contents})=>[path, Buffer.from(contents,'base64').toString()]));
      writes.push(additions);
      const oid=commit(additions,41898282,'github-actions[bot]',input.message.headline);
      return {createCommitOnBranch:{commit:{oid}}};
    }
  };
  return {problem,push,ctx,commits,files,writes,github,head:()=>head,
    run:()=>generate(github,ctx)};
}

test('only the exact template for the destination environment may generate a manuscript', async()=>{
  for (const [owner, correct, other] of [
    ['lean4human-staging', staging, production],
    ['lean4human', production, staging]
  ]) {
    const accepted = fixture(owner,correct);
    accepted.push();
    await accepted.run();
    assert.equal(JSON.parse(accepted.writes[0][registry]).repository,owner + '/' + topic);
    for (const origin of [other, {...correct,id:other.id}, {...correct,full_name:other.full_name},
      {...correct,id:undefined}, {...correct,is_template:false}]) {
      const x = fixture(owner,origin);
      x.push();
      await assert.rejects(x.run(),/Wrong template repository/);
      assert.equal(x.writes.length,0);
    }
  }
});

test('push sender and signed input must both be the App assigned to this organization', async()=>{
  for (const [owner, origin, app, other] of [
    ['lean4human-staging', staging, stagingApp, productionApp],
    ['lean4human', production, productionApp, stagingApp]
  ]) {
    for (const wrong of [other, {...app,id:other.id}, {...app,login:other.login}, {...app,type:'User'}]) {
      for (const who of ['sender', 'author', 'both']) {
        const x = fixture(owner,origin);
        x.push();
        if (who !== 'author') x.ctx.payload.sender = wrong;
        if (who !== 'sender') x.commits.get(x.head()).author = wrong;
        await assert.rejects(x.run(), /Not a portal push|Expected one signed portal file/);
        assert.equal(x.writes.length,0);
      }
    }
  }
});

test('one signed input yields a traced manuscript and preparing registration', async()=>{
  const x=fixture();
  x.push();
  await x.run();
  const [draft,entry] = x.writes;
  assert.equal(x.writes.length,2);
  assert.equal(draft['README.md'], '# Count pairs\n\n## Original statement\n\nFor every n …\n\n## Source or original work\n\nPaper, p. 10\n\n## Definitions and assumptions\n\nNone supplied.\n\n[Portal preparation and Lean input](lean/preparation/portal-publication/README.md)\n\n'+originals['README.md']);
  assert.ok(draft[preparation+'README.md'].includes('    For every n …\n'));
  assert.equal(draft[target],x.problem.lean);
  assert.equal(draft[preparation+'Target.lean'],draft[target]);
  for(const p of answers) assert.equal(draft[p],originals[p].replace(template,name));
  assert.deepEqual(Object.keys(entry),[registry]);
  const ready = JSON.parse(entry[registry]);
  assert.equal(ready.repository,name);
  assert.equal(ready.allow_solution_updates,true);
  assert.equal(ready.targets.proposition.state,'preparing');
  assert.equal(ready.targets.proposition.target_digest,sha256(draft[target]));
  assert.equal(ready.targets.proposition.source.sha256,sha256(draft['README.md']));
  assert.equal(ready.targets.proposition.source.revision,x.commits.get(x.head()).parents[0].sha);
  await x.run();
  assert.equal(x.writes.length,2);
});

test('unregistered manuscript has no canonical Lean or registration commit',async()=>{
  const x=fixture();
  x.problem.registration=null;
  x.problem.paperCitation='Citation\n';
  x.push();
  await x.run();
  assert.equal(x.writes.length,1);
  assert.equal(x.writes[0][target],undefined);
  assert.ok(x.writes[0]['README.md'].endsWith('## Original paper\n\nCitation\n'));
});

test('a corrected title preserves original guide, Lean bytes and prior revision',async()=>{
  const x=fixture();
  x.push();
  await x.run();
  const previousRevision=x.commits.get(x.head()).parents[0].sha;
  Object.assign(x.problem,{title:'Revised',base:x.head(),manuscript:{previousRevision,
    chineseAssumptions:null,showChineseTitle:true,showRegistrationKind:true,showValues:true}});
  x.push();
  await x.run();
  assert.equal(x.writes.length,4);
  const updated=x.writes[2];
  assert.deepEqual(Object.keys(updated).sort(),['README.md',preparation+'README.md']);
  assert.ok(updated['README.md'].endsWith(originals['README.md']));
  assert.ok(updated['README.md'].includes(previousRevision));
  assert.ok(updated['README.md'].includes('## 中文题名\n\n计数\n'));
  assert.equal(x.files.get(x.head())[target],x.problem.lean);
});

test('a lost response resumes only at an exact signed partial result',async()=>{
  const x=fixture();
  x.push();
  const send=x.github.graphql;
  x.github.graphql=async(...args)=>{await send(...args);throw Error('timeout')};
  await assert.rejects(x.run(),/timeout/);
  x.github.graphql=send;
  await x.run();
  assert.equal(x.writes.length,2);
  x.commits.get(x.head()).commit.verification.verified=false;
  await assert.rejects(x.run());
  assert.equal(x.writes.length,2);
});

test('reject wrong actor, signature, tree, paths, repository or stale parent before writing',async()=>{
  for(const alter of [
    x=>x.commits.get(x.head()).commit.message='Unrelated portal update',
    x=>x.ctx.payload.sender.id++,
    x=>x.commits.get(x.head()).commit.verification.verified=false,
    x=>x.commits.get(x.head()).author.id++,
    x=>x.commits.get(root).commit.tree.sha='0'.repeat(40),
    x=>x.commits.get(x.head()).files.push({filename:'README.md',status:'modified'}),
    x=>x.ctx.payload.repository.fork=true,
    x=>x.ctx.payload.before='0'.repeat(40),
    x=>x.ctx.payload.forced=true,
    x=>x.ctx.payload.repository.full_name='untrusted/repo'
  ]) {
    const x=fixture();
    x.push();
    alter(x);
    await assert.rejects(x.run());
    assert.equal(x.writes.length,0);
  }
});

test('README and preparation use Unicode white space as in the portal', async()=>{
  const x=fixture();
  x.problem.assumptions = '\u0085';
  x.problem.source = '\uFEFF';
  x.push();
  await x.run();
  const draft=x.writes[0];
  for (const p of ['README.md', preparation+'README.md']) {
    assert.ok(draft[p].includes('## Definitions and assumptions\n\nNone supplied.\n'));
    assert.ok(draft[p].includes('\uFEFF'));
  }
});

test('recovery refuses an unrelated change even with the expected bot and message',async()=>{
  const x=fixture();
  x.push();
  await x.run();
  x.files.get(x.head())[registry]='{}';
  await assert.rejects(x.run(), /Conflicting generated file/);
  assert.equal(x.writes.length,2);
});

test('a concurrent event cannot overwrite the winning input',async()=>{
  const x=fixture();
  x.push();
  const outcomes=await Promise.allSettled([x.run(),x.run()]);
  assert.equal(outcomes.filter(result=>result.status==='fulfilled').length,1);
  assert.equal(x.writes.length,2);
  await x.run();
  assert.equal(x.writes.length,2);
});
