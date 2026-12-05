// TS-EXB/1: deterministic ingress framing over unchanged MAT-XFORM v1.
// No Product authority, extraction or payload execution.
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
export const LIMITS=Object.freeze({grant:32768,carrier:65536,header:128,outer:98432});
export const sha=b=>createHash('sha256').update(b).digest('hex');
const require=(ok,reason)=>{if(!ok)throw Error(reason)};
const id=s=>typeof s==='string'&&/^[A-Za-z0-9_-]{1,96}$/.test(s);
const hex=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
const canon=v=>v===null||typeof v!=='object'?JSON.stringify(v):Array.isArray(v)?'['+v.map(canon).join(',')+']':'{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canon(v[k])).join(',')+'}';
function canonicalObject(b){const s=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(b);const v=JSON.parse(s);require(v&&typeof v==='object'&&!Array.isArray(v)&&canon(v)===s,'INNER_NONCANONICAL');return v}
function inner(grant,carrier,attempt,grantHash){
 require(id(attempt)&&Buffer.isBuffer(grant)&&Buffer.isBuffer(carrier),'FRAME_ARGUMENTS');
 require(grant.length>0&&grant.length<=LIMITS.grant&&carrier.length>0&&carrier.length<=LIMITS.carrier,'INNER_SIZE');
 require(hex(grantHash)&&sha(grant)===grantHash,'GRANT_PIN');
 const g=canonicalObject(grant),r=canonicalObject(carrier);
 require(g.schema==='ts-ee/mat-xform-station-grant/v1'&&g.attempt===attempt&&r.contract_version==='ts-mat-xform-request/v1','INNER_IDENTITY');
 require(id(g.request_id)&&id(g.batch_id)&&g.request_id===r.request_id&&g.batch_id===r.batch_id,'INNER_REQUEST_IDENTITY');
 require(g.carrier_bytes===carrier.length&&g.carrier_sha256===sha(carrier),'CARRIER_PIN');
 // Full grant schema, artifact allowlist, namespace and output verification stay in the existing guard.
 return {grant,carrier,g,r};
}
export function pack(grant,carrier,attempt,grantHash){
 inner(grant,carrier,attempt,grantHash);
 const header=Buffer.from(`TS-EXB/1\n${attempt}\n${grant.length}\n${carrier.length}\n`,'ascii');
 const outer=Buffer.concat([header,grant,carrier]);
 require(header.length<=LIMITS.header&&outer.length<=LIMITS.outer,'OUTER_SIZE');
 return outer;
}
export function unpack(outer,{attempt,bytes,outerHash,grantHash}){
 require(id(attempt)&&hex(outerHash)&&hex(grantHash)&&Number.isSafeInteger(bytes)&&bytes>0&&bytes<=LIMITS.outer,'OUTER_PINS');
 require(Buffer.isBuffer(outer)&&outer.length===bytes&&sha(outer)===outerHash,'OUTER_PIN');
 let end=-1;
 for(let i=0;i<4;i++){end=outer.indexOf(10,end+1);require(end>=0&&end<LIMITS.header,'HEADER_FRAMING')}
 const h=outer.subarray(0,end+1);require(h.every(b=>b<128),'HEADER_ASCII');
 const match=/^TS-EXB\/1\n([A-Za-z0-9_-]{1,96})\n([1-9][0-9]{0,4})\n([1-9][0-9]{0,4})\n$/.exec(h.toString('ascii'));
 require(match&&match[0].length===h.length&&match[1]===attempt,'HEADER_IDENTITY');
 const gn=Number(match[2]),rn=Number(match[3]);
 require(gn<=LIMITS.grant&&rn<=LIMITS.carrier&&end+1+gn+rn===outer.length,'FRAME_LENGTHS');
 return inner(outer.subarray(end+1,end+1+gn),outer.subarray(end+1+gn),attempt,grantHash);
}
function absent(p){try{fs.lstatSync(p);return false}catch(e){if(e.code==='ENOENT')return true;throw e}}
export function readBounded(p,max){
 const s=fs.lstatSync(p);require(s.isFile()&&!s.isSymbolicLink()&&s.size<=max,'UNSAFE_OR_LARGE_FILE');
 const fd=fs.openSync(p,'r');try{const n=fs.fstatSync(fd).size;require(n<=max,'BYTE_LIMIT');const b=Buffer.alloc(n);let i=0;while(i<n){const r=fs.readSync(fd,b,i,n-i,null);require(r>0,'SHORT_READ');i+=r}require(fs.readSync(fd,Buffer.alloc(1),0,1,null)===0,'FILE_GREW');return b}finally{fs.closeSync(fd)}
}
function writeNew(p,b){const fd=fs.openSync(p,'wx');try{fs.writeFileSync(fd,b);fs.fsyncSync(fd)}finally{fs.closeSync(fd)}}
// This mechanical operation is called only by a pinned Windows entry with an exclusive reservation and checked ACL/path chain.
// A pre-existing intent is never replayed. A partial write is UNKNOWN and retained, not cleaned up.
export function ingress(inbox,pins){
 const terminal={schema:'ts-ee/exb-ingress-terminal/v1',attempt:pins.attempt,Product_effect:'NONE'};
 let intentStarted=false;
 try{
  require(id(pins.attempt)&&path.isAbsolute(inbox),'INGRESS_ARGUMENTS');
  const st=fs.lstatSync(inbox);require(st.isDirectory()&&!st.isSymbolicLink(),'INBOX_TYPE');
  const base=path.join(inbox,pins.attempt),input=base+'.exb.txt',intent=base+'.exb.intent.json',gp=base+'.grant.json',cp=base+'.txt';
  const parsed=unpack(readBounded(input,LIMITS.outer),pins);
  // External reservation pins must agree with the inner grant before any write.
  require(typeof pins.root==='string'&&path.isAbsolute(pins.root)&&hex(pins.manifestHash)&&hex(pins.nodeHash)&&hex(pins.rootAclHash),'STATION_PINS');
  require(parsed.g.station_root===pins.root&&parsed.g.manifest_sha256===pins.manifestHash&&parsed.g.node_sha256===pins.nodeHash&&parsed.g.root_acl_sha256===pins.rootAclHash,'STATION_GRANT_BINDING');
  require([intent,gp,cp].every(absent),'INGRESS_OCCUPIED');
  // Conservative before the first create: an open/write failure may have made a file.
  intentStarted=true;
  const intentBytes=Buffer.from(canon({schema:'ts-ee/exb-ingress-intent/v1',attempt:pins.attempt,outer_sha256:pins.outerHash,grant_sha256:pins.grantHash,carrier_sha256:sha(parsed.carrier)}));
  writeNew(intent,intentBytes);
  writeNew(gp,parsed.grant);writeNew(cp,parsed.carrier);
  require(readBounded(intent,2048).equals(intentBytes)&&readBounded(gp,LIMITS.grant).equals(parsed.grant)&&readBounded(cp,LIMITS.carrier).equals(parsed.carrier)&&sha(readBounded(input,LIMITS.outer))===pins.outerHash,'INGRESS_POSTPIN');
  return {...terminal,status:'INGRESS_CONFIRMED',effect:'CONFIRMED',outer_sha256:pins.outerHash,grant_sha256:pins.grantHash,carrier_sha256:sha(parsed.carrier),Product_effect:'NONE'};
 }catch(e){return {...terminal,status:intentStarted?'INGRESS_UNKNOWN':'BLOCKED_PRECONDITION',effect:intentStarted?'UNKNOWN':'NONE',attempt:pins.attempt,reason:String(e.message).slice(0,160),Product_effect:'NONE'}}
}
if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href){
 try{
  const [mode,...args]=process.argv.slice(2);
  if(mode==='pack'&&args.length===5){const [attempt,gp,cp,grantHash,target]=args;const b=pack(readBounded(gp,LIMITS.grant),readBounded(cp,LIMITS.carrier),attempt,grantHash);writeNew(target,b);console.log(JSON.stringify({attempt,bytes:b.length,sha256:sha(b),grant_sha256:grantHash}));}
  else if(mode==='ingress'&&args.length===9){const [inbox,attempt,bytes,outerHash,grantHash,root,manifestHash,nodeHash,rootAclHash]=args;const result=ingress(inbox,{attempt,bytes:Number(bytes),outerHash,grantHash,root,manifestHash,nodeHash,rootAclHash});console.log(JSON.stringify(result));process.exitCode=result.effect==='CONFIRMED'?0:1;}
  else throw Error('ARGUMENTS');
 }catch(e){console.log(JSON.stringify({status:'UNAVAILABLE',effect:'UNKNOWN',reason:String(e.message).slice(0,160),Product_effect:'NONE'}));process.exitCode=2;}
}
