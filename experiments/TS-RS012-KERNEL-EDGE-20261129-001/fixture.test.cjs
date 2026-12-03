'use strict';
const {test,mock}=require('node:test');
const assert=require('node:assert/strict');
const {sha,kernel,capture,scratch,fixtures,apply,prepare,initial}=require('./fixture.cjs');
const {LIMIT,CLOCK,ledger,expectedRow,observe,lookup,proposal,disposition,validate}=require('./intent.cjs');
const {compileCommit,nativeDispatch}=require('./edge.cjs');
function fixed(fn){mock.timers.enable({apis:['Date'],now:Date.parse(CLOCK)});try{return fn();}finally{mock.timers.reset();}}
const raw=n=>JSON.stringify(expectedRow(n));
function bad(row,mutate){const x=structuredClone(row);mutate(x);return JSON.stringify(x);}
test('frozen trace, independent final state and render invariance',()=>fixed(()=>{
  scratch(oracle=>{
    oracle.initialize();let candidate=initial(),failures=0,successes=0;
    for(const f of fixtures){
      const before=capture(oracle),outcome=apply(oracle,f,before.revision),compared=prepare(candidate,f,before.revision);
      assert.deepEqual(compared.outcome,outcome);assert.deepEqual(compared.snap,capture(oracle));
      const pre=capture(oracle);assert.equal(kernel.render(oracle),compared.render);assert.deepEqual(capture(oracle),pre);
      candidate=compared.snap;if(outcome.error)failures++;else successes++;
    }
    assert.equal(successes,18);assert.equal(failures,12);assert.equal(candidate.revision,18);
    const a=JSON.parse(candidate.state).aggregates;
    assert.deepEqual(Object.keys(a.Milestone),['ms-fixture']);assert.equal(a.Milestone['ms-fixture'].revision,2);assert.equal(a.Milestone['ms-fixture'].state,'ACTIVE');
    const tc=a.TaskCycle['tc-fixture'];assert.equal(tc.state,'CLOSED');assert.equal(tc.revision,7);assert.equal(tc.terminal_disposition_ref,'d');
    assert.deepEqual(tc.obligations,[{id:'o1',status:'SATISFIED',authority_ref:'synthetic-auth'},{id:'o2',status:'SATISFIED',authority_ref:null}]);
    const imported=a.TaskCycle['tc-import'];assert.equal(imported.revision,1);assert.equal(imported.created_at,'2026-01-01T00:00:00.000Z');assert.equal(imported.state,'ACTIVE');
    const op=a.Operation['op-fixture'],ea=a.ExecutionAttempt['attempt-fixture'];
    assert.equal(op.state,'COMPLETED');assert.equal(op.revision,4);assert.equal(op.result_ref,'r');
    assert.equal(ea.state,'COMPLETED');assert.equal(ea.revision,4);assert.equal(ea.reconciliation_required,false);assert.equal(ea.outcome,'PASS');assert.equal(ea.result_refs[0].id,'synthetic-evidence');
    assert.equal(Object.keys(a.ExecutionAttempt).length,1);
    assert.deepEqual(observe(raw(18)).snap,candidate);
    console.log(JSON.stringify({classification:'SOURCE_ONLY_SUCCESSOR',fixtureCommands:30,positive:18,expectedRejection:12,revision:18,stateHash:candidate.stateHash,eventsHash:candidate.eventsHash,Product_effect:'NONE'}));
  });
}));
test('negative bootstrap and stale revision leave bytes unchanged',()=>fixed(()=>{
  scratch(store=>{
    store.initialize();const start=capture(store),f=structuredClone(fixtures[13]);
    f[2][0].bootstrap_provenance.historical_events_reconstructed=true;
    assert.throws(()=>kernel.bootstrapTaskCycle(store,0,f[2][0]),e=>e.code==='INVALID_CONTRACT');assert.deepEqual(capture(store),start);
    f[2][0].bootstrap_provenance.historical_events_reconstructed=false;f[2][0].state='CLOSED';
    assert.throws(()=>kernel.bootstrapTaskCycle(store,0,f[2][0]),e=>e.code==='INVALID_CONTRACT');assert.deepEqual(capture(store),start);
    apply(store,fixtures[0],0);const after=capture(store);
    assert.throws(()=>kernel.create(store,0,'Milestone','stale',{title:'stale'},[]),e=>e.code==='STALE_REVISION');assert.deepEqual(capture(store),after);
  });
}));
test('exact intent and historical receipt binding, replay and malformed trace rejection',()=>fixed(()=>{
  const records=ledger();assert.equal(records.length,18);
  const first=records[0],end=expectedRow(18);
  assert.equal(lookup(raw(0),first),'ABSENT');assert.equal(lookup(raw(18),first),'MATCH');
  const renamed=bad(end,x=>{x.receipts[0].id='fixture-999';x.receipts[0].fingerprint='0'.repeat(64);});
  assert.throws(()=>observe(renamed));assert.equal(lookup(renamed,first),'UNKNOWN');
  const wrong=bad(end,x=>x.receipts[0].fingerprint='0'.repeat(64));assert.equal(lookup(wrong,first),'CONFLICT');assert.throws(()=>observe(wrong));
  const corrupt=bad(end,x=>{const s=JSON.parse(Buffer.from(x.state,'hex'));s.aggregates.Milestone['ms-fixture'].title='changed';const b=Buffer.from(JSON.stringify(s,null,2)+'\n');x.state=b.toString('hex');x.stateHash=sha(b);});
  assert.throws(()=>observe(corrupt));assert.equal(lookup(corrupt,first),'UNKNOWN');
  const edited=JSON.parse(first);edited.after.stateHash='0'.repeat(64);assert.throws(()=>validate(JSON.stringify(edited)));
  const alternate=JSON.parse(first);alternate.command.index=1;assert.throws(()=>validate(JSON.stringify(alternate)));
  assert.throws(()=>proposal(raw(1),first));assert.deepEqual(proposal(raw(0),first),validate(first));
  assert.throws(()=>observe(bad(end,x=>x.events[0].line='ff')));
  assert.throws(()=>observe(bad(end,x=>x.events[0].line+='0')));
  assert.throws(()=>observe(' '.repeat(LIMIT.row+1)));assert.throws(()=>observe(bad(end,x=>x.extra=true)));
  assert.throws(()=>observe(raw(0).replace('"revision":0','"revision":0,"revision":0')));
  for(let i=0;i<records.length;i++){const q=compileCommit(raw(i),records[i]);assert.match(q,/^WITH winner AS/);assert.ok(Buffer.byteLength(q)<=LIMIT.query);}
  assert.throws(()=>compileCommit(raw(1),first));
}));
test('source-only effect model never retries unknown or contradictory reply',()=>fixed(()=>{
  const first=ledger()[0];
  assert.deepEqual(disposition('1',raw(1),first),{status:'CONFIRMED',seen:'MATCH',stop:false});
  assert.deepEqual(disposition('0',raw(0),first),{status:'NONE_OBSERVED_STOP',seen:'ABSENT',stop:true});
  for(const reply of [undefined,'1\nextra','0',''])assert.equal(disposition(reply,raw(1),first).status,'UNKNOWN_STOP');
  assert.equal(disposition('1','invalid',first).status,'UNKNOWN_STOP');
  assert.throws(()=>nativeDispatch(),/UNBOUND_NO_DISPATCH/);
}));
test('async read cannot satisfy synchronous consumer',()=>{assert.throws(()=>kernel.render({read:async()=>({state:{revision:0}})}),TypeError);});

test('controlled isolated intent reservation is create-only and readback verified',()=>fixed(()=>{
  const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),{reserve}=require('./journal.cjs');
  const home=fs.mkdtempSync(path.join(os.tmpdir(),'rs012-source-journal-'));
  try{
    const root=fs.realpathSync(home),record=ledger()[0],r=reserve(root,record);
    assert.equal(r.bytes,Buffer.byteLength(record));assert.equal(r.sha256,sha(Buffer.from(record)));
    assert.equal(fs.readFileSync(r.file,'utf8'),record);
    assert.throws(()=>reserve(root,record),e=>e.code==='EEXIST');
    assert.equal(fs.readFileSync(r.file,'utf8'),record);
    const second=ledger()[1],other=path.join(root,validate(second).receipt.id+'.intent.json');
    fs.symlinkSync(r.file,other);
    assert.throws(()=>reserve(root,second),e=>e.code==='EEXIST');
    assert.equal(fs.readFileSync(r.file,'utf8'),record);
  }finally{fs.rmSync(home,{recursive:true,force:true});}
}));
