'use strict';
const assert=require('node:assert/strict');
const {isDeepStrictEqual,TextDecoder}=require('node:util');
const {sha,fixtures,prepare,initial,scratch,load}=require('./fixture.cjs');
const LIMIT=Object.freeze({state:32768,events:65536,row:524288,intent:262144,query:110000,steps:40});
const ATTEMPT='TS-RS012-KERNEL-EDGE-REPAIR-20261202-001-A001';
const CLOCK='2026-11-29T00:00:00.000Z';
const AUTH=sha('SYNTHETIC_FIXTURE_ONLY_NOT_EFFECTIVE_AUTHORITY');
const decoder=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
function keys(x,k){assert.ok(x&&typeof x==='object'&&!Array.isArray(x));assert.deepEqual(Object.keys(x).sort(),[...k].sort());}
function rev(n){assert.ok(Number.isSafeInteger(n)&&n>=0&&n<=LIMIT.steps);return n;}
function hash(x){assert.equal(typeof x,'string');assert.match(x,/^[0-9a-f]{64}$/);}
function utf8(b,max){assert.ok(Buffer.isBuffer(b)&&b.length<=max);const s=decoder.decode(b);assert.deepEqual(Buffer.from(s,'utf8'),b);return s;}
function unhex(s,max){assert.equal(typeof s,'string');assert.ok(s.length<=2*max&&/^(?:[0-9a-f]{2})*$/.test(s));const b=Buffer.from(s,'hex');assert.equal(b.toString('hex'),s);return b;}
function parse(s,max){assert.equal(typeof s,'string');assert.ok(Buffer.byteLength(s)<=max);const v=JSON.parse(s);assert.equal(JSON.stringify(v),s,'require canonical compact JSON');return v;}
function encode(s){
  keys(s,['revision','state','events','stateHash','eventsHash','lastHash']);
  rev(s.revision);hash(s.stateHash);hash(s.eventsHash);if(s.lastHash!==null)hash(s.lastHash);
  utf8(s.state,LIMIT.state);utf8(s.events,LIMIT.events);
  assert.equal(sha(s.state),s.stateHash);assert.equal(sha(s.events),s.eventsHash);
  scratch(store=>load(store,s)); // canonical full replay
  return {...s,state:s.state.toString('hex'),events:s.events.toString('hex')};
}
function decode(x){keys(x,['revision','state','events','stateHash','eventsHash','lastHash']);const s={...x,state:unhex(x.state,LIMIT.state),events:unhex(x.events,LIMIT.events)};assert.deepEqual(encode(s),x);return s;}
function fixed(){assert.equal(new Date().toISOString(),CLOCK);}
function build(before,index){
  fixed();assert.ok(Number.isInteger(index)&&index>=0&&index<fixtures.length);
  const f=fixtures[index];assert.equal(f[3],undefined);
  const pre=encode(before),step=prepare(before,f,before.revision);
  assert.ok(step.outcome.result);const post=encode(step.snap);
  assert.equal(post.revision,pre.revision+1);assert.ok(post.events.startsWith(pre.events));
  const line=post.events.slice(pre.events.length),event=JSON.parse(utf8(unhex(line,LIMIT.events),LIMIT.events)),{hash:eventHash,...payload}=event;
  assert.equal(eventHash,post.lastHash);assert.equal(payload.sequence,post.revision);assert.equal(payload.previous_hash,pre.lastHash);
  const command={attempt:ATTEMPT,index,id:'fixture-'+index,clock:CLOCK,fixture:f,expected:pre.revision,beforeState:pre.stateHash,beforeEvents:pre.eventsHash,beforeLast:pre.lastHash,afterState:post.stateHash,afterEvents:post.eventsHash,eventHash};
  const receipt={id:command.id,fingerprint:sha(JSON.stringify(command)),expected:pre.revision,revision:post.revision,hash:eventHash,authority:AUTH};
  const record=JSON.stringify({command,before:pre,after:post,line,payload:Buffer.from(JSON.stringify(payload)).toString('hex'),receipt});
  assert.ok(Buffer.byteLength(record)<=LIMIT.intent);return record;
}
function validate(record){
  const r=parse(record,LIMIT.intent);keys(r,['command','before','after','line','payload','receipt']);
  assert.equal(record,build(decode(r.before),r.command.index),'intent mismatch');
  assert.equal(ledger()[r.before.revision],record,'intent outside frozen expected sequence');return r;
}
// Immutable fixture-specific expected history, never derived from an observed receipt.
// Built once from frozen commands and canonical JS at the exact fixed clock.
let cache;
function ledger(){
  fixed();
  if(cache)return cache;
  let snap=initial();const list=[];
  for(let i=0;i<fixtures.length;i++){
    const step=prepare(snap,fixtures[i],snap.revision);
    if(step.outcome.error){assert.deepEqual(step.snap,snap);continue;}
    const rec=build(snap,i);list.push(rec);snap=decode(JSON.parse(rec).after);
  }
  cache=Object.freeze(list);return cache;
}
function expectedRow(n){
  rev(n);const list=ledger();assert.ok(n<=list.length);
  const rs=list.slice(0,n).map(JSON.parse);const s=n===0?encode(initial()):rs.at(-1).after;
  return {revision:n,state:s.state,stateHash:s.stateHash,eventsHash:s.eventsHash,lastHash:s.lastHash,events:rs.map(r=>({revision:r.receipt.revision,hash:r.receipt.hash,previous:r.before.lastHash,payload:r.payload,line:r.line})),receipts:rs.map(r=>r.receipt)};
}
function observe(raw){
  fixed();const row=parse(raw,LIMIT.row);
  keys(row,['revision','state','stateHash','eventsHash','lastHash','events','receipts']);rev(row.revision);
  assert.ok(Array.isArray(row.events)&&Array.isArray(row.receipts));
  assert.equal(row.events.length,row.revision);assert.equal(row.receipts.length,row.revision);
  let previous=null;
  const lines=row.events.map((e,i)=>{
    keys(e,['revision','hash','previous','payload','line']);assert.equal(e.revision,i+1);assert.equal(e.previous,previous);
    const line=unhex(e.line,LIMIT.events),event=JSON.parse(utf8(line,LIMIT.events)),{hash:h,...payload}=event;
    hash(h);assert.equal(e.hash,h);assert.equal(payload.previous_hash,previous);assert.equal(payload.sequence,i+1);
    const compact=Buffer.from(JSON.stringify(payload));assert.equal(e.payload,compact.toString('hex'));assert.equal(sha(compact),h);
    assert.deepEqual(line,Buffer.from(JSON.stringify(event)+'\n'));previous=h;return line;
  });
  assert.equal(previous,row.lastHash);
  const s={revision:row.revision,state:unhex(row.state,LIMIT.state),events:Buffer.concat(lines),stateHash:row.stateHash,eventsHash:row.eventsHash,lastHash:row.lastHash};
  encode(s); // canonical replay before accepting observed data
  assert.deepEqual(row,expectedRow(row.revision),'exact expected command and receipt history mismatch');
  return {snap:s,receipts:row.receipts};
}
function lookup(raw,record){
  try{
    const r=validate(record),row=parse(raw,LIMIT.row);
    // A conflict is diagnostic only; no effect is accepted until full observation.
    if(Array.isArray(row.receipts)){const same=row.receipts.filter(x=>x&&x.id===r.receipt.id);if(same.length&&(same.length!==1||!isDeepStrictEqual(same[0],r.receipt)))return 'CONFLICT';}
    return observe(raw).receipts.some(x=>x.id===r.receipt.id)?'MATCH':'ABSENT';
  }catch{return 'UNKNOWN';}
}
function proposal(raw,record){
  const r=validate(record),seen=observe(raw);assert.deepEqual(encode(seen.snap),r.before);
  assert.equal(ledger()[r.before.revision],record,'record not the next frozen fixture command');
  assert.equal(lookup(raw,record),'ABSENT');return r;
}
function disposition(reply,raw,record){
  const seen=lookup(raw,record);
  if(reply==='1'&&seen==='MATCH')return {status:'CONFIRMED',seen,stop:false};
  if(reply==='0'&&seen==='ABSENT')return {status:'NONE_OBSERVED_STOP',seen,stop:true};
  return {status:'UNKNOWN_STOP',seen,stop:true};
}
module.exports={LIMIT,ATTEMPT,CLOCK,AUTH,encode,decode,build,validate,ledger,expectedRow,observe,lookup,proposal,disposition};
