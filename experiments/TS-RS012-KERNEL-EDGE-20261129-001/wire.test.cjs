'use strict';
const {test,mock}=require('node:test');
const assert=require('node:assert/strict');
const {CLOCK,LIMIT,expectedRow,ledger,lookup}=require('./intent.cjs');
const {READ_SQL,decodeObservation}=require('./wire.cjs');
function fixed(fn){mock.timers.enable({apis:['Date'],now:Date.parse(CLOCK)});try{return fn();}finally{mock.timers.reset();}}
function tuple(n){const x=expectedRow(n);return [x.revision,x.state,x.stateHash,x.eventsHash,x.lastHash,x.events.map(e=>[e.revision,e.hash,e.previous,e.payload,e.line]),x.receipts.map(r=>[r.id,r.fingerprint,r.expected,r.revision,r.hash,r.authority])];}
const bytes=x=>Buffer.from(JSON.stringify(x)+'\n');
test('all 19 exact expected prefixes decode without reserializing canonical bytea',()=>fixed(()=>{
  for(let i=0;i<=18;i++){const x=tuple(i),raw=decodeObservation(bytes(x));assert.equal(raw,JSON.stringify(expectedRow(i)));assert.equal(lookup(raw,ledger()[0]),i?'MATCH':'ABSENT');}
  // PostgreSQL json_build_array commonly inserts spaces after separators.
  assert.equal(decodeObservation(Buffer.from(JSON.stringify(tuple(1)).replace(/,/g,', ')+'\n')),JSON.stringify(expectedRow(1)));
}));
test('wire rejects framing, alphabet, lexical and size ambiguity',()=>fixed(()=>{
  const x=bytes(tuple(0)),s=x.toString();
  for(const b of [Buffer.alloc(0),x.subarray(0,-1),Buffer.concat([x,x]),Buffer.from(s.replace(/\n$/,'\r\n')),Buffer.concat([Buffer.from([0xef,0xbb,0xbf]),x]),Buffer.concat([Buffer.from([0xff]),x]),Buffer.from(s.replace(/^\[0,/,'[0e0,')),Buffer.from(s.replace(/^\[0,/,'[-0,')),Buffer.from(s.replace(/^\[0,/,'[0.0,')),Buffer.from(s.replace(/^\[0,/,'["0",')),Buffer.from('{}\n'),Buffer.alloc(LIMIT.row+1,65)])assert.throws(()=>decodeObservation(b));
}));
test('wire rejects missing, reordered, malformed or substituted history',()=>fixed(()=>{
  for(const edit of [x=>x.pop(),x=>x[5].reverse(),x=>x[6].reverse(),x=>x[5][0][4]='ff',x=>x[6][0][0]='fixture-999',x=>x[6][0][1]='0'.repeat(64),x=>x[5][0].push('0'),x=>x[1]+='0',x=>x[0]=41]){const x=tuple(2);edit(x);assert.throws(()=>decodeObservation(bytes(x)));}
}));
test('read query is fixed, ordered and only a source string',()=>{
  assert.match(READ_SQL,/^SELECT json_build_array/);assert.equal((READ_SQL.match(/;/g)||[]).length,1);assert.match(READ_SQL,/ORDER BY e\.revision/);assert.match(READ_SQL,/ORDER BY r\.result_revision/);assert.match(READ_SQL,/WHERE h\.scope='rs012-edge-repair-fixture';$/);assert.doesNotMatch(READ_SQL,/\b(?:INSERT|UPDATE|DELETE|CREATE|DROP|COPY|CALL)\b/i);
});
