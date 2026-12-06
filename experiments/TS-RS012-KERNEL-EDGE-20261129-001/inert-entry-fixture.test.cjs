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
  f=createFixture({control:config.control,acquireGrant:()=>config.raw,
    observe:()=>{const o=config.observations[oi++];if(typeof o==='function')return o(f,clone(observation));return o;},
    clock:()=>config.times[ci++]});
  t.after(()=>f.close());return f;
}
const exists=p=>fs.existsSync(p);
test('positive entry creates exact reservation and fixed inert marker; second entry denied',t=>{
  const f=setup(t);
  const r=f.run();assert.equal(r.status,'PASS_INERT_FIXTURE_ONLY');assert.equal(r.claimEffect,'CONFIRMED');
  assert.equal(r.markerEffect,'CONFIRMED');assert.equal(r.nativeDispatch,'NOT_ADMITTED');
  const claim=fs.readFileSync(f.paths.claimPath),marker=fs.readFileSync(f.paths.markerPath);
  assert.equal(hash(claim),r.claimDigest);assert.equal(hash(marker),r.markerDigest);
  assert.equal(JSON.parse(marker).claimDigest,r.claimDigest);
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
  assert.match(r.error,/claim changed/);assert.equal(exists(f.paths.markerPath),false);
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
