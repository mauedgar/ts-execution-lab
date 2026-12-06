'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const {createFixture,MODE,REF,ENV,ID}=require('./inert-entry-fixture.cjs');
const clone=o=>JSON.parse(JSON.stringify(o));
const hash=b=>createHash('sha256').update(b).digest('hex');
function setup(t,change=()=>{}){
  const subject={repositoryId:'123',environmentId:'456',environmentName:ENV,ref:REF,
    sourceCommit:'1'.repeat(40),sourceTree:'2'.repeat(40),markerCommit:'3'.repeat(40),
    markerTree:'4'.repeat(40),markerBlob:'5'.repeat(40),workflowBlob:'6'.repeat(40),
    runId:'789',runAttempt:1,jobId:'101',attempt:ID,initiatorId:'102',reviewerId:'102'};
  const grant={version:'RS014-D07-FIXTURE-v1',mode:MODE,subject,notBefore:1000,expires:2000};
  const raw=Buffer.from(JSON.stringify(grant));
  const control={digest:hash(raw),subject:clone(subject)};
  const observation={subject:clone(subject),policy:{environmentId:'456',environmentName:ENV,
    requiredReviewerId:'102',requiredReview:true,adminBypass:false,allowedRef:REF,selfApprovalPrevented:false},
    approval:{runId:'789',runAttempt:1,jobId:'101',environmentId:'456',reviewerId:'102',
    state:'approved',observedPendingAt:1100,observedApprovedAt:1150}};
  const config={control,raw,observations:[clone(observation),clone(observation)],
    times:[{earliestNowMs:1200,latestNowMs:1201},{earliestNowMs:1300,latestNowMs:1301},{earliestNowMs:1302,latestNowMs:1303}]};
  change(config);
  let oi=0,ci=0,f;
  f=createFixture({control:config.control,acquireGrant:()=>typeof config.raw==='function'?config.raw():config.raw,
    observe:()=>{const o=config.observations[oi++];if(typeof o==='function')return o(f,clone(observation));return o;},
    clock:()=>{const n=config.times[ci++];return typeof n==='function'?n():n;}});
  t.after(()=>f.close());return f;
}
const exists=p=>fs.existsSync(p);
test('positive entry creates exact reservation and fixed inert marker; second entry denied',t=>{
  let expected;
  const f=setup(t,c=>{expected=clone({subject:c.control.subject,digest:hash(c.raw),approval:c.observations[0].approval});});
  const r=f.run();assert.equal(r.status,'PASS_INERT_FIXTURE_ONLY');assert.equal(r.claimEffect,'CONFIRMED');
  assert.equal(r.markerEffect,'CONFIRMED');assert.equal(r.nativeDispatch,'NOT_ADMITTED');
  const claim=fs.readFileSync(f.paths.claimPath),marker=fs.readFileSync(f.paths.markerPath);
  assert.equal(hash(claim),r.claimDigest);assert.equal(hash(marker),r.markerDigest);
  const expectedClaim=Buffer.from(JSON.stringify({version:'RS014-D07-CLAIM-FIXTURE-v1',digest:expected.digest,subject:expected.subject,approval:expected.approval}));
  const expectedMarker=Buffer.from(JSON.stringify({version:'RS014-D07-MARKER-FIXTURE-v1',claimDigest:hash(expectedClaim),subject:expected.subject}));
  assert.deepEqual(claim,expectedClaim);assert.deepEqual(marker,expectedMarker);
  assert.equal(r.phase,'TERMINAL');assert.equal(r.effectScope,'CURRENT_INVOCATION_ONLY');
  assert.deepEqual(r.preBounds,{earliestNowMs:1200,latestNowMs:1201});
  assert.deepEqual(r.entryBounds,{earliestNowMs:1300,latestNowMs:1301});
  assert.deepEqual(r.postBounds,{earliestNowMs:1302,latestNowMs:1303});
  const again=f.run();assert.equal(again.status,'BLOCKED_ALREADY_INVOKED');
  assert.equal(again.claimEffect,'NONE');assert.equal(again.markerEffect,'NONE');
  assert.deepEqual(fs.readFileSync(f.paths.claimPath),claim);assert.deepEqual(fs.readFileSync(f.paths.markerPath),marker);
});
test('unattributed, malformed and wrong scope grants do not reserve or enter',t=>{
  for(const change of [
    c=>{c.control.digest='0'.repeat(64);},
    c=>{c.raw=Buffer.concat([c.raw,Buffer.from('\n')]);c.control.digest=hash(c.raw);},
    c=>{const g=JSON.parse(c.raw);g.subject.ref='refs/heads/old';c.raw=Buffer.from(JSON.stringify(g));c.control.digest=hash(c.raw);}
  ]){const f=setup(t,change),r=f.run();assert.equal(r.status,'BLOCKED_PRECONDITION');assert.equal(r.claimEffect,'NONE');assert.equal(exists(f.paths.claimPath),false);assert.equal(exists(f.paths.markerPath),false);}
});
test('wrong provider identity, policy, approval or initial clock deny before reservation',t=>{
  for(const change of [
    c=>{c.observations[0].subject.jobId='999';},
    c=>{c.observations[0].policy.adminBypass=true;},
    c=>{c.observations[0].approval.state='pending';},
    c=>{c.observations[0].approval.reviewerId='999';},
    c=>{c.times[0]={earliestNowMs:1999,latestNowMs:2000};},
    c=>{c.times[0]=undefined;}
  ]){const f=setup(t,change),r=f.run();assert.equal(r.status,'BLOCKED_PRECONDITION');assert.equal(r.claimEffect,'NONE');assert.equal(exists(f.paths.claimPath),false);assert.equal(exists(f.paths.markerPath),false);}
});
test('reservation retained but no marker when final entry expiry or clock evidence fails',t=>{
  for(const final of [{earliestNowMs:1999,latestNowMs:2000},undefined,{earliestNowMs:1301,latestNowMs:1300},{earliestNowMs:1199,latestNowMs:1200}]){
    const f=setup(t,c=>{c.times[1]=final;}),r=f.run();assert.equal(r.status,'BLOCKED_PRECONDITION');
    assert.equal(r.phase,'ENTRY_CLOCK');assert.equal(r.claimEffect,'CONFIRMED');assert.equal(r.markerEffect,'NONE');
    assert.equal(exists(f.paths.claimPath),true);assert.equal(exists(f.paths.markerPath),false);
  }
});
test('changed fresh subject/policy/approval or absent fresh observation deny entry',t=>{
  for(const change of [
    c=>{c.observations[1].subject.runId='999';},
    c=>{c.observations[1].policy.requiredReview=false;},
    c=>{c.observations[1].approval.observedApprovedAt=1151;},
    c=>{c.observations[1]=undefined;}
  ]){const f=setup(t,change),r=f.run();assert.equal(r.status,'BLOCKED_PRECONDITION');assert.equal(r.phase,'ENTRY_REOBSERVE');assert.equal(r.claimEffect,'CONFIRMED');assert.equal(exists(f.paths.markerPath),false);}
});
test('changed reservation at actual entry denies marker; reservation effect retained',t=>{
  const f=setup(t,c=>{c.observations[1]=(fixture,o)=>{fs.writeFileSync(fixture.paths.claimPath,'changed');return o;};});
  const r=f.run();assert.equal(r.status,'BLOCKED_PRECONDITION');assert.equal(r.claimEffect,'CONFIRMED');
  assert.equal(r.phase,'ENTRY_REOBSERVE');assert.equal(r.error,'THROWN_object');assert.equal(exists(f.paths.markerPath),false);
});
test('expiry crossed during marker write/readback or unproven clock order is NOT a pass',t=>{
  for(const post of [{earliestNowMs:1999,latestNowMs:2000},{earliestNowMs:1299,latestNowMs:1300},undefined]){
    const f=setup(t,c=>{c.times[2]=post;}),r=f.run();
    assert.equal(r.status,'FAIL_ENTRY_INTERVAL_UNPROVEN');assert.equal(r.markerEffect,'CONFIRMED');
    assert.equal(exists(f.paths.markerPath),true);assert.equal(r.nativeDispatch,'NOT_ADMITTED');
  }
});
test('unknown marker creation cannot be called no-effect or retried',t=>{
  const f=setup(t,c=>{c.observations[1]=(fixture,o)=>{fs.writeFileSync(fixture.paths.markerPath,'foreign',{flag:'wx'});return o;};});
  const r=f.run();assert.equal(r.status,'UNKNOWN_EFFECT');assert.equal(r.markerEffect,'UNKNOWN');
  assert.equal(fs.readFileSync(f.paths.markerPath,'utf8'),'foreign');assert.equal(r.claimEffect,'CONFIRMED');
});

test('preexisting local reservation is not replaced or consumed again',t=>{
  const f=setup(t);fs.writeFileSync(f.paths.claimPath,'original',{flag:'wx'});
  const r=f.run();assert.equal(r.status,'BLOCKED_EXISTING_RESERVATION');assert.equal(r.claimEffect,'NONE');assert.equal(r.markerEffect,'NONE');
  assert.equal(fs.readFileSync(f.paths.claimPath,'utf8'),'original');assert.equal(exists(f.paths.markerPath),false);
});

test('F01 arbitrary thrown values at acquisition return terminal denial without coercion',t=>{
  let hooks=0;
  const hostile={get message(){hooks++;throw Error('getter');},toString(){hooks++;throw Error('conversion');}};
  for(const [v,kind] of [[null,'THROWN_NULL'],[undefined,'THROWN_undefined'],[hostile,'THROWN_object'],[Symbol('opaque'),'THROWN_symbol']]){
    const f=setup(t,c=>{c.raw=()=>{throw v;};});const r=f.run();
    assert.equal(r.status,'BLOCKED_PRECONDITION');assert.equal(r.phase,'ACQUIRE');assert.equal(r.error,kind);
    assert.equal(r.claimEffect,'NONE');assert.equal(r.markerEffect,'NONE');
    assert.equal(exists(f.paths.claimPath),false);assert.equal(exists(f.paths.markerPath),false);
  }
  assert.equal(hooks,0);
});
test('F01 thrown undefined in fresh observation preserves confirmed reservation',t=>{
  const f=setup(t,c=>{c.observations[1]=()=>{throw undefined;};});const r=f.run();
  assert.equal(r.status,'BLOCKED_PRECONDITION');assert.equal(r.phase,'ENTRY_REOBSERVE');
  assert.equal(r.error,'THROWN_undefined');assert.equal(r.claimEffect,'CONFIRMED');assert.equal(r.markerEffect,'NONE');
  assert.equal(hash(fs.readFileSync(f.paths.claimPath)),r.claimDigest);assert.equal(exists(f.paths.markerPath),false);
});
test('F01 null after confirmed marker preserves receipt and exact bytes, not false NONE',t=>{
  const f=setup(t,c=>{c.times[2]=()=>{throw null;};});const r=f.run();
  assert.equal(r.status,'FAIL_ENTRY_INTERVAL_UNPROVEN');assert.equal(r.phase,'POST_ENTRY_CLOCK');
  assert.equal(r.error,'THROWN_NULL');assert.equal(r.claimEffect,'CONFIRMED');assert.equal(r.markerEffect,'CONFIRMED');
  const claim=fs.readFileSync(f.paths.claimPath),marker=fs.readFileSync(f.paths.markerPath);
  assert.equal(hash(claim),r.claimDigest);assert.equal(hash(marker),r.markerDigest);
  assert.equal(JSON.parse(marker).claimDigest,r.claimDigest);
  const second=f.run();assert.equal(second.status,'BLOCKED_ALREADY_INVOKED');
  assert.equal(second.effectScope,'CURRENT_INVOCATION_ONLY');assert.deepEqual(fs.readFileSync(f.paths.markerPath),marker);
});
test('A03 alternate valid source and principal subjects fail binding',t=>{
  for(const change of [
    ...['sourceCommit','sourceTree','markerBlob','workflowBlob'].map(k=>c=>{c.observations[0].subject[k]='a'.repeat(40);}),
    c=>{c.observations[0].subject.initiatorId=c.observations[0].subject.reviewerId='103';}
  ]){const f=setup(t,change),r=f.run();assert.equal(r.status,'BLOCKED_PRECONDITION');assert.equal(r.claimEffect,'NONE');assert.equal(exists(f.paths.markerPath),false);}
});
test('A03 malformed, oversized, duplicate and overlong grants denied',t=>{
  for(const mutate of [
    b=>Buffer.from('{'),
    b=>Buffer.alloc(4097,65),
    b=>Buffer.from(b.toString().replace('"runId":"789"','"runId":"789","runId":"789"')),
    b=>{const g=JSON.parse(b);g.expires=902000;return Buffer.from(JSON.stringify(g));}
  ]){const f=setup(t,c=>{c.raw=mutate(c.raw);c.control.digest=hash(c.raw);}),r=f.run();assert.equal(r.status,'BLOCKED_PRECONDITION');assert.equal(r.claimEffect,'NONE');assert.equal(exists(f.paths.claimPath),false);}
});
test('A03 reservation write response loss and readback failure retain UNKNOWN',t=>{
  for(const phase of ['RESERVE','RESERVATION_READBACK']){
    const f=setup(t);
    const write=fs.writeFileSync,read=fs.readFileSync;
    try{
      if(phase==='RESERVE')t.mock.method(fs,'writeFileSync',(p,...args)=>{const result=write(p,...args);if(p===f.paths.claimPath)throw Error('simulated reply loss');return result;});
      else t.mock.method(fs,'readFileSync',(p,...args)=>{if(p===f.paths.claimPath)throw Error('simulated readback failure');return read(p,...args);});
      const r=f.run();assert.equal(r.status,'UNKNOWN_EFFECT');assert.equal(r.phase,phase);
      assert.equal(r.claimEffect,'UNKNOWN');assert.equal(r.markerEffect,'NONE');
    }finally{t.mock.restoreAll();}
    assert.equal(exists(f.paths.claimPath),true);assert.equal(exists(f.paths.markerPath),false);
    assert.equal(f.run().status,'BLOCKED_ALREADY_INVOKED');
  }
});
