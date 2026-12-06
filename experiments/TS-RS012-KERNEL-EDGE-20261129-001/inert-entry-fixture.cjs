'use strict';
// NONPRODUCT executable inert composition fixture, NOT a native admission adapter.
// Only local create-only files under a fresh temporary directory. No network,
// credentials, external paths, subprocess, PG, nativeDispatch or effect callback.
// Fixture ports below are deliberately synthetic; no authentication is claimed.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {createHash}=require('node:crypto');
const {checkDeadline}=require('./deadline-guard.cjs');
const MODE='INERT_FIXTURE_ONLY';
const REF='refs/heads/ee/rs014-d07-inert-entry-fixture-only';
const ENV='rs014-fixture-only';
const ID='TS-RS014-D07-INERT-ENTRY-FIXTURE-A001';
const SUBJECT=['repositoryId','environmentId','environmentName','ref','sourceCommit','sourceTree','markerCommit','markerTree','markerBlob','workflowBlob','runId','runAttempt','jobId','attempt','initiatorId','reviewerId'];
const sha=b=>createHash('sha256').update(b).digest('hex');
const bytes=o=>Buffer.from(JSON.stringify(o),'utf8');
const copy=o=>JSON.parse(JSON.stringify(o));
function keys(o,k){
  assert.ok(o&&Object.getPrototypeOf(o)===Object.prototype,'plain record');
  assert.deepEqual(Object.keys(o).sort(),[...k].sort(),'fields');
}
function subject(s){
  keys(s,SUBJECT);
  for(const k of ['repositoryId','environmentId','runId','jobId','initiatorId','reviewerId']){
    assert.equal(typeof s[k],'string');assert.match(s[k],/^[1-9][0-9]{0,19}$/);
  }
  for(const k of ['sourceCommit','sourceTree','markerCommit','markerTree','markerBlob','workflowBlob']){
    assert.equal(typeof s[k],'string');assert.match(s[k],/^[a-f0-9]{40}$/);
  }
  assert.equal(s.ref,REF);assert.equal(s.environmentName,ENV);assert.equal(s.attempt,ID);
  assert.equal(s.runAttempt,1);assert.equal(s.initiatorId,s.reviewerId);
}
function policy(s){
  return {environmentId:s.environmentId,environmentName:ENV,requiredReviewerId:s.reviewerId,
    requiredReview:true,adminBypass:false,allowedRef:REF,selfApprovalPrevented:false};
}
function parseGrant(raw,c){
  assert.ok(Buffer.isBuffer(raw)&&raw.length>0&&raw.length<=4096,'grant bytes');
  assert.equal(sha(raw),c.digest,'external digest mismatch');
  const g=JSON.parse(raw.toString('utf8'));
  keys(g,['version','mode','subject','notBefore','expires']);
  assert.deepEqual(bytes(g),raw,'noncanonical bytes');
  assert.equal(g.version,'RS014-D07-FIXTURE-v1');assert.equal(g.mode,MODE);
  subject(g.subject);assert.deepEqual(g.subject,c.subject,'external subject mismatch');
  return g;
}
function observation(o,s){
  keys(o,['subject','policy','approval']);
  subject(o.subject);assert.deepEqual(o.subject,s,'observed subject mismatch');
  assert.deepEqual(o.policy,policy(s),'policy mismatch');
  const a=o.approval;
  keys(a,['runId','runAttempt','jobId','environmentId','reviewerId','state','observedPendingAt','observedApprovedAt']);
  for(const k of ['runId','runAttempt','jobId','environmentId','reviewerId'])assert.equal(a[k],s[k],'approval identity');
  assert.equal(a.state,'approved');
  return copy(o);
}
function deadline(g,o,clock){
  const n=clock();keys(n,['earliestNowMs','latestNowMs']);
  checkDeadline({notBeforeMs:g.notBefore,expiresMs:g.expires},{
    pendingObservedMs:o.approval.observedPendingAt,approvedObservedMs:o.approval.observedApprovedAt,
    earliestNowMs:n.earliestNowMs,latestNowMs:n.latestNowMs});
  return copy(n);
}
// control is fixture-driver owned, separate from acquireGrant and observe;
// no worker-supplied digest/subject argument exists on run(). Ports are NOT
// hardened against malicious in-process JS. Do not bind them to live inputs.
// Catch arbitrary thrown JS values without property access or coercion.
function failureKind(value){
  if(value===null)return 'THROWN_NULL';
  return 'THROWN_'+typeof value;
}
function createFixture({control,acquireGrant,observe,clock}){
  keys(control,['digest','subject']);
  const c=copy(control);subject(c.subject);
  assert.equal(typeof c.digest,'string');assert.match(c.digest,/^[a-f0-9]{64}$/);
  for(const f of [acquireGrant,observe,clock])assert.equal(typeof f,'function');
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'rs014-d07-fixture-'));
  const claimPath=path.join(dir,'claim.json'),markerPath=path.join(dir,'marker.json');
  let closed=false,attempted=false;
  function run(){
    assert.equal(closed,false,'fixture closed');
    let phase='ACQUIRE',claimEffect='NONE',markerEffect='NONE',claimDigest=null,markerDigest=null;
    let preBounds=null,entryBounds=null,postBounds=null;
    function receipt(status,error=null){
      return Object.freeze({status,phase,error,claimEffect,markerEffect,claimDigest,markerDigest,
        preBounds,entryBounds,postBounds,effectScope:'CURRENT_INVOCATION_ONLY',scope:MODE,nativeDispatch:'NOT_ADMITTED',Product_effect:'NONE'});
    }
    if(attempted)return receipt('BLOCKED_ALREADY_INVOKED');
    attempted=true;
    try{
      const g=parseGrant(acquireGrant(),c);
      const pre=observation(observe(),c.subject);
      preBounds=deadline(g,pre,clock);
      const claim=bytes({version:'RS014-D07-CLAIM-FIXTURE-v1',digest:c.digest,subject:c.subject,approval:pre.approval});
      claimDigest=sha(claim);
      phase='RESERVE';
      claimEffect='UNKNOWN';
      try{fs.writeFileSync(claimPath,claim,{flag:'wx',mode:0o600});}
      catch(e){
        if(e.code==='EEXIST'){claimEffect='NONE';return receipt('BLOCKED_EXISTING_RESERVATION');}
        throw e;
      }
      phase='RESERVATION_READBACK';
      assert.deepEqual(fs.readFileSync(claimPath),claim,'claim readback mismatch');
      claimEffect='CONFIRMED';
      phase='ENTRY_REOBSERVE';
      const fresh=observation(observe(),c.subject);
      assert.deepEqual(fresh,pre,'provider evidence changed');
      assert.deepEqual(fs.readFileSync(claimPath),claim,'claim changed before entry');
      // Prepare fixed marker before clock check. No async gap or arbitrary
      // effect callback. Filesystem latency is NOT atomic with wall clock.
      const marker=bytes({version:'RS014-D07-MARKER-FIXTURE-v1',claimDigest,subject:c.subject});
      markerDigest=sha(marker);
      phase='ENTRY_CLOCK';
      entryBounds=deadline(g,fresh,clock);
      assert.ok(preBounds.latestNowMs<=entryBounds.earliestNowMs,'unproven clock order before entry');
      phase='INERT_MARKER';
      markerEffect='UNKNOWN';
      fs.writeFileSync(markerPath,marker,{flag:'wx',mode:0o600});
      assert.deepEqual(fs.readFileSync(markerPath),marker,'marker readback mismatch');
      markerEffect='CONFIRMED';
      phase='POST_ENTRY_CLOCK';
      postBounds=deadline(g,fresh,clock);
      assert.ok(entryBounds.latestNowMs<=postBounds.earliestNowMs,'unproven clock order');
      phase='TERMINAL';
      return receipt('PASS_INERT_FIXTURE_ONLY');
    }catch(e){
      const status=markerEffect==='CONFIRMED'?'FAIL_ENTRY_INTERVAL_UNPROVEN':
        (claimEffect==='UNKNOWN'||markerEffect==='UNKNOWN')?'UNKNOWN_EFFECT':
        'BLOCKED_PRECONDITION';
      return receipt(status,failureKind(e));
    }
  }
  // Explicit test custody: paths are local fixture data, not provider refs.
  // Only close at terminal test teardown, never to regain a launch claim.
  return Object.freeze({run,paths:Object.freeze({claimPath,markerPath}),close(){
    if(!closed){closed=true;fs.rmSync(dir,{recursive:true,force:true});}
  }});
}
module.exports={createFixture,MODE,REF,ENV,ID};
