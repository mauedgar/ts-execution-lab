'use strict';
// NONPRODUCT read-only diagnostic. Never a grant, approval or execution gate.
// No provider API token, network, subprocess, dynamic paths or native dispatch.
const fs=require('node:fs');
const path=require('node:path');
const crypto=require('node:crypto');
const E=process.env;
const EXPECTED=Object.freeze({
  "version": "RS014-D07-CARRIER-OBSERVATION-v1",
  "attempt": "TS-RS014-D07-NATIVE-CARRIER-OBSERVATION-CI001",
  "mode": "NONPRODUCT_READONLY_CI",
  "repositoryId": "1408748546",
  "ownerActorId": "54420195",
  "ref": "refs/heads/ee/rs014-d07-native-carrier-observation-20261206-001",
  "workflow": ".github/workflows/ts-rs014-d07-native-carrier-observation.yml",
  "baseCommit": "7f0b7dc38cf85aea7b9e8bb992df22588e0eb393",
  "grant": "NONE",
  "approval": "NONE",
  "launchReservation": "NONE",
  "nativeDispatch": "NOT_ADMITTED",
  "Product_effect": "NONE"
});
const hash=(algorithm,b)=>crypto.createHash(algorithm).update(b).digest('hex');
const sha40=s=>typeof s==='string'&&/^[0-9a-f]{40}$/.test(s);
const id=s=>typeof s==='string'&&/^[1-9][0-9]{0,19}$/.test(s);
function observe(){
  const errors=[];
  const check=(ok,label)=>{if(!ok)errors.push(label);};
  const started=Date.now(),monoStarted=process.hrtime.bigint();
  const f=path.join(__dirname,'native-carrier-observation.json');
  check(fs.lstatSync(f).isFile(),'CARRIER_REGULAR_FILE');
  const bytes=fs.readFileSync(f);
  check(bytes.length>0&&bytes.length<=4096,'CARRIER_SIZE');
  const expected=Buffer.from(JSON.stringify(EXPECTED,null,2)+'\n','utf8');
  check(bytes.equals(expected),'CARRIER_EXACT_BYTES');
  const blob=hash('sha1',Buffer.concat([Buffer.from('blob '+bytes.length+'\0'),bytes]));
  const eventPath=E.GITHUB_EVENT_PATH;
  check(typeof eventPath==='string'&&path.isAbsolute(eventPath),'EVENT_PATH');
  if(errors.includes('EVENT_PATH'))throw Error('EVENT_PATH');
  const st=fs.statSync(eventPath);if(!st.isFile()||st.size>2_000_000)throw Error('EVENT_SIZE');
  const e=JSON.parse(fs.readFileSync(eventPath,'utf8'));
  const repo=String(e.repository?.id??''),sender=String(e.sender?.id??'');
  check(repo===EXPECTED.repositoryId&&E.GITHUB_REPOSITORY_ID===repo,'REPOSITORY_ID');
  check(sender===EXPECTED.ownerActorId&&E.GITHUB_ACTOR_ID===sender,'ACTOR_ID');
  check(E.GITHUB_EVENT_NAME==='push'&&e.ref===EXPECTED.ref&&E.GITHUB_REF===EXPECTED.ref,'EVENT_REF');
  check(sha40(E.GITHUB_SHA)&&e.after===E.GITHUB_SHA,'EVENT_HEAD');
  check(E.GITHUB_WORKFLOW_SHA===E.GITHUB_SHA,'WORKFLOW_SHA');
  check(E.GITHUB_WORKFLOW_REF==='mauedgar/ts-execution-lab/'+EXPECTED.workflow+'@'+EXPECTED.ref,'WORKFLOW_REF');
  check(sha40(E.OBSERVED_TREE),'CHECKOUT_TREE_FORMAT');
  check(id(E.GITHUB_RUN_ID)&&E.GITHUB_RUN_ATTEMPT==='1'&&E.GITHUB_JOB==='observe-carrier','ORIGINAL_RUN');
  const ended=Date.now(),monoEnded=process.hrtime.bigint();
  const ntp=['yes','no'].includes(E.OBSERVED_NTP)?E.OBSERVED_NTP:'UNOBSERVED';
  const receipt={attempt:EXPECTED.attempt,classification:errors.length?'BLOCKED_CORRELATION':'OBSERVATION_MATCH_LOCAL_ONLY',
    errors,repositoryId:repo,senderId:sender,actorId:E.GITHUB_ACTOR_ID,ref:E.GITHUB_REF,
    eventAfter:e.after,head:E.GITHUB_SHA,tree:E.OBSERVED_TREE,workflowSha:E.GITHUB_WORKFLOW_SHA,
    workflowRef:E.GITHUB_WORKFLOW_REF,runId:E.GITHUB_RUN_ID,runAttempt:E.GITHUB_RUN_ATTEMPT,job:E.GITHUB_JOB,
    carrier:{length:bytes.length,sha256:hash('sha256',bytes),gitBlob:blob},
    clock:{wallStartMs:started,wallEndMs:ended,elapsedMonoNs:String(monoEnded-monoStarted),ntpSynchronized:ntp,accuracy:'UNQUALIFIED'},
    grant:'NONE',approval:'NONE',launchReservation:'NONE',nativeDispatch:'NOT_ADMITTED',Product_effect:'NONE'};
  process.stdout.write(JSON.stringify(receipt)+'\n');
  if(errors.length)process.exitCode=2;
}
try{observe();}catch(e){process.stdout.write(JSON.stringify({attempt:EXPECTED.attempt,classification:'BLOCKED_OBSERVATION',errorKind:e===null?'null':typeof e,nativeDispatch:'NOT_ADMITTED',Product_effect:'NONE'})+'\n');process.exitCode=2;}
