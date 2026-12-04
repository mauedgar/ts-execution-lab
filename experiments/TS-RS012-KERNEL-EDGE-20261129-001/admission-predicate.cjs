'use strict';
// NONPRODUCT pure comparison predicate. All inputs synthetic/untrusted until
// acquired by a separately qualified provider adapter. No IO, trust establishment,
// signature verification, consumption, grant creation, clock acquisition or dispatch.
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const MAX=4096;
const FIELDS=Object.freeze(['version','repositoryId','environmentId','ref','sourceCommit','sourceTree','markerCommit','markerTree','markerBlob','workflowBlob','runId','runAttempt','jobId','attempt','reviewerId','notBefore','expires']);
const SUBJECT=FIELDS.slice(1,15);
const SHA_KEYS=['sourceCommit','sourceTree','markerCommit','markerTree','markerBlob','workflowBlob'];
const ID_KEYS=['repositoryId','environmentId','runId','jobId','reviewerId'];
const sha=b=>createHash('sha256').update(b).digest('hex');
function keys(o,k){assert.ok(o&&typeof o==='object'&&!Array.isArray(o),'shape');assert.deepEqual(Object.keys(o).sort(),[...k].sort(),'keys');}
function string(s,re){assert.equal(typeof s,'string');assert.match(s,re);}
function time(n){assert.ok(Number.isSafeInteger(n)&&n>=0,'time');return n;}
function subject(s){
  keys(s,SUBJECT);
  for(const k of SHA_KEYS)string(s[k],/^[0-9a-f]{40}$/);
  for(const k of ID_KEYS)string(s[k],/^[1-9][0-9]{0,19}$/);
  string(s.ref,/^refs\/heads\/ee\/[a-z0-9_-]+(?:\/[a-z0-9_-]+)*$/);
  string(s.attempt,/^[A-Za-z0-9][A-Za-z0-9_.-]{7,127}$/);
  assert.equal(s.runAttempt,1,'not original run attempt');
}
function compareSynthetic({grantBytes,expectedDigest,expectedSubject,observedSubject,policy,approval,now}){
  // expectedDigest and expectedSubject must eventually arrive from an independently
  // authenticated immutable grant/request, not from grantBytes or worker self-report.
  assert.ok(Buffer.isBuffer(grantBytes)&&grantBytes.length>0&&grantBytes.length<=MAX,'grant size');
  string(expectedDigest,/^[a-f0-9]{64}$/);
  assert.equal(sha(grantBytes),expectedDigest,'grant digest mismatch');
  const raw=grantBytes.toString('ascii');
  assert.deepEqual(Buffer.from(raw,'ascii'),grantBytes,'grant ASCII');
  // Flat canonical object of scalar values only, before parsing. No nesting/escapes.
  assert.match(raw,/^\{"[A-Za-z]+":(?:"[A-Za-z0-9_.\/-]+"|[0-9]+)(?:,"[A-Za-z]+":(?:"[A-Za-z0-9_.\/-]+"|[0-9]+))*\}$/);
  const g=JSON.parse(raw);keys(g,FIELDS);assert.equal(JSON.stringify(g),raw,'canonical grant bytes');
  assert.equal(g.version,'RS012-D07-INERT-v1');
  subject(expectedSubject);subject(observedSubject);
  const bound=Object.fromEntries(SUBJECT.map(k=>[k,g[k]]));subject(bound);
  assert.deepEqual(bound,expectedSubject,'wrong externally bound subject');
  assert.deepEqual(observedSubject,bound,'wrong provider subject');
  keys(policy,['environmentId','requiredReviewerId','requiredReview','adminBypass','refAllowed','selfApprovalPrevented']);
  assert.equal(policy.environmentId,bound.environmentId);
  assert.equal(policy.requiredReviewerId,bound.reviewerId);
  assert.equal(policy.requiredReview,true);assert.equal(policy.adminBypass,false);
  assert.equal(policy.refAllowed,true);assert.equal(policy.selfApprovalPrevented,true);
  keys(approval,['runId','runAttempt','jobId','environmentId','reviewerId','state','at']);
  for(const k of ['runId','runAttempt','jobId','environmentId','reviewerId'])assert.equal(approval[k],bound[k]);
  assert.equal(approval.state,'approved');
  const lo=time(g.notBefore),hi=time(g.expires),at=time(approval.at),n=time(now);
  assert.ok(lo<hi&&lo<=at&&at<=n&&n<hi,'approval/grant time window');
  // This predicate is repeatable. It cannot consume an admission or prove actual
  // protection, approval authenticity, revocation status, freshness or exclusivity.
  return Object.freeze({status:'SYNTHETIC_BINDING_MATCH_ONLY',nativeDispatch:'NOT_ADMITTED',Product_effect:'NONE'});
}
module.exports={compareSynthetic};
