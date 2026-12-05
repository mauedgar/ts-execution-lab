'use strict';
// NONPRODUCT inert single-Developer comparison. Inputs are hypothetical plain
// data, not independently authenticated provider records. No IO or dispatch.
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {checkDeadline}=require('./deadline-guard.cjs');
const MAX=4096;
const MODE='SINGLE-DEVELOPER-INERT';
const REF='refs/heads/ee/rs012-d07-native-gate-20261204-001';
const ENV='ts-rs012-d07-inert-gate';
const SUBJECT=Object.freeze(['repositoryId','environmentId','environmentName','ref','sourceCommit','sourceTree','markerCommit','markerTree','markerBlob','workflowBlob','runId','runAttempt','jobId','attempt','initiatorId','reviewerId']);
const FIELDS=['version','mode',...SUBJECT,'notBefore','expires'];
const SHA_KEYS=['sourceCommit','sourceTree','markerCommit','markerTree','markerBlob','workflowBlob'];
const ID_KEYS=['repositoryId','environmentId','runId','jobId','initiatorId','reviewerId'];
const sha=b=>createHash('sha256').update(b).digest('hex');
// Plain flat data only; no accessor properties or unexpected keys. This is
// not a sandbox against malicious in-process JavaScript (including Proxies).
function keys(o,k){
  assert.ok(o&&typeof o==='object'&&Object.getPrototypeOf(o)===Object.prototype,'plain object required');
  const own=Reflect.ownKeys(o);assert.equal(own.length,k.length,'key count');
  for(const name of k){const d=Object.getOwnPropertyDescriptor(o,name);assert.ok(d&&Object.hasOwn(d,'value')&&d.enumerable,'plain data field required');}
}
function string(s,re,max){assert.equal(typeof s,'string');assert.ok(s.length<=max,'field size');assert.match(s,re);}
function subject(s){
  keys(s,SUBJECT);
  for(const k of SHA_KEYS)string(s[k],/^[0-9a-f]{40}$/,40);
  for(const k of ID_KEYS)string(s[k],/^[1-9][0-9]{0,19}$/,20);
  assert.equal(s.environmentName,ENV,'environment scope');
  assert.equal(s.ref,REF,'branch scope');
  string(s.attempt,/^[A-Za-z0-9][A-Za-z0-9_.-]{7,127}$/,128);
  assert.equal(s.runAttempt,1,'not original run attempt');
  assert.equal(s.initiatorId,s.reviewerId,'single-Developer scope');
}
function compareSynthetic(input){
  keys(input,['grantBytes','expectedDigest','expectedSubject','observedSubject','policy','approval','nowBounds']);
  const {grantBytes,expectedDigest,expectedSubject,observedSubject,policy,approval,nowBounds}=input;
  assert.ok(Buffer.isBuffer(grantBytes)&&grantBytes.length>0&&grantBytes.length<=MAX,'grant size');
  string(expectedDigest,/^[a-f0-9]{64}$/,64);
  assert.equal(sha(grantBytes),expectedDigest,'grant digest mismatch');
  const raw=grantBytes.toString('ascii');
  assert.deepEqual(Buffer.from(raw,'ascii'),grantBytes,'grant ASCII');
  assert.match(raw,/^\{"[A-Za-z]+":(?:"[A-Za-z0-9_.\/-]+"|[0-9]+)(?:,"[A-Za-z]+":(?:"[A-Za-z0-9_.\/-]+"|[0-9]+))*\}$/);
  const g=JSON.parse(raw);keys(g,FIELDS);
  assert.equal(JSON.stringify(g),raw,'exact compact grant representation');
  assert.equal(g.version,'RS012-D07-INERT-v3');assert.equal(g.mode,MODE);
  subject(expectedSubject);subject(observedSubject);
  const bound=Object.fromEntries(SUBJECT.map(k=>[k,g[k]]));subject(bound);
  assert.deepEqual(bound,expectedSubject,'wrong externally bound subject');
  assert.deepEqual(observedSubject,bound,'wrong provider subject');
  keys(policy,['environmentId','environmentName','requiredReviewerId','requiredReview','adminBypass','allowedRef','selfApprovalPrevented']);
  assert.equal(policy.environmentId,bound.environmentId);
  assert.equal(policy.environmentName,ENV);
  assert.equal(policy.requiredReviewerId,bound.reviewerId);
  assert.equal(policy.requiredReview,true);assert.equal(policy.adminBypass,false);
  assert.equal(policy.allowedRef,REF);assert.equal(policy.selfApprovalPrevented,false);
  keys(approval,['runId','runAttempt','jobId','environmentId','reviewerId','state','observedPendingAt','observedApprovedAt']);
  for(const k of ['runId','runAttempt','jobId','environmentId','reviewerId'])assert.equal(approval[k],bound[k]);
  assert.equal(approval.state,'approved');
  // Conservative interval, not fabricated exact approval timestamp. Both
  // observations must eventually be authenticated, fresh, same-run records
  // bracketing a real pending-to-approved transition. Here only compare data.
  // Milliseconds throughout. Derive the window from the very same digest-
  // checked grant and observations from the identity-checked approval above.
  // No independent deadline window, scalar clock fallback, or cached PASS.
  keys(nowBounds,['earliestNowMs','latestNowMs']);
  checkDeadline({notBeforeMs:g.notBefore,expiresMs:g.expires},{
    pendingObservedMs:approval.observedPendingAt,
    approvedObservedMs:approval.observedApprovedAt,
    earliestNowMs:nowBounds.earliestNowMs,latestNowMs:nowBounds.latestNowMs
  });
  return Object.freeze({status:'SYNTHETIC_BINDING_MATCH_ONLY',mode:MODE,nativeDispatch:'NOT_ADMITTED',independentReview:'NOT_ESTABLISHED_BY_APPROVAL',Product_effect:'NONE'});
}
module.exports={compareSynthetic};
