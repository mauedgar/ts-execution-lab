'use strict';
const {execFile}=require('node:child_process');
const {promisify}=require('node:util');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {sha}=require('./fixture.cjs');
const exec=promisify(execFile);
const scope='rs012-edge-fixture';
const namespace='ts_rs012_edge_20261129_001';
const attempt='TS-RS012-KERNEL-EDGE-20261129-001-A001';
const hex=b=>"decode('"+Buffer.from(b).toString('hex')+"','hex')";
const txt=s=>"convert_from("+hex(Buffer.from(s,'utf8'))+",'UTF8')";
const rev=n=>{assert.ok(Number.isSafeInteger(n)&&n>=0);return String(n);};
const guard="DO $$ BEGIN IF current_database() <> 'rs012_edge_fixture' OR current_user <> 'rs012_fixture' OR current_setting('server_version_num') <> '160015' OR inet_server_addr() IS DISTINCT FROM '127.0.0.1'::inet OR shobj_description((SELECT oid FROM pg_database WHERE datname=current_database()),'pg_database') IS DISTINCT FROM '"+attempt+"' THEN RAISE EXCEPTION 'DISPOSABLE_TARGET_NOT_ADMITTED'; END IF; END $$;";
async function sql(query,{write=false}={}){
  // Source-only candidate: no executable native admission exists yet.
  assert.fail('UNBOUND_NO_DISPATCH: freeze a separately admitted native successor');
  assert.equal(process.env.RS012_NATIVE_ADMISSION,attempt);
  assert.ok(process.env.RS012_FIXTURE_PASSWORD,'fixture-only password required');
  // Fixed loopback endpoint; no ambient libpq configuration, secrets, or shell.
  const env={PATH:process.env.PATH,LANG:'C.UTF-8',PGPASSWORD:process.env.RS012_FIXTURE_PASSWORD,PGCONNECT_TIMEOUT:'5'};
  const wrapped='BEGIN '+(write?'':'READ ONLY')+'; SET LOCAL statement_timeout=5000; SET LOCAL lock_timeout=3000; '+guard+' '+query+' COMMIT;';
  try {
    const {stdout}=await exec('psql',['-X','-q','-A','-t','-w','-v','ON_ERROR_STOP=1','-h','127.0.0.1','-p','55492','-U','rs012_fixture','-d','rs012_edge_fixture','-c',wrapped],{env,timeout:15000,maxBuffer:2*1024*1024});
    return stdout.trim();
  } catch (_) {
    // May have committed before response failure. Never retry. No stderr/credentials emitted.
    throw new Error(write?'UNKNOWN_OR_BLOCKED_WRITE_RECONCILE_ORIGINAL':'READ_FAILED');
  }
}
async function initialize(snap){
  assert.equal(snap.revision,0);
  const ddl=fs.readFileSync(path.join(__dirname,'schema.sql'),'utf8');
  await sql(ddl+" INSERT INTO "+namespace+".head VALUES ("+txt(scope)+",0,"+hex(snap.state)+","+txt(snap.stateHash)+","+txt(snap.eventsHash)+",NULL);",{write:true});
}
async function observe(){
  const q="SELECT json_build_object('revision',h.revision,'state',encode(h.state_bytes,'hex'),'stateHash',h.state_sha256,'eventsHash',h.events_sha256,'lastHash',h.last_event_hash,'events',COALESCE((SELECT json_agg(json_build_object('revision',e.revision,'hash',e.event_hash,'previous',e.previous_event_hash,'payload',encode(e.payload_bytes,'hex'),'line',encode(e.event_line,'hex')) ORDER BY e.revision) FROM "+namespace+".events e WHERE e.scope=h.scope),'[]'::json),'receipts',COALESCE((SELECT json_agg(json_build_object('id',r.mutation_id,'fingerprint',r.command_fingerprint,'expected',r.expected_revision,'revision',r.result_revision,'hash',r.event_hash,'authority',r.authority_fingerprint) ORDER BY r.result_revision) FROM "+namespace+".receipts r WHERE r.scope=h.scope),'[]'::json)) FROM "+namespace+".head h WHERE h.scope="+txt(scope)+";";
  const row=JSON.parse(await sql(q));
  const bytes=Buffer.from(row.state,'hex'), lines=row.events.map(e=>Buffer.from(e.line,'hex'));
  assert.equal(row.events.length,row.revision);
  assert.equal(row.receipts.length,row.revision);
  let previous=null;
  for(let i=0;i<row.events.length;i++){
    const e=row.events[i], receipt=row.receipts[i], parsed=JSON.parse(lines[i]);
    const {hash,...payload}=parsed;
    assert.equal(e.revision,i+1);assert.equal(e.hash,hash);assert.equal(e.previous,previous);
    assert.equal(payload.previous_hash,previous);
    const compact=Buffer.from(JSON.stringify(payload));
    assert.equal(e.payload,compact.toString('hex'));assert.equal(sha(compact),hash);
    assert.deepEqual(lines[i],Buffer.from(JSON.stringify(parsed)+'\n'));
    assert.equal(receipt.revision,i+1);assert.equal(receipt.expected,i);
    assert.equal(receipt.hash,hash);assert.equal(receipt.authority,syntheticAuthority);
    previous=hash;
  }
  assert.equal(row.lastHash,previous);
  const snap={revision:row.revision,state:bytes,events:Buffer.concat(lines),stateHash:row.stateHash,eventsHash:row.eventsHash,lastHash:row.lastHash};
  assert.equal(sha(snap.state),snap.stateHash);assert.equal(sha(snap.events),snap.eventsHash);
  return {snap,receipts:row.receipts};
}
const syntheticAuthority=sha('SYNTHETIC_FIXTURE_ONLY_NOT_EFFECTIVE_AUTHORITY');
async function commit(before,after,mutationId,fixture){
  assert.match(mutationId,/^fixture-[0-9]+$/);
  assert.equal(after.revision,before.revision+1);
  assert.deepEqual(after.events.subarray(0,before.events.length),before.events);
  const line=after.events.subarray(before.events.length);
  const {hash,...payload}=JSON.parse(line);
  const compact=Buffer.from(JSON.stringify(payload));
  assert.equal(sha(compact),hash);assert.equal(hash,after.lastHash);
  assert.equal(payload.previous_hash,before.lastHash);assert.equal(payload.sequence,after.revision);
  const fingerprint=sha(JSON.stringify({fixture,expected:before.revision,state:before.stateHash,events:before.eventsHash}));
  // Single statement: CAS winner, event and receipt; a loser has no effect.
  // Existing mutation id is not replayed. Unique collision aborts the transaction.
  const q="WITH winner AS (UPDATE "+namespace+".head SET revision="+rev(after.revision)+", state_bytes="+hex(after.state)+", state_sha256="+txt(after.stateHash)+", events_sha256="+txt(after.eventsHash)+", last_event_hash="+txt(hash)+" WHERE scope="+txt(scope)+" AND revision="+rev(before.revision)+" AND state_sha256="+txt(before.stateHash)+" AND events_sha256="+txt(before.eventsHash)+" AND last_event_hash IS NOT DISTINCT FROM "+(before.lastHash===null?'NULL':txt(before.lastHash))+" AND NOT EXISTS(SELECT 1 FROM "+namespace+".receipts WHERE scope="+txt(scope)+" AND mutation_id="+txt(mutationId)+") RETURNING scope,revision), event AS (INSERT INTO "+namespace+".events SELECT scope,revision,"+txt(hash)+","+(before.lastHash===null?'NULL':txt(before.lastHash))+","+hex(compact)+","+hex(line)+" FROM winner RETURNING scope,revision,event_hash), receipt AS (INSERT INTO "+namespace+".receipts SELECT scope,"+txt(mutationId)+","+txt(fingerprint)+","+rev(before.revision)+",revision,event_hash,"+txt(syntheticAuthority)+" FROM event RETURNING mutation_id) SELECT count(*) FROM receipt;";
  const count=await sql(q,{write:true});
  assert.ok(count==='0'||count==='1');
  return {count:Number(count),fingerprint};
}
module.exports={initialize,observe,commit};
