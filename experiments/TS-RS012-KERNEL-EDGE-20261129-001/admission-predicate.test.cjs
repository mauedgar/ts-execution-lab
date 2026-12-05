'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {compareSynthetic}=require('./admission-predicate.cjs');
const hash=b=>createHash('sha256').update(b).digest('hex');
const ref='refs/heads/ee/rs012-d07-native-gate-20261204-001',env='ts-rs012-d07-inert-gate';
function fixture(){
  const expectedSubject={repositoryId:'123',environmentId:'456',environmentName:env,ref,sourceCommit:'1'.repeat(40),sourceTree:'2'.repeat(40),markerCommit:'3'.repeat(40),markerTree:'4'.repeat(40),markerBlob:'5'.repeat(40),workflowBlob:'6'.repeat(40),runId:'789',runAttempt:1,jobId:'101',attempt:'SYNTHETIC-A001',initiatorId:'102',reviewerId:'102'};
  const g={version:'RS012-D07-INERT-v3',mode:'SINGLE-DEVELOPER-INERT',...expectedSubject,notBefore:1000,expires:2000};
  const grantBytes=Buffer.from(JSON.stringify(g));
  return {grantBytes,expectedDigest:hash(grantBytes),expectedSubject,observedSubject:{...expectedSubject},policy:{environmentId:'456',environmentName:env,requiredReviewerId:'102',requiredReview:true,adminBypass:false,allowedRef:ref,selfApprovalPrevented:false},approval:{runId:'789',runAttempt:1,jobId:'101',environmentId:'456',reviewerId:'102',state:'approved',observedPendingAt:1100,observedApprovedAt:1150},nowBounds:{earliestNowMs:1200,latestNowMs:1201}};
}
function changeGrant(x,f){const g=JSON.parse(x.grantBytes);f(g);x.grantBytes=Buffer.from(JSON.stringify(g));x.expectedDigest=hash(x.grantBytes);}
test('same Developer approval is synthetic match, never IR or consumed grant',()=>{
  const x=fixture(),r=compareSynthetic(x);assert.deepEqual(r,{status:'SYNTHETIC_BINDING_MATCH_ONLY',mode:'SINGLE-DEVELOPER-INERT',nativeDispatch:'NOT_ADMITTED',independentReview:'NOT_ESTABLISHED_BY_APPROVAL',Product_effect:'NONE'});assert.deepEqual(compareSynthetic(x),r);
});
test('valid alternative subject values fail equality, not just format',()=>{
  for(const k of ['repositoryId','environmentId','sourceCommit','sourceTree','markerCommit','markerTree','markerBlob','workflowBlob','runId','jobId','attempt']){
    const x=fixture(),v=x.observedSubject[k],other=v.length===40?'a'.repeat(40):k==='attempt'?'SYNTHETIC-A002':'999';x.observedSubject[k]=other;assert.throws(()=>compareSynthetic(x),/wrong provider subject/,k);
    const y=fixture();changeGrant(y,g=>g[k]=other);assert.throws(()=>compareSynthetic(y),/wrong externally bound subject/,k);
  }
  const x=fixture();x.observedSubject.initiatorId=x.observedSubject.reviewerId='103';assert.throws(()=>compareSynthetic(x),/wrong provider subject/);
});
test('single-owner scope cannot extend to another environment, branch or principal',()=>{
  for(const [k,v] of [['environmentName','other-env'],['ref','refs/heads/ee/other'],['initiatorId','103'],['reviewerId','103'],['runAttempt',2]]){const x=fixture();x.observedSubject[k]=v;assert.throws(()=>compareSynthetic(x));}
  for(const [k,v] of [['version','RS012-D07-INERT-v2'],['mode','OTHER-MODE']]){const x=fixture();changeGrant(x,g=>g[k]=v);assert.throws(()=>compareSynthetic(x));}
});
test('approval, required review, exact branch, no bypass and self-review mode are mandatory',()=>{
  for(const k of Object.keys(fixture().policy)){const x=fixture();delete x.policy[k];assert.throws(()=>compareSynthetic(x));const y=fixture();y.policy[k]=typeof y.policy[k]==='boolean'?!y.policy[k]:'999';assert.throws(()=>compareSynthetic(y));}
  for(const k of Object.keys(fixture().approval)){const x=fixture();delete x.approval[k];assert.throws(()=>compareSynthetic(x));}
  for(const [k,v] of [['runId','790'],['jobId','103'],['reviewerId','103'],['environmentId','457'],['runAttempt',2],['state','pending']]){const x=fixture();x.approval[k]=v;assert.throws(()=>compareSynthetic(x));}
});
test('entire conservative observed interval inside grant and before now',()=>{
  const x=fixture();x.approval.observedPendingAt=1000;x.approval.observedApprovedAt=1001;x.nowBounds={earliestNowMs:1001,latestNowMs:1001};assert.equal(compareSynthetic(x).nativeDispatch,'NOT_ADMITTED');
  for(const [k,v] of [['observedPendingAt',999],['observedPendingAt',1150],['observedApprovedAt',1100],['observedApprovedAt',1201],['observedApprovedAt',2000],['observedApprovedAt',NaN]]){const y=fixture();y.approval[k]=v;assert.throws(()=>compareSynthetic(y));}
  for(const n of [999,1149,2000,NaN,Infinity,-1,1200.5]){const y=fixture();y.nowBounds={earliestNowMs:n,latestNowMs:n};assert.throws(()=>compareSynthetic(y));}
});
test('bounded compact grant and plain data reject wrong digest, duplicate, nested, malformed and extra fields',()=>{
  const x=fixture();x.expectedDigest='0'.repeat(64);assert.throws(()=>compareSynthetic(x),/grant digest mismatch/);
  const s=fixture().grantBytes.toString();
  for(const b of [Buffer.from(s+'\n'),Buffer.from(s.replace('"runId":"789"','"runId":"789","runId":"789"')),Buffer.from(s.replace('"runAttempt":1','"runAttempt":1e0')),Buffer.from(s.replace('"runId":"789"','"runId":["789"]')),Buffer.from(s.replace('"runId":"789"','"runId":"78 9"')),Buffer.concat([Buffer.from([255]),Buffer.from(s)]),Buffer.alloc(4097,65)]){const y=fixture();y.grantBytes=b;y.expectedDigest=hash(b);assert.throws(()=>compareSynthetic(y));}
  const z=fixture();Object.defineProperty(z.policy,'requiredReview',{get(){throw Error('getter invoked')},enumerable:true});assert.throws(()=>compareSynthetic(z),/plain data field required/);
  const q=fixture();q.approval.extra=true;assert.throws(()=>compareSynthetic(q));
});
test('one digest-bound grant window: a longer valid-format grant cannot borrow a shorter window',()=>{
  const x=fixture();changeGrant(x,g=>g.expires=2000000);
  assert.throws(()=>compareSynthetic(x),/invalid grant window/);
  const y=fixture();changeGrant(y,g=>g.expires=901000);
  y.nowBounds={earliestNowMs:900998,latestNowMs:900999};
  assert.equal(compareSynthetic(y).nativeDispatch,'NOT_ADMITTED');
  y.nowBounds.latestNowMs=901000;assert.throws(()=>compareSynthetic(y),/expired/);
});
test('composed clock bounds cannot be omitted, inverted, scalar, or supplied with a second window',()=>{
  for(const clock of [undefined,1200,{earliestNowMs:1200},{earliestNowMs:1201,latestNowMs:1200},{earliestNowMs:1200,latestNowMs:2000},{earliestNowMs:1200,latestNowMs:1201,expiresMs:4000}]){
    const x=fixture();x.nowBounds=clock;assert.throws(()=>compareSynthetic(x));
  }
  const x=fixture();delete x.nowBounds;x.now=1200;assert.throws(()=>compareSynthetic(x));
  const y=fixture();y.window={notBeforeMs:1000,expiresMs:2000};assert.throws(()=>compareSynthetic(y));
  const z=fixture();Object.defineProperty(z.nowBounds,'latestNowMs',{enumerable:true,get(){throw Error('getter invoked')}});assert.throws(()=>compareSynthetic(z),/plain data field required/);
});
