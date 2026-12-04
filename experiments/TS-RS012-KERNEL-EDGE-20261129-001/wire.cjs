'use strict';
// NONPRODUCT source-only codec. No provider, credentials, sockets, subprocess, or dispatch.
const assert=require('node:assert/strict');
const {LIMIT,observe}=require('./intent.cjs');
// One read statement; no join multiplication, ordered arrays, exact bytea hex.
// No claim of current server identity, read-only session, SQL execution, or server-side resource bounds.
const READ_SQL=`SELECT json_build_array(
 h.revision, encode(h.state_bytes,'hex'), h.state_sha256, h.events_sha256, h.last_event_hash,
 COALESCE((SELECT json_agg(json_build_array(e.revision,e.event_hash,e.previous_event_hash,encode(e.payload_bytes,'hex'),encode(e.event_line,'hex')) ORDER BY e.revision)
 FROM ts_rs012_edge_20261202_001.events e WHERE e.scope=h.scope),'[]'::json),
 COALESCE((SELECT json_agg(json_build_array(r.mutation_id,r.command_fingerprint,r.expected_revision,r.result_revision,r.event_hash,r.authority_fingerprint) ORDER BY r.result_revision)
 FROM ts_rs012_edge_20261202_001.receipts r WHERE r.scope=h.scope),'[]'::json))
 FROM ts_rs012_edge_20261202_001.head h WHERE h.scope='rs012-edge-repair-fixture';`;
function tuple(x,n){assert.ok(Array.isArray(x)&&x.length===n,'unexpected tuple shape');return x;}
// Grammar budget before JSON.parse/JSON.stringify: outer tuple, two history
// arrays and at most LIMIT.steps tuples in each. All permitted field strings
// contain only lowercase ASCII alphanumerics and hyphen (no escapes).
function preflight(line){
  let depth=0,arrays=0,inString=false;
  for(const c of line){
    if(c==='"'){inString=!inString;continue;}
    if(inString){assert.match(c,/^[a-z0-9-]$/,'wire string alphabet');continue;}
    if(c==='['){
      assert.ok(++depth<=3,'wire nesting limit');
      assert.ok(++arrays<=3+2*LIMIT.steps,'wire array count limit');
    }else if(c===']'){assert.ok(--depth>=0,'wire bracket balance');}
  }
  assert.ok(!inString&&depth===0,'wire lexical balance');
}
function decodeObservation(stdout){
  // Expected psql unaligned/tuples-only framing: exactly one ASCII JSON line + LF.
  // Positional arrays avoid object-key ordering/duplicate-key ambiguities.
  assert.ok(Buffer.isBuffer(stdout)&&stdout.length>1&&stdout.length<=LIMIT.row,'wire byte limit');
  const s=stdout.toString('ascii');
  assert.deepEqual(Buffer.from(s,'ascii'),stdout,'non-ASCII wire bytes');
  assert.ok(s.endsWith('\n')&&!s.slice(0,-1).includes('\n'),'one row with LF required');
  const line=s.slice(0,-1);
  assert.match(line,/^[\[\],":a-z0-9 \t-]+$/,'unexpected wire alphabet');
  preflight(line);
  const value=JSON.parse(line);
  // Only JSON.stringify-equivalent lexemes, apart from spaces/tabs outside strings.
  // Reject numeric alternatives, escapes, object literals, extra rows and trailing text.
  assert.equal(JSON.stringify(value),line.replace(/[ \t]/g,''),'noncanonical wire lexemes');
  const [revision,state,stateHash,eventsHash,lastHash,es,rs]=tuple(value,7);
  assert.ok(Number.isSafeInteger(revision)&&revision>=0&&revision<=LIMIT.steps);
  assert.ok(Array.isArray(es)&&Array.isArray(rs)&&es.length===revision&&rs.length===revision);
  const events=es.map(x=>{const [revision,hash,previous,payload,line]=tuple(x,5);return {revision,hash,previous,payload,line};});
  const receipts=rs.map(x=>{const [id,fingerprint,expected,revision,hash,authority]=tuple(x,6);return {id,fingerprint,expected,revision,hash,authority};});
  const raw=JSON.stringify({revision,state,stateHash,eventsHash,lastHash,events,receipts});
  // Full canonical replay, actual hex/byte/hash checks, exact expected receipt prefix.
  observe(raw);
  return raw;
}
module.exports={READ_SQL,decodeObservation};
