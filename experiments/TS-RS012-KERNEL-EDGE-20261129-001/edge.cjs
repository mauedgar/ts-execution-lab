'use strict';
// NONPRODUCT source compiler only. No provider, credentials, socket or subprocess.
const assert=require('node:assert/strict');
const {LIMIT,ATTEMPT,proposal}=require('./intent.cjs');
const ns='ts_rs012_edge_20261202_001',scope='rs012-edge-repair-fixture';
const hex=s=>{assert.equal(typeof s,'string');assert.match(s,/^(?:[a-f0-9]{2})*$/);return "decode('"+s+"','hex')";};
const txt=s=>"convert_from("+hex(Buffer.from(s,'utf8').toString('hex'))+",'UTF8')";
const rev=n=>{assert.ok(Number.isSafeInteger(n)&&n>=0&&n<=LIMIT.steps);return String(n);};
const nullable=s=>s===null?'NULL':txt(s);
function compileCommit(raw,record){
  const r=proposal(raw,record),b=r.before,a=r.after,v=r.receipt;
  const q="WITH winner AS (UPDATE "+ns+".head SET revision="+rev(a.revision)+", state_bytes="+hex(a.state)+", state_sha256="+txt(a.stateHash)+", events_sha256="+txt(a.eventsHash)+", last_event_hash="+txt(a.lastHash)+" WHERE scope="+txt(scope)+" AND revision="+rev(b.revision)+" AND state_sha256="+txt(b.stateHash)+" AND events_sha256="+txt(b.eventsHash)+" AND last_event_hash IS NOT DISTINCT FROM "+nullable(b.lastHash)+" AND NOT EXISTS(SELECT 1 FROM "+ns+".receipts WHERE scope="+txt(scope)+" AND mutation_id="+txt(v.id)+") RETURNING scope,revision), event AS (INSERT INTO "+ns+".events(scope,revision,event_hash,previous_event_hash,payload_bytes,event_line) SELECT scope,revision,"+txt(v.hash)+","+nullable(b.lastHash)+","+hex(r.payload)+","+hex(r.line)+" FROM winner RETURNING scope,revision,event_hash), receipt AS (INSERT INTO "+ns+".receipts(scope,mutation_id,command_fingerprint,expected_revision,result_revision,event_hash,authority_fingerprint) SELECT scope,"+txt(v.id)+","+txt(v.fingerprint)+","+rev(b.revision)+",revision,event_hash,"+txt(v.authority)+" FROM event RETURNING mutation_id) SELECT count(*) FROM receipt;";
  assert.ok(Buffer.byteLength(q)<=LIMIT.query);return q;
}
function nativeDispatch(){assert.fail('UNBOUND_NO_DISPATCH: F03/F04 qualified native runner, admission and durable journal required');}
module.exports={ATTEMPT,compileCommit,nativeDispatch};
