import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {pack,unpack,ingress,sha,LIMITS} from './frame.mjs';
const canon=v=>v===null||typeof v!=='object'?JSON.stringify(v):Array.isArray(v)?'['+v.map(canon).join(',')+']':'{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canon(v[k])).join(',')+'}';
const b=v=>Buffer.from(canon(v));
const attempt='TS-EXB-SYNTHETIC-A001';
const station={root:path.resolve(os.tmpdir(),'synthetic-station'),manifestHash:'1'.repeat(64),nodeHash:'2'.repeat(64),rootAclHash:'3'.repeat(64)};
function fixture(text='á 漢字 🙂 e\u0301\r\nno final newline'){
 const r={contract_version:'ts-mat-xform-request/v1',request_id:'r1',batch_id:'b1',artifacts:[{artifact_id:'a1',relative_path:'a.txt',utf8_text:text}]};
 const carrier=b(r),g={schema:'ts-ee/mat-xform-station-grant/v1',attempt,request_id:'r1',batch_id:'b1',carrier_bytes:carrier.length,carrier_sha256:sha(carrier),station_root:station.root,manifest_sha256:station.manifestHash,node_sha256:station.nodeHash,root_acl_sha256:station.rootAclHash};
 const grant=b(g),grantHash=sha(grant),outer=pack(grant,carrier,attempt,grantHash);return {r,g,grant,carrier,outer,pins:{attempt,bytes:outer.length,outerHash:sha(outer),grantHash,...station}};
}
function pinned(x,f=fixture()){return {...f.pins,bytes:x.length,outerHash:sha(x)}}
function rejectOuter(x,rx,f=fixture()){assert.throws(()=>unpack(x,pinned(x,f)),rx)}
function raw(g,r,a=attempt){return Buffer.concat([Buffer.from(`TS-EXB/1\n${a}\n${g.length}\n${r.length}\n`),g,r])}
test('roundtrip Unicode CRLF and no final newline, exact inner bytes',()=>{const f=fixture(),o=unpack(f.outer,f.pins);assert.deepEqual(o.grant,f.grant);assert.deepEqual(o.carrier,f.carrier);assert.equal(o.r.artifacts[0].utf8_text,f.r.artifacts[0].utf8_text)});
for(const s of ['', 'LF\n', 'CRLF\r\n', 'TS-EXB/1\n\0"\\', 'a'.repeat(49000)])test('roundtrip payload '+JSON.stringify(s.slice(0,18))+' bytes='+Buffer.byteLength(s),()=>{const f=fixture(s);assert.deepEqual(unpack(f.outer,f.pins).carrier,f.carrier)});
test('wrong outer hash',()=>{const f=fixture();assert.throws(()=>unpack(f.outer,{...f.pins,outerHash:'0'.repeat(64)}),/OUTER_PIN/)});
test('wrong grant hash',()=>{const f=fixture();assert.throws(()=>unpack(f.outer,{...f.pins,grantHash:'0'.repeat(64)}),/GRANT_PIN/)});
test('truncation even with repinned outer',()=>{const f=fixture();rejectOuter(f.outer.subarray(0,-1),/FRAME_LENGTHS/,f)});
test('trailing byte even with repinned outer',()=>{const f=fixture();rejectOuter(Buffer.concat([f.outer,Buffer.from('!')]),/FRAME_LENGTHS/,f)});
test('BOM denied',()=>{const f=fixture();rejectOuter(Buffer.concat([Buffer.from([0xef,0xbb,0xbf]),f.outer]),/HEADER_ASCII/,f)});
test('CRLF framing denied',()=>{const f=fixture(),s=f.outer.toString().replace('TS-EXB/1\n','TS-EXB/1\r\n');rejectOuter(Buffer.from(s),/HEADER_IDENTITY/,f)});
test('leading zero length denied',()=>{const f=fixture(),s=f.outer.toString().replace('\n'+f.grant.length+'\n','\n0'+f.grant.length+'\n');rejectOuter(Buffer.from(s),/HEADER_IDENTITY/,f)});
test('attempt mismatch',()=>{const f=fixture();assert.throws(()=>unpack(f.outer,{...f.pins,attempt:'OTHER'}),/HEADER_IDENTITY/)});
test('wrong carrier bytes repinned outer',()=>{const f=fixture(),r=Buffer.from(f.carrier);r[r.length-2]^=1;rejectOuter(raw(f.grant,r),/CARRIER_PIN|INNER_NONCANONICAL|JSON/,f)});
test('duplicate keys denied even independently repinned grant',()=>{const f=fixture(),g=Buffer.from(f.grant.toString().replace('"attempt":','"attempt":"other","attempt":'));const o=raw(g,f.carrier);assert.throws(()=>unpack(o,{...pinned(o,f),grantHash:sha(g)}),/INNER_NONCANONICAL/)});
test('inner BOM denied',()=>{const f=fixture(),g=Buffer.concat([Buffer.from([0xef,0xbb,0xbf]),f.grant]),o=raw(g,f.carrier);assert.throws(()=>unpack(o,{...pinned(o,f),grantHash:sha(g)}))});
test('outer cap before parse',()=>{const x=Buffer.alloc(LIMITS.outer+1);rejectOuter(x,/OUTER_PINS/)});
test('carrier cap',()=>assert.throws(()=>fixture('x'.repeat(LIMITS.carrier)),/INNER_SIZE/));
function temp(fn){const d=fs.mkdtempSync(path.join(os.tmpdir(),'exb-'));try{fn(d)}finally{fs.rmSync(d,{recursive:true,force:true})}}
test('ingress creates only exact pair and intent; second call no replay',()=>temp(d=>{const f=fixture(),p=path.join(d,attempt);fs.writeFileSync(p+'.exb.txt',f.outer);assert.equal(ingress(d,f.pins).effect,'CONFIRMED');assert.deepEqual(fs.readFileSync(p+'.grant.json'),f.grant);assert.deepEqual(fs.readFileSync(p+'.txt'),f.carrier);const before=fs.readdirSync(d).map(n=>[n,sha(fs.readFileSync(path.join(d,n)))]);assert.equal(ingress(d,f.pins).effect,'NONE');assert.deepEqual(fs.readdirSync(d).map(n=>[n,sha(fs.readFileSync(path.join(d,n)))]),before)}));
test('preexisting inner file not overwritten',()=>temp(d=>{const f=fixture(),p=path.join(d,attempt);fs.writeFileSync(p+'.exb.txt',f.outer);fs.writeFileSync(p+'.txt','sentinel');assert.equal(ingress(d,f.pins).effect,'NONE');assert.equal(fs.readFileSync(p+'.txt','utf8'),'sentinel');assert.equal(fs.existsSync(p+'.grant.json'),false)}));
test('symlink input denied',()=>temp(d=>{const f=fixture(),p=path.join(d,attempt);fs.writeFileSync(path.join(d,'actual'),f.outer);fs.symlinkSync(path.join(d,'actual'),p+'.exb.txt');assert.equal(ingress(d,f.pins).effect,'NONE');assert.equal(fs.existsSync(p+'.grant.json'),false)}));
test('corrupted outer leaves no inner or intent',()=>temp(d=>{const f=fixture(),p=path.join(d,attempt);fs.writeFileSync(p+'.exb.txt',Buffer.concat([f.outer,Buffer.from('!')]));assert.equal(ingress(d,f.pins).effect,'NONE');assert.deepEqual(fs.readdirSync(d),[attempt+'.exb.txt'])}));

// New delta tests: independently repinned contradictory station fields, malformed UTF8, duplicate carrier, bounded framing and partial write.
for(const [key,value] of Object.entries({station_root:path.resolve(os.tmpdir(),'wrong'),manifest_sha256:'4'.repeat(64),node_sha256:'5'.repeat(64),root_acl_sha256:'6'.repeat(64)}))test('contradictory grant '+key+' denied before intent',()=>temp(d=>{const f=fixture(),g=b({...f.g,[key]:value}),h=sha(g),outer=pack(g,f.carrier,attempt,h);fs.writeFileSync(path.join(d,attempt+'.exb.txt'),outer);const t=ingress(d,{...f.pins,bytes:outer.length,outerHash:sha(outer),grantHash:h});assert.equal(t.reason,'STATION_GRANT_BINDING');assert.equal(t.effect,'NONE');assert.deepEqual(fs.readdirSync(d),[attempt+'.exb.txt'])}));
test('malformed UTF8 rejected with independently repinned bytes',()=>{const f=fixture(),g=Buffer.from(f.grant);g[0]=0xff;const x=raw(g,f.carrier);assert.throws(()=>unpack(x,{...pinned(x,f),grantHash:sha(g)}))});
test('duplicate carrier keys denied despite repinned grant and outer',()=>{const f=fixture(),r=Buffer.from(f.carrier.toString().replace('"batch_id":','"batch_id":"b0","batch_id":')),g=b({...f.g,carrier_bytes:r.length,carrier_sha256:sha(r)}),x=raw(g,r);assert.throws(()=>unpack(x,{...pinned(x,f),grantHash:sha(g)}),/INNER_NONCANONICAL/)});
test('max member sizes and longest attempt with exact outer bound',()=>{const f=fixture(),a='A'.repeat(96);let r=b(f.r);r=b({...f.r,padding:'x'.repeat(LIMITS.carrier-b({...f.r,padding:''}).length)});let g={...f.g,attempt:a,carrier_bytes:r.length,carrier_sha256:sha(r),padding:''};g=b({...g,padding:'x'.repeat(LIMITS.grant-b(g).length)});const x=pack(g,r,a,sha(g));assert.equal(g.length,LIMITS.grant);assert.equal(r.length,LIMITS.carrier);assert.ok(x.length<=LIMITS.outer);assert.deepEqual(unpack(x,{attempt:a,bytes:x.length,outerHash:sha(x),grantHash:sha(g)}).carrier,r);assert.throws(()=>pack(Buffer.concat([g,Buffer.from(' ')]),r,a,sha(Buffer.concat([g,Buffer.from(' ')]))),/INNER_SIZE/);assert.throws(()=>pack(g,r,a+'A',sha(g)),/FRAME_ARGUMENTS/)});
for(const count of [2,3])test('partial create '+count+' retained UNKNOWN with no replay',()=>temp(d=>{const f=fixture(),p=path.join(d,attempt);fs.writeFileSync(p+'.exb.txt',f.outer);const original=fs.writeFileSync;let calls=0;try{fs.writeFileSync=function(...args){if(++calls===count)throw Error('SYNTHETIC_IO_FAILURE');return original.apply(this,args)};const t=ingress(d,f.pins);assert.equal(t.effect,'UNKNOWN');assert.equal(t.status,'INGRESS_UNKNOWN');assert.ok(fs.existsSync(p+'.exb.intent.json'));}finally{fs.writeFileSync=original}const before=fs.readdirSync(d).sort().map(n=>[n,sha(fs.readFileSync(path.join(d,n)))]);assert.equal(ingress(d,f.pins).effect,'NONE');assert.deepEqual(fs.readdirSync(d).sort().map(n=>[n,sha(fs.readFileSync(path.join(d,n)))]),before)}));
