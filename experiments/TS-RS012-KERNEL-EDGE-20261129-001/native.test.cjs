'use strict';
const {test,mock}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {kernel,capture,load,fixtures,apply,prepare,initial}=require('./fixture.cjs');
const {initialize,observe,commit}=require('./edge.cjs');
test('one fresh disposable PG16 fixture, never replay',async()=>{
  mock.timers.enable({apis:['Date'],now:Date.parse('2026-11-29T00:00:00.000Z')});
  const home=fs.mkdtempSync(path.join(os.tmpdir(),'rs012-reference-'));
  try{
    const oracle=new kernel.FilesystemStateStore(home);
    oracle.initialize();
    await initialize(initial());
    let row=await observe();
    assert.deepEqual(row.snap,capture(oracle));
    const cases=[];let staleChecked=false;
    for(let i=0;i<fixtures.length;i++){
      const fixture=fixtures[i], before=row;
      const expected=apply(oracle,fixture,before.snap.revision);
      const proposed=prepare(before.snap,fixture,before.snap.revision);
      assert.deepEqual(proposed.outcome,expected);
      assert.deepEqual(proposed.snap,capture(oracle));
      assert.equal(proposed.render,kernel.render(oracle));
      if(expected.error){
        assert.deepEqual(await observe(),before);
      }else{
        const id='fixture-'+i;
        const receipt=await commit(before.snap,proposed.snap,id,fixture);
        assert.equal(receipt.count,1);
        row=await observe();
        assert.deepEqual(row.snap,capture(oracle));
        assert.equal(row.receipts.at(-1).id,id);
        assert.equal(row.receipts.at(-1).fingerprint,receipt.fingerprint);
        // Different mutation ID and same predecessor: distinct stale CAS, not a retry.
        if(!staleChecked){
          const staleFixture=['K02','create',['Milestone','stale-ms',{title:'stale'},[]]];
          const stale=prepare(before.snap,staleFixture,before.snap.revision);
          assert.equal((await commit(before.snap,stale.snap,'fixture-999',staleFixture)).count,0);
          assert.deepEqual(await observe(),row);
          staleChecked=true;
        }
      }
      cases.push({index:i,vector:fixture[0],error:expected.error??null,revision:row.snap.revision});
    }
    assert.ok(staleChecked);
    assert.deepEqual((await observe()).snap,capture(oracle));
    console.log(JSON.stringify({attempt:'TS-RS012-KERNEL-EDGE-20261129-001-A001',classification:'BOUNDED_NATIVE_PERSISTENCE_EDGE',cases,staleCAS:'PASS_SEQUENTIAL_ONLY',K03:'PASS_TRACE_BYTES',K11:'PASS_RENDER_COMPARISON',K10:'RECEIPT_LOOKUP_ONLY',K04:'NOT_RUN_POWER_CUT',K05:'NOT_RUN_ORPHAN_RECOVERY',K09:'BLOCKED_PRODUCT_AUTHORITY',K12:'BLOCKED_PHYSICAL',K13:'BLOCKED_PHYSICAL',directSyncConsumer:'NOT_SUPPORTED',finalRevision:row.snap.revision,stateHash:row.snap.stateHash,eventsHash:row.snap.eventsHash,Product_effect:'NONE'}));
  }finally{mock.timers.reset();fs.rmSync(home,{recursive:true,force:true});}
});
