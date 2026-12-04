'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {compareSynthetic}=require('./admission-predicate.cjs');
const hash=b=>createHash('sha256').update(b).digest('hex');
function fixture(){
  const expectedSubject={repositoryId:'123',environmentId:'456',ref:'refs/heads/ee/inert-fixture',sourceCommit:'1'.repeat(40),sourceTree:'2'.repeat(40),markerCommit:'3'.repeat(40),markerTree:'4'.repeat(40),markerBlob:'5'.repeat(40),workflowBlob:'6'.repeat(40),runId:'789',runAttempt:1,jobId:'101',attempt:'SYNTHETIC-A001',reviewerId:'102'};
  const g={version:'RS012-D07-INERT-v1',...expectedSubject,notBefore:1000,expires:2000};
  const grantBytes=Buffer.from(JSON.stringify(g));
  return {grantBytes,expectedDigest:hash(grantBytes),expectedSubject,observedSubject:{...expectedSubject},policy:{environmentId:'456',requiredReviewerId:'102',requiredReview:true,adminBypass:false,refAllowed:true,selfApprovalPrevented:true},approval:{runId:'789',runAttempt:1,jobId:'101',environmentId:'456',reviewerId:'102',state:'approved',at:1100},now:1200};
}
test('exact synthetic subject matches; repeat match is NOT a consumed grant',()=>{
  const x=fixture(),r=compareSynthetic(x);assert.deepEqual(r,{status:'SYNTHETIC_BINDING_MATCH_ONLY',nativeDispatch:'NOT_ADMITTED',Product_effect:'NONE'});assert.deepEqual(compareSynthetic(x),r);
});
test('every observed subject field mismatch fails even on same attempt',()=>{
  for(const k of Object.keys(fixture().observedSubject)){const x=fixture();x.observedSubject[k]=k==='runAttempt'?2:'wrong';assert.throws(()=>compareSynthetic(x),undefined,k);}
  const x=fixture();x.observedSubject.runId='790';assert.throws(()=>compareSynthetic(x),/wrong provider subject/);
});
test('modified grant and rehashed wrong subject are not admitted',()=>{
  for(const k of Object.keys(fixture().expectedSubject)){const x=fixture(),g=JSON.parse(x.grantBytes);g[k]=k==='runAttempt'?2:'wrong';x.grantBytes=Buffer.from(JSON.stringify(g));assert.throws(()=>compareSynthetic(x),/grant digest mismatch/);x.expectedDigest=hash(x.grantBytes);assert.throws(()=>compareSynthetic(x),undefined,k);}
});
test('missing or mismatched protection and approval observation blocks',()=>{
  for(const k of Object.keys(fixture().policy)){const x=fixture();delete x.policy[k];assert.throws(()=>compareSynthetic(x));const y=fixture();y.policy[k]=typeof y.policy[k]==='boolean'?!y.policy[k]:'999';assert.throws(()=>compareSynthetic(y));}
  for(const k of Object.keys(fixture().approval)){const x=fixture();delete x.approval[k];assert.throws(()=>compareSynthetic(x));const y=fixture();y.approval[k]=k==='at'?999:k==='runAttempt'?2:'999';assert.throws(()=>compareSynthetic(y));}
});
test('grant and approval time endpoints are fail closed',()=>{
  const x=fixture();x.approval.at=1000;x.now=1000;assert.equal(compareSynthetic(x).nativeDispatch,'NOT_ADMITTED');
  for(const now of [999,1099,2000,2001,NaN,Infinity,-1,1200.5]){const y=fixture();y.now=now;assert.throws(()=>compareSynthetic(y));}
});
test('noncanonical flat grant rejects malformed, duplicate, nested and oversized bytes',()=>{
  const s=fixture().grantBytes.toString();
  for(const b of [Buffer.from(s+'\n'),Buffer.from(s.replace('"runId":"789"','"runId":"789","runId":"789"')),Buffer.from(s.replace('"runAttempt":1','"runAttempt":1e0')),Buffer.from(s.replace('"runId":"789"','"runId":["789"]')),Buffer.from(s.replace('"runId":"789"','"runId":"78 9"')),Buffer.concat([Buffer.from([255]),Buffer.from(s)]),Buffer.alloc(4097,65)]){
    const x=fixture();x.grantBytes=b;x.expectedDigest=hash(b);assert.throws(()=>compareSynthetic(x));
  }
});
