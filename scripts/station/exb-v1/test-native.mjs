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
 if(typeof alter==='function')alter(g);else if(alter)g.artifacts[0].sha256='0'.repeat(64);
 const gb=Buffer.from(canon(g)),gh=sha(gb),outer=pack(gb,carrier,a,gh);
 return {a,r,g,gb,gh,carrier,outer,target:path.join(inbox,a+'.exb.txt')};
}
function invoke(mode,f,pin=sha(f.outer)){
 const p=spawnSync(pwsh,['-NoLogo','-NoProfile','-NonInteractive','-File',adapter,'-Mode',mode,'-Root',root,'-Attempt',f.a,'-EnvelopeBytes',String(f.outer.length),'-EnvelopeSha256',pin,'-GrantSha256',f.gh,'-RootAclSha256',acl,'-ManifestSha256',digest(manifest),'-NodeSha256',digest(node),'-EntrySha256',digest(entry),'-GuardSha256',digest(guard),'-FrameSha256',digest(frame),'-PwshSha256',digest(pwsh)],{encoding:'utf8',timeout:240000,maxBuffer:65536});
 assert.ifError(p.error);assert.equal(p.stderr,'');assert.match(p.stdout,/^[^\r\n]+\r?\n$/);const t=JSON.parse(p.stdout);assert.equal(t.attempt,f.a);assert.equal(t.Product_effect,'NONE');return {code:p.status,t};
}
function snapshot(d){let rows=[];for(const n of fs.readdirSync(d).sort()){const p=path.join(d,n),s=fs.lstatSync(p);rows.push([p,s.isDirectory()?'DIR':digest(p)]);if(s.isDirectory())rows.push(...snapshot(p))}return rows}

function assertExactDelta(dir,before,expected){
 const after=snapshot(dir),prior=new Set(before.map(x=>x[0]));
 assert.deepEqual(after.filter(x=>prior.has(x[0])),before);
 assert.deepEqual(after.filter(x=>!prior.has(x[0])).map(x=>x[0]).sort(),expected.slice().sort());
}
function assertIngress(f,before){
 const prefix=path.join(inbox,f.a);
 assertExactDelta(inbox,before,[prefix+'.exb.intent.json',prefix+'.grant.json',prefix+'.txt']);
 assert.deepEqual(fs.readFileSync(prefix+'.grant.json'),f.gb);
 assert.deepEqual(fs.readFileSync(prefix+'.txt'),f.carrier);
 assert.deepEqual(JSON.parse(fs.readFileSync(prefix+'.exb.intent.json','utf8')),{schema:'ts-ee/exb-ingress-intent/v1',attempt:f.a,outer_sha256:sha(f.outer),grant_sha256:f.gh,carrier_sha256:sha(f.carrier)});
}
function assertPositiveOutput(f,before){
 const out=path.join(runs,f.a+'.out'),result=path.join(runs,f.a+'.result.json'),receipt=path.join(runs,f.a+'.receipt.json');
 assertExactDelta(runs,before,[out,path.join(out,'nested'),path.join(out,'nested','a.txt'),path.join(out,'b.txt'),result,receipt]);
 for(const a of f.g.artifacts){const b=fs.readFileSync(path.join(out,...a.relative_path.split('/')));assert.equal(b.length,a.bytes);assert.equal(sha(b),a.sha256);}
 const expected=f.g.artifacts.map(a=>({artifact_id:a.artifact_id,relative_path:a.relative_path,bytes:a.bytes,sha256:'sha256:'+a.sha256})).sort((a,b)=>a.artifact_id.localeCompare(b.artifact_id));
 for(const file of [result,receipt]){
  const r=JSON.parse(fs.readFileSync(file,'utf8'));
  assert.equal(r.request_identity,'sha256:'+sha(f.carrier));assert.equal(r.request_id,f.g.request_id);assert.equal(r.batch_id,f.g.batch_id);assert.equal(r.result_status,'PASS');assert.equal(r.effect_state,'CONFIRMED');
  assert.deepEqual(r.artifacts.map(a=>({artifact_id:a.artifact_id,relative_path:a.relative_path,bytes:a.bytes,sha256:a.sha256})).sort((a,b)=>a.artifact_id.localeCompare(b.artifact_id)),expected);
 }
}
function reserve(f){const x=invoke('Reserve',f);assert.equal(x.code,0,JSON.stringify(x));assert.equal(x.t.status,'RESERVED');assert.equal(x.t.reservation_effect,'CONFIRMED');assert.equal(x.t.native.target,f.target);assert.equal(fs.existsSync(f.target),false)}
const f=fixture('exb-positive');reserve(f);const reserved=snapshot(inbox);const collision=invoke('Reserve',f);assert.notEqual(collision.code,0);assert.equal(collision.t.effect,'NONE');assert.deepEqual(snapshot(inbox),reserved);console.log('PASS reserve collision no rewrite');
fs.writeFileSync(f.target,f.outer,{flag:'wx'});const positiveBefore=[snapshot(inbox),snapshot(runs)];const p=invoke('Materialize',f);assert.equal(p.code,0,JSON.stringify(p));assert.equal(p.t.status,'PASS');assert.equal(p.t.ingress_effect,'CONFIRMED');assert.equal(p.t.materialization_effect,'CONFIRMED');assert.equal(p.t.native.request_identity,'sha256:'+sha(f.carrier));assert.equal(digest(path.join(runs,f.a+'.result.json')),p.t.native.result_sha256);assert.equal(digest(path.join(runs,f.a+'.receipt.json')),p.t.native.receipt_sha256);assert.equal(fs.readFileSync(path.join(runs,f.a+'.out','nested','a.txt'),'utf8'),f.r.artifacts[0].utf8_text);assert.equal(fs.readFileSync(path.join(runs,f.a+'.out','b.txt'),'utf8'),f.r.artifacts[1].utf8_text);assert.deepEqual(fs.readFileSync(path.join(inbox,f.a+'.grant.json')),f.gb);assert.deepEqual(fs.readFileSync(path.join(inbox,f.a+'.txt')),f.carrier);assertIngress(f,positiveBefore[0]);assertPositiveOutput(f,positiveBefore[1]);console.log('PASS one TXT to unchanged v1 guard, exact output/receipt and closed delta');
const before=[snapshot(inbox),snapshot(runs)];const again=invoke('Materialize',f);assert.notEqual(again.code,0);assert.equal(again.t.effect,'NONE');assert.deepEqual([snapshot(inbox),snapshot(runs)],before);console.log('PASS original confirmed effect preserved, no replay');
const bad=fixture('exb-corrupt');reserve(bad);const corrupted=Buffer.from(bad.outer);corrupted[corrupted.length-2]^=1;fs.writeFileSync(bad.target,corrupted,{flag:'wx'});const b=[snapshot(inbox),snapshot(runs)],x=invoke('Materialize',bad);assert.notEqual(x.code,0);assert.equal(x.t.effect,'NONE');assert.equal(x.t.reason,'OUTER_PIN');assert.deepEqual([snapshot(inbox),snapshot(runs)],b);console.log('PASS corrupt outer no ingress/materialization effect');
const mismatch=fixture('exb-reservation-pin');reserve(mismatch);fs.writeFileSync(mismatch.target,mismatch.outer,{flag:'wx'});const c=[snapshot(inbox),snapshot(runs)],y=invoke('Materialize',mismatch,'0'.repeat(64));assert.notEqual(y.code,0);assert.equal(y.t.effect,'NONE');assert.equal(y.t.reason,'RESERVATION_PIN');assert.deepEqual([snapshot(inbox),snapshot(runs)],c);console.log('PASS reservation binding mismatch');
const invalid=fixture('exb-invalid-allowlist',true);reserve(invalid);fs.writeFileSync(invalid.target,invalid.outer,{flag:'wx'});const rbefore=snapshot(runs),ibefore=snapshot(inbox),z=invoke('Materialize',invalid);assert.notEqual(z.code,0);assert.equal(z.t.status,'MATERIALIZATION_BLOCKED_INGRESS_CONFIRMED',JSON.stringify(z));assert.equal(z.t.ingress_effect,'CONFIRMED');assert.equal(z.t.materialization_effect,'NONE');assert.equal(z.t.native.reason,'ALLOWLIST_MISMATCH');assert.deepEqual(snapshot(runs),rbefore);assert.deepEqual(fs.readFileSync(path.join(inbox,invalid.a+'.txt')),invalid.carrier);assert.deepEqual(fs.readFileSync(path.join(inbox,invalid.a+'.grant.json')),invalid.gb);const prefix=path.join(inbox,invalid.a),intent=JSON.parse(fs.readFileSync(prefix+'.exb.intent.json','utf8'));assert.deepEqual(intent,{schema:'ts-ee/exb-ingress-intent/v1',attempt:invalid.a,outer_sha256:sha(invalid.outer),grant_sha256:invalid.gh,carrier_sha256:sha(invalid.carrier)});assert.deepEqual(snapshot(inbox).filter(x=>!ibefore.some(y=>y[0]===x[0])).map(x=>x[0]).sort(),[prefix+'.exb.intent.json',prefix+'.grant.json',prefix+'.txt'].sort());assert.deepEqual(snapshot(inbox).filter(x=>ibefore.some(y=>y[0]===x[0])),ibefore);console.log('PASS invalid allowlist, confirmed ingress and zero new output distinguished');
// F01: independent external pins and repinned contradictory inner grants, all before ingress intent.
for(const [key,value] of Object.entries({station_root:root+'-different',manifest_sha256:'1'.repeat(64),node_sha256:'2'.repeat(64),root_acl_sha256:'3'.repeat(64)})){
 const f=fixture('binding-'+key.replaceAll('_','-'),g=>g[key]=value);reserve(f);fs.writeFileSync(f.target,f.outer,{flag:'wx'});const prior=[snapshot(inbox),snapshot(runs)],x=invoke('Materialize',f);assert.notEqual(x.code,0);assert.equal(x.t.ingress_effect,'NONE',JSON.stringify(x));assert.equal(x.t.materialization_effect,'NONE');assert.equal(x.t.reason,'STATION_GRANT_BINDING');assert.deepEqual([snapshot(inbox),snapshot(runs)],prior);console.log('PASS F01 '+key+' before ingress');
}
// F02: runtime inventory is checked before the new Node launch.
const rt=fixture('runtime-extra');reserve(rt);fs.writeFileSync(rt.target,rt.outer,{flag:'wx'});const extra=path.join(root,'runtime','extra.txt');fs.writeFileSync(extra,'synthetic',{flag:'wx'});try{const before=[snapshot(inbox),snapshot(runs)],x=invoke('Materialize',rt);assert.notEqual(x.code,0);assert.equal(x.t.reason,'RUNTIME_INVENTORY');assert.equal(x.t.effect,'NONE');assert.deepEqual(x.t.observations,[]);assert.deepEqual([snapshot(inbox),snapshot(runs)],before);console.log('PASS F02 closed runtime before first Node launch')}finally{fs.unlinkSync(extra)}

 // IR002-F01: extra regular file or reparse object must block BOTH modes
 // before reservation/ingress effects or the first native child launch.
 for(const kind of ['file','junction']){
  const m=fixture('exb-extra-'+kind+'-materialize');reserve(m);fs.writeFileSync(m.target,m.outer,{flag:'wx'});
  const extra=path.join(exb,'unexpected-'+kind);
  if(kind==='file')fs.writeFileSync(extra,'synthetic',{flag:'wx'});else fs.symlinkSync(path.join(root,'runtime'),extra,'junction');
  try{
   const r=fixture('exb-extra-'+kind+'-reserve');
   for(const [mode,f] of [['Reserve',r],['Materialize',m]]){
    const before=[snapshot(inbox),snapshot(runs)],x=invoke(mode,f);
    assert.notEqual(x.code,0,JSON.stringify(x));assert.equal(x.t.reason,'EXB_INVENTORY');assert.equal(x.t.phase,'PREFLIGHT');assert.equal(x.t.effect,'NONE');assert.equal(x.t.reservation_effect,'NONE');assert.equal(x.t.ingress_effect,'NONE');assert.equal(x.t.materialization_effect,'NONE');assert.deepEqual(x.t.observations,[]);assert.deepEqual([snapshot(inbox),snapshot(runs)],before);
    console.log('PASS IR002-F01 '+kind+' '+mode+' closed adapter inventory');
   }
  }finally{fs.unlinkSync(extra)}
 }

// F02/F03: disposable synthetic child replacements, individually pinned for this CI only.
const originalFrame=fs.readFileSync(frame);
const terminal="const t={schema:'ts-ee/exb-ingress-terminal/v1',attempt:process.argv[4],Product_effect:'NONE',status:'BLOCKED_PRECONDITION',effect:'NONE',reason:'ENVIRONMENT_PROBE_PASS'};";
function withSynthetic(name,source,check){
 fs.writeFileSync(frame,source);try{const f=fixture(name);reserve(f);fs.writeFileSync(f.target,f.outer,{flag:'wx'});const before=[snapshot(inbox),snapshot(runs)],x=invoke('Materialize',f);assert.notEqual(x.code,0,JSON.stringify(x));assert.equal(x.t.materialization_effect,'NONE');assert.deepEqual(snapshot(runs),before[1]);check(f,x,before);console.log('PASS '+name)}finally{fs.writeFileSync(frame,originalFrame)}
}
const oldCanary=process.env.TS_EXB_ENV_CANARY,oldNode=process.env.NODE_OPTIONS;process.env.TS_EXB_ENV_CANARY='not-for-child';process.env.NODE_OPTIONS='--no-warnings';
try{withSynthetic('F02-controlled-env',`import path from 'node:path';${terminal}if(process.env.TS_EXB_ENV_CANARY!==undefined||process.env.NODE_OPTIONS!==undefined||process.cwd()!==path.dirname(process.argv[1])){t.reason='ENVIRONMENT_LEAK'};console.log(JSON.stringify(t));process.exitCode=1;`,(f,x,b)=>{assert.equal(x.t.reason,'ENVIRONMENT_PROBE_PASS');assert.equal(x.t.ingress_effect,'NONE');assert.deepEqual(snapshot(inbox),b[0])})}finally{if(oldCanary===undefined)delete process.env.TS_EXB_ENV_CANARY;else process.env.TS_EXB_ENV_CANARY=oldCanary;if(oldNode===undefined)delete process.env.NODE_OPTIONS;else process.env.NODE_OPTIONS=oldNode}
for(const [name,source] of [
 ['F03-missing-terminal','process.exitCode=19;'],
 ['F03-overflow',"process.stdout.write('x'.repeat(16385));"],
 ['F03-stderr',terminal+"console.error('synthetic');console.log(JSON.stringify(t));process.exitCode=1;"],
 ['F03-duplicate',terminal+"console.log(JSON.stringify(t).replace('\"status\":','\"status\":\"BLOCKED_PRECONDITION\",\"status\":'));process.exitCode=1;"],
 ['F03-contradictory',terminal+'console.log(JSON.stringify(t));']
])withSynthetic(name,source,(f,x,b)=>{assert.equal(x.t.ingress_effect,'UNKNOWN',JSON.stringify(x));assert.equal(x.t.status,'STOP_RECONCILE');assert.equal(x.t.observations.length,1);assert.deepEqual(snapshot(inbox),b[0])});
withSynthetic('F03-deadline-partial',"import fs from 'node:fs';import path from 'node:path';fs.writeFileSync(path.join(process.argv[3],process.argv[4]+'.exb.intent.json'),'synthetic possible effect',{flag:'wx'});setTimeout(()=>{},60000);",(f,x,b)=>{assert.equal(x.t.ingress_effect,'UNKNOWN',JSON.stringify(x));assert.equal(x.t.reason,'CHILD_DEADLINE');assert.equal(x.t.observations[0].termination_attempted,true);assert.equal(fs.readFileSync(path.join(inbox,f.a+'.exb.intent.json'),'utf8'),'synthetic possible effect');const after=[snapshot(inbox),snapshot(runs)],again=invoke('Materialize',f);assert.notEqual(again.code,0);assert.equal(again.t.effect,'NONE');assert.deepEqual([snapshot(inbox),snapshot(runs)],after)});

 // IR002-A02: opposite stream overflow preserves the independently completed stdout.
 withSynthetic('IR002-A02-stderr-overflow',terminal+"process.stdout.write(JSON.stringify(t)+'\\n');process.stderr.write('x'.repeat(16385));process.exitCode=1;",(f,x,b)=>{
  const expected=Buffer.from(JSON.stringify({schema:'ts-ee/exb-ingress-terminal/v1',attempt:f.a,Product_effect:'NONE',status:'BLOCKED_PRECONDITION',effect:'NONE',reason:'ENVIRONMENT_PROBE_PASS'})+'\n');
  assert.equal(x.t.ingress_effect,'UNKNOWN');assert.equal(x.t.status,'STOP_RECONCILE');assert.equal(x.t.observations.length,1);
  assert.equal(x.t.observations[0].stdout_bytes,expected.length);assert.equal(x.t.observations[0].stdout_sha256,sha(expected));assert.deepEqual(snapshot(inbox),b[0]);
 });
 // IR002-A01: synthetic guard faults after the real, confirmed ingress. These
 // replacements are confined to disposable CI, independently pinned per case.
 const originalEntry=fs.readFileSync(entry);
 const guardParams="param([string]$Root,[string]$Attempt,[string]$GrantSha256,[string]$Node,[string]$NodeSha256,[string]$GuardSha256)\n";
 const guardPass=guardParams+"$c=(Get-FileHash -LiteralPath (Join-Path (Join-Path $Root 'inbox') ($Attempt+'.txt')) -Algorithm SHA256).Hash.ToLowerInvariant();$g=[ordered]@{schema='ts-ee/mat-xform-station-terminal/v1';attempt=$Attempt;status='PASS';effect='CONFIRMED';grant_sha256=$GrantSha256;carrier_sha256=$c;request_identity=('sha256:'+$c);result_sha256=('0'*64);receipt_sha256=('0'*64);artifact_count=2;Product_effect='NONE'};";
 const emitGuard="[Console]::WriteLine(($g|ConvertTo-Json -Compress));";
 function withSyntheticGuard(name,source,reason){
  fs.writeFileSync(entry,source);try{
   const f=fixture(name);reserve(f);fs.writeFileSync(f.target,f.outer,{flag:'wx'});const before=[snapshot(inbox),snapshot(runs)],x=invoke('Materialize',f);
   assert.notEqual(x.code,0,JSON.stringify(x));assert.equal(x.t.status,'STOP_RECONCILE');assert.equal(x.t.ingress_effect,'CONFIRMED');assert.equal(x.t.materialization_effect,'UNKNOWN');assert.equal(x.t.effect,'UNKNOWN');assert.equal(x.t.observations.length,2);assert.equal(x.t.observations[0].native_exit,0);
   if(reason)assert.equal(x.t.reason,reason,JSON.stringify(x));
   assertIngress(f,before[0]);assert.deepEqual(snapshot(runs),before[1]);console.log('PASS '+name+' ingress CONFIRMED guard UNKNOWN');
  }finally{fs.writeFileSync(entry,originalEntry)}
 }
 for(const [name,source,reason] of [
  ['IR002-A01-guard-malformed',guardParams+"[Console]::WriteLine('not-json');exit 0",null],
  ['IR002-A01-guard-missing',guardParams+'exit 19','AMBIGUOUS_CHILD_TERMINAL'],
  ['IR002-A01-guard-nonzero-pass',guardPass+emitGuard+'exit 19','GUARD_TERMINAL_UNAVAILABLE'],
  ['IR002-A01-guard-contradictory',guardPass+"$g.request_identity='wrong';"+emitGuard+'exit 0','GUARD_PASS_FIELDS'],
  ['IR002-A01-guard-stderr',guardPass+"[Console]::Error.WriteLine('synthetic');"+emitGuard+'exit 0','CHILD_STDERR_PRESENT']
 ])withSyntheticGuard(name,source,reason);

for(const [p,h] of immutable)assert.equal(digest(p),h);console.log('EXB_NATIVE_COMPOSITION_IR002_REPAIR_PASS 28/28; Commander_write_file NOT_TESTED; Product_effect NONE');
