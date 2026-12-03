'use strict';
const {test,mock}=require('node:test');
const assert=require('node:assert/strict');
const {kernel,capture,scratch,fixtures,apply,prepare,initial}=require('./fixture.cjs');
test('exact canonical fixture and reconstructed bytes; no PG claim',()=>{
  mock.timers.enable({apis:['Date'],now:Date.parse('2026-11-29T00:00:00.000Z')});
  try {
    scratch(oracle=>{
      oracle.initialize();
      let candidate=initial(), failures=0, successes=0;
      for(const fixture of fixtures){
        const before=capture(oracle);
        const expected=apply(oracle,fixture,before.revision);
        const compared=prepare(candidate,fixture,before.revision);
        assert.deepEqual(compared.outcome,expected);
        assert.deepEqual(compared.snap,capture(oracle));
        assert.equal(compared.render,kernel.render(oracle));
        candidate=compared.snap;
        if(expected.error)failures++;else successes++;
      }
      assert.equal(candidate.revision,successes);
      assert.ok(failures>0);
      assert.equal(successes+failures,fixtures.length);
      console.log(JSON.stringify({classification:'SOURCE_ONLY_CANONICAL_ROUNDTRIP',successes,failures,finalRevision:candidate.revision,stateHash:candidate.stateHash,eventsHash:candidate.eventsHash,Product_effect:'NONE'}));
    });
  } finally {mock.timers.reset();}
});
test('async read cannot satisfy direct synchronous consumer',()=>{
  const incompatible={read:async()=>({state:{revision:0}})};
  assert.throws(()=>kernel.render(incompatible),TypeError);
});
