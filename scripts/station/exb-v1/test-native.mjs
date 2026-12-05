// New composition fixtures only, using an isolated Windows CI station. No Commander/write_file claim.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {pack,sha} from './frame.mjs';
const root=process.argv[2],acl=process.argv[3],pwsh=process.argv[4];
assert.equal(process.platform,'win32');assert.ok(path.isAbsolute(root));
const digest=p=>sha(fs.readFileSync(p));
const canon=v=>v===null||typeof v!=='object'?JSON.stringify(v):Array.isArray(v)?'['+v.map(canon).join(',')+']':'{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canon(v[k])).join(',')+'}';
const node=path.join(root,'runtime','node.exe'),entry=path.join(root,'install','Invoke-Guard.ps1'),guard=path.join(root,'install','guard.mjs'),manifest=path.join(root,'manifest.json'),exb=path.join(root,'exb-v1'),frame=path.join(exb,'frame.mjs'),adapter=path.join(exb,'Invoke-Exb.ps1'),inbox=path.join(root,'inbox'),runs=path.join(root,'runs');
const immutable=[node,entry,guard,manifest,frame,adapter].map(p=>[p,digest(p)]);
function fixture(a,alter=false){
 const r={contract_version:'ts-mat-xform-request/v1',request_id:'r-'+a,batch_id:'b-'+a,artifacts:[{artifact_id:'a',relative_path:'nested/a.txt',utf8_text:'á 漢 🙂 e\u0301\r\n'},{artifact_id:'b',relative_path:'b.txt',utf8_text:'no final newline'}]};
 const carrier=Buffer.from(canon(r));const g={schema:'ts-ee/mat-xform-station-grant/v1',station_root:root,attempt:a,request_id:r.request_id,batch_id:r.batch_id,carrier_bytes:carrier.length,carrier_sha256:sha(carrier),manifest_sha256:digest(manifest),node_sha256:digest(node),root_acl_sha256:acl,artifacts:r.artifacts.map(x=>({artifact_id:x.artifact_id,relative_path:x.relative_path,bytes:Buffer.byteLength(x.utf8_text),sha256:sha(Buffer.from(x.utf8_text))}))};
 if(alter)g.artifacts[0].sha256='0'.repeat(64);
 const gb=Buffer.from(canon(g)),gh=sha(gb),outer=pack(gb,carrier,a,gh);
 return {a,r,g,gb,gh,carrier,outer,target:path.join(inbox,a+'.exb.txt')};
}
function invoke(mode,f,pin=sha(f.outer)){
 const p=spawnSync(pwsh,['-NoLogo','-NoProfile','-NonInteractive','-File',adapter,'-Mode',mode,'-Root',root,'-Attempt',f.a,'-EnvelopeBytes',String(f.outer.length),'-EnvelopeSha256',pin,'-GrantSha256',f.gh,'-RootAclSha256',acl,'-ManifestSha256',digest(manifest),'-NodeSha256',digest(node),'-EntrySha256',digest(entry),'-GuardSha256',digest(guard),'-FrameSha256',digest(frame),'-PwshSha256',digest(pwsh)],{encoding:'utf8',timeout:240000,maxBuffer:65536});
 assert.ifError(p.error);assert.equal(p.stderr,'');assert.match(p.stdout,/^[^\r\n]+\r?\n$/);const t=JSON.parse(p.stdout);assert.equal(t.attempt,f.a);assert.equal(t.Product_effect,'NONE');return {code:p.status,t};
}
function snapshot(d){let rows=[];for(const n of fs.readdirSync(d).sort()){const p=path.join(d,n),s=fs.lstatSync(p);rows.push([p,s.isDirectory()?'DIR':digest(p)]);if(s.isDirectory())rows.push(...snapshot(p))}return rows}
function reserve(f){const x=invoke('Reserve',f);assert.equal(x.code,0,JSON.stringify(x));assert.equal(x.t.status,'RESERVED');assert.equal(x.t.reservation_effect,'CONFIRMED');assert.equal(x.t.native.target,f.target);assert.equal(fs.existsSync(f.target),false)}
const f=fixture('exb-positive');reserve(f);const reserved=snapshot(inbox);const collision=invoke('Reserve',f);assert.notEqual(collision.code,0);assert.equal(collision.t.effect,'NONE');assert.deepEqual(snapshot(inbox),reserved);console.log('PASS reserve collision no rewrite');
fs.writeFileSync(f.target,f.outer,{flag:'wx'});const p=invoke('Materialize',f);assert.equal(p.code,0,JSON.stringify(p));assert.equal(p.t.status,'PASS');assert.equal(p.t.ingress_effect,'CONFIRMED');assert.equal(p.t.materialization_effect,'CONFIRMED');assert.equal(p.t.native.request_identity,'sha256:'+sha(f.carrier));assert.equal(digest(path.join(runs,f.a+'.result.json')),p.t.native.result_sha256);assert.equal(digest(path.join(runs,f.a+'.receipt.json')),p.t.native.receipt_sha256);assert.equal(fs.readFileSync(path.join(runs,f.a+'.out','nested','a.txt'),'utf8'),f.r.artifacts[0].utf8_text);assert.equal(fs.readFileSync(path.join(runs,f.a+'.out','b.txt'),'utf8'),f.r.artifacts[1].utf8_text);assert.deepEqual(fs.readFileSync(path.join(inbox,f.a+'.grant.json')),f.gb);assert.deepEqual(fs.readFileSync(path.join(inbox,f.a+'.txt')),f.carrier);console.log('PASS one TXT to unchanged v1 guard, exact output/receipt');
const before=[snapshot(inbox),snapshot(runs)];const again=invoke('Materialize',f);assert.notEqual(again.code,0);assert.equal(again.t.effect,'NONE');assert.deepEqual([snapshot(inbox),snapshot(runs)],before);console.log('PASS original confirmed effect preserved, no replay');
const bad=fixture('exb-corrupt');reserve(bad);const corrupted=Buffer.from(bad.outer);corrupted[corrupted.length-2]^=1;fs.writeFileSync(bad.target,corrupted,{flag:'wx'});const b=[snapshot(inbox),snapshot(runs)],x=invoke('Materialize',bad);assert.notEqual(x.code,0);assert.equal(x.t.effect,'NONE');assert.equal(x.t.reason,'OUTER_PIN');assert.deepEqual([snapshot(inbox),snapshot(runs)],b);console.log('PASS corrupt outer no ingress/materialization effect');
const mismatch=fixture('exb-reservation-pin');reserve(mismatch);fs.writeFileSync(mismatch.target,mismatch.outer,{flag:'wx'});const c=[snapshot(inbox),snapshot(runs)],y=invoke('Materialize',mismatch,'0'.repeat(64));assert.notEqual(y.code,0);assert.equal(y.t.effect,'NONE');assert.equal(y.t.reason,'RESERVATION_PIN');assert.deepEqual([snapshot(inbox),snapshot(runs)],c);console.log('PASS reservation binding mismatch');
const invalid=fixture('exb-invalid-allowlist',true);reserve(invalid);fs.writeFileSync(invalid.target,invalid.outer,{flag:'wx'});const rbefore=snapshot(runs),z=invoke('Materialize',invalid);assert.notEqual(z.code,0);assert.equal(z.t.status,'MATERIALIZATION_BLOCKED_INGRESS_CONFIRMED',JSON.stringify(z));assert.equal(z.t.ingress_effect,'CONFIRMED');assert.equal(z.t.materialization_effect,'NONE');assert.equal(z.t.native.reason,'ALLOWLIST_MISMATCH');assert.deepEqual(snapshot(runs),rbefore);assert.deepEqual(fs.readFileSync(path.join(inbox,invalid.a+'.txt')),invalid.carrier);console.log('PASS invalid allowlist, confirmed ingress and zero new output distinguished');
for(const [p,h] of immutable)assert.equal(digest(p),h);console.log('EXB_NATIVE_COMPOSITION_PASS 6/6; Commander_write_file NOT_TESTED; Product_effect NONE');
