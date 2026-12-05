'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {checkDeadline}=require('./deadline-guard.cjs');
const w=()=>({notBeforeMs:1000,expiresMs:901000});
const c=()=>({pendingObservedMs:1000,approvedObservedMs:2000,earliestNowMs:3000,latestNowMs:3001});
test('bounded entire interval is source-only',()=>assert.deepEqual(checkDeadline(w(),c()),{status:'DEADLINE_PREDICATE_MATCH_ONLY',nativeDispatch:'NOT_ADMITTED',Product_effect:'NONE'}));
test('expiry is exclusive even when uncertainty straddles it',()=>{for(const n of [901000,901001,999999])assert.throws(()=>checkDeadline(w(),{...c(),latestNowMs:n}),/expired/);assert.equal(checkDeadline(w(),{...c(),latestNowMs:900999}).nativeDispatch,'NOT_ADMITTED');});
test('original A001 observed late approval minute and entry denied',()=>{
 const lo=Date.parse('2026-12-05T05:47:51Z'),hi=Date.parse('2026-12-05T06:02:51Z');
 // Synthetic negative reconstruction: pending=lo and approved=minute floor
 // are hypothetical inputs, not authenticated observation instants. Even
 // the most favorable displayed approval minute is after expiry.
 const late=Date.parse('2026-12-05T15:21:00Z'),entry=Date.parse('2026-12-05T15:21:18.650Z');
 assert.throws(()=>checkDeadline({notBeforeMs:lo,expiresMs:hi},{pendingObservedMs:lo,approvedObservedMs:late,earliestNowMs:entry,latestNowMs:entry}),/expired/);
});
test('invalid windows and chronology fail closed',()=>{for(const x of [{...w(),expiresMs:901001},{...w(),expiresMs:1000},{...w(),notBeforeMs:1001.5}])assert.throws(()=>checkDeadline(x,c()));for(const x of [{...c(),pendingObservedMs:999},{...c(),approvedObservedMs:1000},{...c(),approvedObservedMs:3001},{...c(),earliestNowMs:3002},{...c(),latestNowMs:NaN},{...c(),latestNowMs:'3001'}])assert.throws(()=>checkDeadline(w(),x));});
test('missing, extra, symbol and accessor fields denied without reading getter',()=>{for(const k of Object.keys(c())){const x=c();delete x[k];assert.throws(()=>checkDeadline(w(),x));}assert.throws(()=>checkDeadline(w(),{...c(),extra:0}));assert.throws(()=>checkDeadline(w(),{...c(),[Symbol()]:0}));const x=c();Object.defineProperty(x,'latestNowMs',{enumerable:true,get(){throw Error('getter invoked')}});assert.throws(()=>checkDeadline(w(),x),/plain field/);});
test('repeated synthetic match never consumes grant or authorizes execution',()=>{const x=checkDeadline(w(),c());assert.deepEqual(checkDeadline(w(),c()),x);assert.equal(x.nativeDispatch,'NOT_ADMITTED');});
