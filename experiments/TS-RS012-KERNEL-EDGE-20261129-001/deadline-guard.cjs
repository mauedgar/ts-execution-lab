'use strict';
// NONPRODUCT pure predicate. Trusted clock, subject, approval provenance,
// immutable external grant acquisition and atomic consumption are prerequisites
// outside this module. No IO, callback, effect or native dispatch capability.
const assert=require('node:assert/strict');
const MAX_WINDOW_MS=900_000;
function timestamp(n){assert.ok(Number.isSafeInteger(n)&&n>=0,'invalid timestamp');return n;}
function checkDeadline(window,clock){
  assert.ok(window&&Object.getPrototypeOf(window)===Object.prototype,'plain window');
  assert.ok(clock&&Object.getPrototypeOf(clock)===Object.prototype,'plain clock');
  function fields(o,names){
    assert.equal(Reflect.ownKeys(o).length,names.length,'key count');
    return names.map(k=>{const d=Object.getOwnPropertyDescriptor(o,k);assert.ok(d&&Object.hasOwn(d,'value')&&d.enumerable,'plain field');return d.value;});
  }
  const [lo,hi]=fields(window,['notBeforeMs','expiresMs']).map(timestamp);
  const [pending,approved,earliest,latest]=fields(clock,['pendingObservedMs','approvedObservedMs','earliestNowMs','latestNowMs']).map(timestamp);
  assert.ok(lo<hi&&hi-lo<=MAX_WINDOW_MS,'invalid grant window');
  // Entire possible approval/entry interval must lie strictly before expiry.
  // Uncertain current time is represented by bounds, not a guessed instant.
  assert.ok(lo<=pending&&pending<approved&&approved<=earliest&&earliest<=latest&&latest<hi,'expired or unproven admission interval');
  return Object.freeze({status:'DEADLINE_PREDICATE_MATCH_ONLY',nativeDispatch:'NOT_ADMITTED',Product_effect:'NONE'});
}
module.exports={checkDeadline};
