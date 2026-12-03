'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const manifest = require('./manifest.json');
const sha = x => crypto.createHash('sha256').update(x).digest('hex');
function verifyReference() {
  assert.equal(process.versions.node, '22.23.3');
  for (const [name, oid] of Object.entries(manifest.source_blobs)) {
    const bytes = fs.readFileSync(path.join(__dirname, 'reference', name));
    const actual = crypto.createHash('sha1').update('blob ' + bytes.length + '\0').update(bytes).digest('hex');
    assert.equal(actual, oid);
  }
  const lock = require('./package-lock.json');
  assert.deepEqual(lock.packages['node_modules/zod'], manifest.zod);
  const installed = require('./node_modules/zod/package.json');
  assert.equal(installed.version, manifest.zod.version);
}
verifyReference();
const kernel = require('./reference/index.js');
function capture(store) {
  const verified = store.read();
  const head = JSON.parse(fs.readFileSync(store.head));
  const bytes = fs.readFileSync(path.join(store.root, head.generation, 'state.json'));
  const events = Buffer.from(verified.eventBytes, 'utf8');
  assert.equal(sha(bytes), head.state_sha256);
  assert.equal(sha(events), head.events_sha256);
  return { revision: verified.state.revision, state: bytes, events, stateHash: sha(bytes), eventsHash: sha(events), lastHash: verified.events.at(-1)?.hash ?? null };
}
function scratch(fn) {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'rs012-edge-'));
  try { return fn(new kernel.FilesystemStateStore(home)); }
  finally { fs.rmSync(home, {recursive:true, force:true}); }
}
function load(store, snap) {
  const generation = '00000000-0000-4000-8000-000000000001';
  const dir = path.join(store.root, generation);
  assert.equal(sha(snap.state), snap.stateHash);
  assert.equal(sha(snap.events), snap.eventsHash);
  fs.mkdirSync(dir, {recursive:true});
  fs.writeFileSync(path.join(dir,'state.json'),snap.state,{flag:'wx'});
  fs.writeFileSync(path.join(dir,'events.ndjson'),snap.events,{flag:'wx'});
  fs.writeFileSync(store.head,JSON.stringify({schema_version:'tecnotron-state-head/v0',generation,revision:snap.revision,state_sha256:snap.stateHash,events_sha256:snap.eventsHash}),{flag:'wx'});
  const verified = store.read();
  assert.equal(verified.events.at(-1)?.hash ?? null,snap.lastHash);
  assert.deepEqual(capture(store),snap);
}
const auth = {kind:'AUTHORITY',id:'synthetic-auth'};
const evidence = {kind:'EVIDENCE',id:'synthetic-evidence'};
const a = [auth];
const tc = 'tc-fixture', op = 'op-fixture', ea = 'attempt-fixture';
const fixtures = [
  ['K01','create',['Milestone','ms-fixture',{title:'Synthetic'},a]],
  ['K01','transition',['Milestone','ms-fixture','ACTIVE']],
  ['K01','transition',['Milestone','ms-fixture','PLANNED'],'INVALID_TRANSITION'],
  ['K01','create',['TaskCycle',tc,{responsibility:'Synthetic',obligations:[{id:'o1',authority_ref:auth.id}]},a]],
  ['K01','transition',['TaskCycle',tc,'ACTIVE']],
  ['K06','transition',['TaskCycle',tc,'PENDING_ACCEPTANCE'],'UNSATISFIED_OBLIGATION'],
  ['K06','addObligations',[tc,[{id:'o2'}],'wrong'],'MISSING_REQUIRED_AUTHORITY'],
  ['K06','addObligations',[tc,[{id:'o2'}],auth.id]],
  ['K06','addObligations',[tc,[{id:'o2'}],auth.id],'INVALID_CONTRACT'],
  ['K06','addObligations',[tc,[{id:'o3',status:'SATISFIED'}],auth.id],'INVALID_CONTRACT'],
  ['K06','satisfy',[tc,'o1','wrong'],'MISSING_REQUIRED_AUTHORITY'],
  ['K06','satisfy',[tc,'o1',auth.id]],
  ['K06','satisfy',[tc,'o2']],
  ['K07','bootstrapTaskCycle',[{id:'tc-import',state:'ACTIVE',responsibility:'Synthetic import',obligations:[{id:'import-o',status:'SATISFIED',authority_ref:auth.id}],bootstrap_provenance:{mode:'IMPORTED_ESTABLISHED_STATE',cutover_at:'2026-01-01T00:00:00.000Z',historical_events_reconstructed:false,authority_refs:a,evidence_refs:[evidence]}}]],
  ['K08','create',['Operation',op,{taskcycle_id:tc,objective:'Synthetic'},a]],
  ['K08','transition',['Operation',op,'READY']],
  ['K08','transition',['Operation',op,'RUNNING']],
  ['K08','create',['ExecutionAttempt',ea,{operation_id:op},a]],
  ['K08','transition',['ExecutionAttempt',ea,'DISPATCHED']],
  ['K08','transition',['ExecutionAttempt',ea,'UNKNOWN']],
  ['K08','create',['ExecutionAttempt','forbidden-attempt',{operation_id:op},a],'UNKNOWN_EFFECT_REQUIRES_RECONCILIATION'],
  ['K08','transition',['Operation',op,'COMPLETED',{result_ref:'r'}],'UNKNOWN_EFFECT_REQUIRES_RECONCILIATION'],
  ['K08','transition',['ExecutionAttempt',ea,'COMPLETED',{outcome:'PASS',authority_ref:'wrong',result_refs:[evidence]}],'MISSING_REQUIRED_AUTHORITY'],
  ['K08','transition',['ExecutionAttempt',ea,'COMPLETED',{outcome:'PASS',authority_ref:auth.id,result_refs:[evidence]}]],
  ['K08','transition',['Operation',op,'COMPLETED',{result_ref:'r'}]],
  ['K14','transition',['TaskCycle',tc,'PENDING_ACCEPTANCE']],
  ['K14','transition',['TaskCycle',tc,'CLOSED',{authority_ref:'wrong',disposition_ref:'d'}],'MISSING_REQUIRED_AUTHORITY'],
  ['K14','transition',['TaskCycle',tc,'CLOSED',{authority_ref:auth.id,disposition_ref:'d'}]],
  ['K14','addObligations',[tc,[{id:'late'}],auth.id],'INVALID_TRANSITION'],
  ['K14','transition',['TaskCycle',tc,'ACTIVE'],'INVALID_TRANSITION']
];
function freeze(x) { if(x&&typeof x==='object'){for(const v of Object.values(x))freeze(v);Object.freeze(x);}return x; }
freeze(fixtures);
function apply(store, fixture, rev) {
  const [,method,args,expectedError] = fixture;
  const before = capture(store);
  let result;
  try { result = kernel[method](store,rev,...structuredClone(args)); }
  catch (error) {
    if (!expectedError) throw error;
    assert.equal(error.code,expectedError);
    assert.deepEqual(capture(store),before);
    return {error:error.code};
  }
  assert.equal(expectedError,undefined,'expected failure did not occur');
  return {result};
}
function prepare(snap,fixture,rev) {
  return scratch(store=>{
    load(store,snap);
    const outcome=apply(store,fixture,rev);
    const beforeRender=capture(store);
    const render=kernel.render(store);
    assert.equal(kernel.render(store),render);
    assert.deepEqual(capture(store),beforeRender);
    return {outcome,snap:beforeRender,render};
  });
}
function initial() { return scratch(store=>{store.initialize();return capture(store);}); }
module.exports={sha,kernel,capture,load,scratch,fixtures,apply,prepare,initial};
