#!/usr/bin/env python3
"""Inert prospective T1 entrypoint; exact owner binding required before any effect."""
import hashlib
import json
import os
import pathlib
import re
import secrets
import select
import shutil
import signal
import stat
import subprocess
import sys

ATTEMPT = 'ATTENDANCE-C010-T1-HOSTED-A005'
SOURCE_COMMIT = 'f194bbe1e38e84a2faf25a110302572aaa731851'
SOURCE_TREE = '170c7c2bd597d869fa5257d64f78dd6310a2a391'
RUNNER_SHA256 = '6c37b1ffd5322c4e288d385a2ec95bcd78e1f9410c4cbf1274d569a2a20d0801'
RAW_SHA256 = '131e91b9cf9317bb5e69eef28999de5d260c4064f4edfd57f6f8f67fbeaa06b6'
CHECKS_SHA256 = 'ddfe552168b0147aa89fb170815f24a16804fd70aa294603b307043539b92b43'
WORKFLOW_REF = 'mauedgar/ts-execution-lab/.github/workflows/ts-ee-pg-t1-capability-native-a005-20261215.yml@refs/heads/experiment/ts-ee-pg-transport-preflight-20261208-001'
EXPECTED_REPO = 'mauedgar/ts-execution-lab'
CHILD_PATH = '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin'
QUALIFIED_NFT_SHA256 = '3f1c21553e62716ef1abfcf31f51ff94eb73ff4234a6653bac754a42f936d1c7'
QUALIFIED_XTABLES_SHA256 = 'a1610dd70bb5ab04180671280df65b0077b680b627c0b6c51480b327732a762d'
QUALIFICATION_SHA256 = 'ebf6f3235d16cdf41b02afe31bce7754500a03dbce98125a95cdddf8cef648b9'


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def identity(path):
    s = path.lstat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid(), 'CONFIG_OWNER')
    return (s.st_dev, s.st_ino, s.st_uid)


def absent(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return True
    return False


def cleanup_config(path, recorded):
    if absent(path):
        return
    need(recorded is not None and identity(path) == recorded, 'CONFIG_OWNER_UNPROVEN')
    shutil.rmtree(path)
    need(absent(path), 'CONFIG_RESIDUAL')


def joined_child_group_absent(child):
    # wait(0) observes/reaps the same Popen only; it cannot launch or terminate.
    rc=child.wait(timeout=0)
    need(isinstance(rc,int) and child.returncode==rc and type(child.pid) is int and child.pid>1,
         'NATIVE_CHILD_JOIN_UNPROVEN')
    try:
        os.killpg(child.pid,0)
    except ProcessLookupError:
        return rc
    # A live group or any unclassified lookup failure denies config release.
    raise RuntimeError('NATIVE_CHILD_GROUP_PRESENT')


def emit(kind, **fields):
    print(json.dumps({'kind':kind, 'attempt':ATTEMPT,
                      'run_id':os.environ.get('GITHUB_RUN_ID'), 'run_attempt':os.environ.get('GITHUB_RUN_ATTEMPT'),
                      **fields}, sort_keys=True), flush=True)


def verify_effective_toolchain():
    # Read-only; same elevated environment and executable search path as child.
    need(os.geteuid()==0 and os.environ.get('PATH')==CHILD_PATH, 'EFFECTIVE_TOOL_PATH')
    env={'PATH':CHILD_PATH,'HOME':'/root','LC_ALL':'C.UTF-8'}
    observed={}
    for name,real_expected,digest in (
        ('nft','/usr/sbin/nft',QUALIFIED_NFT_SHA256),
        ('iptables','/usr/sbin/xtables-nft-multi',QUALIFIED_XTABLES_SHA256),
        ('ip6tables','/usr/sbin/xtables-nft-multi',QUALIFIED_XTABLES_SHA256),
        ('iptables-save','/usr/sbin/xtables-nft-multi',QUALIFIED_XTABLES_SHA256),
        ('ip6tables-save','/usr/sbin/xtables-nft-multi',QUALIFIED_XTABLES_SHA256)):
        found=shutil.which(name,path=CHILD_PATH)
        need(found is not None,'EFFECTIVE_TOOL_MISSING '+name)
        real=os.path.realpath(found)
        need(real==real_expected and pathlib.Path(real).is_file(),'EFFECTIVE_TOOL_IDENTITY '+name)
        actual=hashlib.sha256(pathlib.Path(real).read_bytes()).hexdigest()
        need(actual==digest,'EFFECTIVE_TOOL_HASH '+name)
        version=None
        if not name.endswith('-save'):
            version=subprocess.check_output([found,'--version'],env=env,text=True,timeout=5).strip()
            need((re.fullmatch(r'nftables v1[.]0[.]9(?: .*)?',version) is not None if name=='nft'
                  else version==name+' v1.8.10 (nf_tables)'), 'EFFECTIVE_TOOL_VERSION '+name)
        observed[name]={'resolved':found,'real':real,'sha256':actual,'version':version}
    for name in ('ip','unshare'):
        found=shutil.which(name,path=CHILD_PATH)
        need(found is not None,'EFFECTIVE_TOOL_MISSING '+name)
        real=os.path.realpath(found)
        need(real in (('/usr/bin/unshare',) if name=='unshare' else ('/usr/bin/ip','/usr/sbin/ip')),
             'EFFECTIVE_SYSTEM_TOOL_PATH '+name)
        s=pathlib.Path(real).lstat()
        need(stat.S_ISREG(s.st_mode) and s.st_uid==0 and not s.st_mode & 0o022,
             'EFFECTIVE_SYSTEM_TOOL_OWNER '+name)
        if name=='unshare':
            need(found=='/usr/bin/unshare','QUAL_LAUNCHER_PATH')
            version=subprocess.check_output([real,'--version'],env=env,text=True,timeout=5).strip()
            need(re.fullmatch(r'unshare from util-linux [0-9][0-9A-Za-z.+~-]*',version) is not None,
                 'QUAL_LAUNCHER_VERSION')
        else:version=None
        observed[name]={'resolved':found,'real':real,'sha256':hashlib.sha256(pathlib.Path(real).read_bytes()).hexdigest(),
                        'version':version,'uid':s.st_uid,'mode':stat.S_IMODE(s.st_mode)}
    identity={'tools':observed,'kernel':os.uname().release,'kernel_version':os.uname().version,
              'boot_id':pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
              'namespace':os.readlink('/proc/self/ns/net'),'python':sys.executable,
              'python_sha256':hashlib.sha256(pathlib.Path(sys.executable).read_bytes()).hexdigest(),
              'python_version':sys.version.split()[0],'path':CHILD_PATH}
    need(re.fullmatch(r'net:\[\d+\]',identity['namespace']) is not None and
         re.fullmatch(r'[0-9a-f-]{36}',identity['boot_id']) is not None,'EFFECTIVE_VM_IDENTITY')
    emit('EFFECTIVE_TOOLCHAIN_OBSERVED',**identity)
    return identity


def validate_binding():
    need(all(v != 'UNBOUND' for v in (ATTEMPT,SOURCE_COMMIT,SOURCE_TREE,RUNNER_SHA256,RAW_SHA256,CHECKS_SHA256,WORKFLOW_REF)), 'NATIVE_ADMISSION_UNBOUND')
    need(re.fullmatch(r'ATTENDANCE-C010-T1-HOSTED-A[0-9]{3}',ATTEMPT) is not None and
         ATTEMPT not in ('ATTENDANCE-C010-T1-HOSTED-A001','ATTENDANCE-C010-T1-HOSTED-A002','ATTENDANCE-C010-T1-HOSTED-A003','ATTENDANCE-C010-T1-HOSTED-A004'), 'HISTORICAL_ATTEMPT_DENIED')
    need(re.fullmatch(r'[A-Za-z0-9-]{1,48}',ATTEMPT) is not None, 'ATTEMPT_ID')
    need(re.fullmatch(r'[0-9a-f]{40}',SOURCE_COMMIT) is not None, 'SOURCE_COMMIT')
    need(re.fullmatch(r'[0-9a-f]{64}',RUNNER_SHA256) is not None, 'RUNNER_HASH')
    need(os.geteuid()==0 and os.environ.get('GITHUB_ACTIONS')=='true' and
         os.environ.get('GITHUB_REPOSITORY')==EXPECTED_REPO and os.environ.get('GITHUB_RUN_ATTEMPT')=='1' and
         os.environ.get('GITHUB_WORKFLOW_REF')==WORKFLOW_REF and os.environ.get('GITHUB_EVENT_NAME')=='push' and
         os.environ.get('RUNNER_OS')=='Linux' and os.environ.get('RUNNER_ARCH')=='X64' and
         os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted', 'NATIVE_OWNER_BINDING')
    run=os.environ.get('GITHUB_RUN_ID','')
    need(re.fullmatch(r'\d+',run) is not None, 'RUN_ID')
    # The future wrapper is checked out separately from the frozen source tree,
    # so its SOURCE_COMMIT pin does not refer to its own containing commit.
    workspace=pathlib.Path(os.environ.get('GITHUB_WORKSPACE',''))
    need(workspace.is_absolute() and workspace.resolve(strict=True)==workspace and workspace.is_dir(),'WORKSPACE_IDENTITY')
    checkout=workspace/'t1-source'
    need(checkout.resolve(strict=True)==checkout and checkout.is_dir(),'SOURCE_CHECKOUT_IDENTITY')
    need(subprocess.check_output(['git','-c','safe.directory='+str(checkout),'-C',str(checkout),'rev-parse','HEAD'],text=True,timeout=5).strip()==SOURCE_COMMIT,'SOURCE_HEAD')
    need(subprocess.check_output(['git','-c','safe.directory='+str(checkout),'-C',str(checkout),'rev-parse','HEAD^{tree}'],text=True,timeout=5).strip()==SOURCE_TREE,'SOURCE_TREE')
    root=checkout/'experiments/ts-ee-pg-native-transport-20261208-001/raw-two-rule-native-a005-source'
    need(root.resolve(strict=True)==root and root.is_dir(),'SOURCE_DIRECTORY_IDENTITY')
    need({p.name for p in root.iterdir()}=={'runner_source_only.py','checks.py','raw_cleanup.py'},'SOURCE_DIRECTORY_WRITE_SET')
    runner=root/'runner_source_only.py'; checks=root/'checks.py'; raw=root/'raw_cleanup.py'
    for p,h in ((runner,RUNNER_SHA256),(checks,CHECKS_SHA256),(raw,RAW_SHA256)):
        s=p.lstat()
        need(stat.S_ISREG(s.st_mode) and hashlib.sha256(p.read_bytes()).hexdigest()==h,'SOURCE_FILE_IDENTITY')
        compile(p.read_bytes(),str(p),'exec')
    temp=pathlib.Path(os.environ.get('RUNNER_TEMP',''))
    need(temp.is_absolute() and temp.resolve(strict=True)==temp and temp.is_dir(),'RUNNER_TEMP_IDENTITY')
    path=temp/('attendance-t1-anonymous-'+run)
    need(absent(path),'CONFIG_COLLISION')
    probe=checkout/'experiments/ts-ee-pg-native-transport-20261208-001/raw-two-rule-native-a005-qualification/probe.py'
    need(probe.resolve(strict=True)==probe and stat.S_ISREG(probe.lstat().st_mode) and
         hashlib.sha256(probe.read_bytes()).hexdigest()==QUALIFICATION_SHA256,'QUAL_PROBE_IDENTITY')
    compile(probe.read_bytes(),str(probe),'exec')
    return runner,path,probe,verify_effective_toolchain()

def qualification_host_snapshot():
    def cmd(*args):
        v=subprocess.check_output(args,timeout=8)
        need(len(v)<=1048576,'QUAL_HOST_EVIDENCE_LIMIT')
        return v.decode('utf-8')
    fw={name:'\n'.join(re.sub(r'\[\d+:\d+\]$','[0:0]',line) for line in cmd(name).splitlines()
        if line.startswith(('*',':','-A ','COMMIT'))) for name in ('iptables-save','ip6tables-save')}
    def normalize(value):
        if isinstance(value,list):return [normalize(v) for v in value]
        if isinstance(value,dict):
            result={k:normalize(v) for k,v in value.items()}
            c=result.get('counter')
            if isinstance(c,dict) and set(c)=={'packets','bytes'} and all(type(x) is int and x>=0 for x in c.values()):
                result['counter']={'packets':0,'bytes':0}
            return result
        return value
    doc=json.loads(cmd('nft','-j','-a','list','ruleset'))
    need(isinstance(doc,dict) and isinstance(doc.get('nftables'),list),'QUAL_HOST_NATIVE_FORMAT')
    return {**{name:hashlib.sha256(data.encode()).hexdigest() for name,data in fw.items()},
            'native':hashlib.sha256(json.dumps(normalize(doc),sort_keys=True,separators=(',',':')).encode()).hexdigest()}

QUAL_RECEIPT_LIMIT=65536

def validate_qualification_receipt(data,identity,pid,nonce):
    # Only the original child's bounded, private stdout pipe; never workflow-log grep.
    need(0<len(data)<=QUAL_RECEIPT_LIMIT and data.endswith(b'\n'),'QUAL_RECEIPT_FRAMING')
    def unique(pairs):
        d={}
        for k,v in pairs:
            need(k not in d,'QUAL_RECEIPT_DUPLICATE_KEY')
            d[k]=v
        return d
    def bad_constant(value):raise RuntimeError('QUAL_RECEIPT_NONFINITE')
    rows=[json.loads(line,object_pairs_hook=unique,parse_constant=bad_constant)
          for line in data.decode('utf-8','strict').splitlines()]
    kinds=['SHAPE_PREFLIGHT_PASS','SHAPE_OBSERVATION','SHAPE_OBSERVATION','QUAL_SHAPE_PASS',
           'QUAL_BATCH_REJECT','QUAL_OCCUPIED_DENIAL_PASS','QUAL_EMPTY_PASS','QUAL_BATCH_REJECT',
           'QUAL_STALE_DENIAL_PASS','QUAL_RESTORE_INTENT','QUAL_RAW_BATCH_ACK','QUAL_CHILD_TERMINAL']
    need(all(isinstance(row,dict) for row in rows) and
         [row.get('kind') for row in rows]==kinds,'QUAL_RECEIPT_SEQUENCE')
    binding={'attempt':ATTEMPT,'run_id':os.environ['GITHUB_RUN_ID'],'run_attempt':'1',
             'nonce':nonce,'source_commit':SOURCE_COMMIT,'source_tree':SOURCE_TREE,
             'probe_sha256':QUALIFICATION_SHA256,'adapter_sha256':RAW_SHA256,'checks_sha256':CHECKS_SHA256,
             'pid':pid,'host_namespace':identity['namespace'],'boot_identity':identity['boot_id'],
             'kernel_release':identity['kernel']}
    for row in rows:
        need(all(type(row.get(k)) is type(v) and row.get(k)==v for k,v in binding.items()),
             'QUAL_RECEIPT_OWNER')
    pre,o1,o2,shape,reject1,occupied,empty,reject2,stale,restore,ack,terminal=rows
    ns=pre.get('namespace')
    need(isinstance(ns,str) and re.fullmatch(r'net:\[\d+\]',ns) is not None and
         ns!=identity['namespace'],'QUAL_RECEIPT_PRIVATE_NAMESPACE')
    for row in (pre,o1,o2,shape,occupied,empty,stale,restore,ack,terminal):
        need(row.get('namespace')==ns,'QUAL_RECEIPT_NAMESPACE_DRIFT')
    expected_tools={k:{'path':identity['tools'][k]['real'],'sha256':identity['tools'][k]['sha256']}
                    for k in ('iptables','ip6tables','iptables-save','ip6tables-save','nft')}
    need(pre.get('host')==identity['namespace'] and pre.get('kernel')==identity['kernel'] and
         pre.get('nft')==identity['tools']['nft']['version'] and
         pre.get('iptables')==identity['tools']['iptables']['version'] and
         pre.get('executables')==expected_tools,'QUAL_RECEIPT_TOOLCHAIN')
    def positive(v):return type(v) is int and v>0
    need(o1==o2 and positive(o1.get('generation')) and
         o1.get('counts')=={'loopback':1,'direct':1} and o1.get('canonical_sha256')==[
         '01d563c21749de36060651595bb955f862ac2d548391dfce58d97658519403e1',
         '241b0fc6e0dfb03ba676f637d9add27ea066e3f1fce84c13a290b30f7408ece7'],
         'QUAL_RECEIPT_STABLE_SHAPE')
    objects=o1.get('normalized_objects')
    need(isinstance(objects,list) and len(objects)==4 and all(isinstance(x,dict) and len(x)==1 for x in objects),
         'QUAL_RECEIPT_OBJECTS')
    enc=json.dumps(objects,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
    need(len(enc)<=16384 and hashlib.sha256(enc).hexdigest()==o1.get('normalized_sha256'),
         'QUAL_RECEIPT_OBJECT_DIGEST')
    need([next(iter(x)) for x in objects]==['table','chain','rule','rule'],
         'QUAL_RECEIPT_OBJECT_ORDER')
    table,chain=shape.get('table'),shape.get('chain')
    handles=shape.get('rule_handles')
    need(positive(table) and positive(chain) and isinstance(handles,list) and len(handles)==2 and
         all(positive(x) for x in handles) and len(set(handles))==2 and
         objects[0]['table'].get('handle')==table and objects[1]['chain'].get('handle')==chain and
         [x['rule'].get('handle') for x in objects[2:]]==handles and
         shape.get('kernel')==identity['kernel'],'QUAL_RECEIPT_BIRTH')
    need(reject1.get('error')==16 and occupied.get('error')==16 and occupied.get('unchanged') is True and
         occupied.get('generation')==o1['generation'],'QUAL_RECEIPT_OCCUPIED')
    need(empty.get('table')==table and empty.get('chain')==chain and positive(empty.get('generation')),
         'QUAL_RECEIPT_EMPTY')
    need(reject2.get('error')==85 and stale.get('error')==85 and stale.get('unchanged') is True and
         stale.get('stale')==empty['generation'] and positive(stale.get('current')) and
         stale['current']!=stale['stale'],'QUAL_RECEIPT_STALE')
    need(restore.get('table')==table and restore.get('chain')==chain and positive(restore.get('generation')) and
         ack.get('table')==table and ack.get('chain')==chain and ack.get('generation')==restore['generation'] and
         ack.get('acks')=={'11':0,'12':0,'13':0},'QUAL_RECEIPT_ACK')
    empty_hash=hashlib.sha256(b'').hexdigest()
    need(terminal.get('status')=='PASS' and terminal.get('kernel')==identity['kernel'] and
         terminal.get('boot_id')==identity['boot_id'] and terminal.get('native_empty') is True and
         terminal.get('canonical_hashes')=={'iptables-save':empty_hash,'ip6tables-save':empty_hash} and
         terminal.get('Product_effect')=='NONE','QUAL_RECEIPT_PRIVATE_RESTORATION')
    return rows,ns

def qualify_once(probe,identity):
    child=None;intent=False;joined=False;rc=None;failure=None;before=None;after=None
    post_before=False;post_after=False;witness=False;private_ns=None
    data=bytearray();eof=False;interrupted=[]
    nonce=secrets.token_hex(32)
    def observe_signal(sig,frame):interrupted.append(sig)
    old_term=signal.signal(signal.SIGTERM,observe_signal)
    old_int=signal.signal(signal.SIGINT,observe_signal)
    try:
        need(verify_effective_toolchain()==identity,'QUAL_PRE_IDENTITY_DRIFT')
        before=qualification_host_snapshot()
        need(verify_effective_toolchain()==identity,'QUAL_PRE_READBACK_IDENTITY_DRIFT')
        need(hashlib.sha256(probe.read_bytes()).hexdigest()==QUALIFICATION_SHA256,'QUAL_PRE_PROBE_DRIFT')
        need(not interrupted,'QUAL_INTERRUPTED_BEFORE_LAUNCH')
        emit('QUAL_LAUNCH_INTENT',probe_sha256=QUALIFICATION_SHA256,host=identity['namespace'],
             kernel=identity['kernel'],boot_id=identity['boot_id'],nonce=nonce)
        intent=True
        child=subprocess.Popen(['/usr/bin/unshare','--net','--',sys.executable,'-I','-B',
             str(probe),'--child',identity['namespace'],identity['kernel'],identity['boot_id'],nonce,
             SOURCE_COMMIT,SOURCE_TREE],start_new_session=True,stdout=subprocess.PIPE)
        import time
        deadline=time.monotonic()+90
        fd=child.stdout.fileno()
        os.set_blocking(fd,False)
        while not eof or child.poll() is None:
            remaining=deadline-time.monotonic()
            need(not interrupted and remaining>0,'QUAL_INTERRUPTED_OR_TIMEOUT')
            if eof:
                try:child.wait(timeout=min(remaining,0.25))
                except subprocess.TimeoutExpired:pass
                continue
            ready,_,_=select.select([fd],[],[],min(remaining,0.25))
            if ready:
                try:chunk=os.read(fd,min(8192,QUAL_RECEIPT_LIMIT+1-len(data)))
                except BlockingIOError:continue
                if not chunk:eof=True
                else:
                    data.extend(chunk)
                    need(len(data)<=QUAL_RECEIPT_LIMIT,'QUAL_RECEIPT_LIMIT')
        rc=joined_child_group_absent(child);joined=True
        need(rc==0 and not interrupted and eof,'QUAL_CHILD_NOT_PASS')
        rows,private_ns=validate_qualification_receipt(bytes(data),identity,child.pid,nonce)
        witness=True
        for row in rows:emit('QUAL_CHILD_WITNESS',record=row)
        emit('QUAL_RECEIPT_VALIDATED',receipt_sha256=hashlib.sha256(data).hexdigest(),
             receipt_bytes=len(data),private_namespace=private_ns,nonce=nonce,pid=child.pid)
    except BaseException as e:
        failure=str(e)
    finally:
        if child is not None:
            if child.stdout is not None:child.stdout.close()
            if not joined:
                try:
                    if child.poll() is None:
                        os.killpg(child.pid,signal.SIGTERM)
                        try:child.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=5)
                    rc=joined_child_group_absent(child);joined=True
                except BaseException as e:
                    failure=(failure or '')+';QUAL_JOIN_UNKNOWN:'+str(e)
        # Both sides of the post-readback must retain the same effective identity.
        # A matching digest obtained under an unverified identity cannot settle an effect.
        try:
            post_before=verify_effective_toolchain()==identity
            need(post_before,'QUAL_POST_IDENTITY_DRIFT_BEFORE_READBACK')
            if before is not None:after=qualification_host_snapshot()
            post_after=verify_effective_toolchain()==identity
            need(post_after,'QUAL_POST_IDENTITY_DRIFT_AFTER_READBACK')
        except BaseException as e:
            failure=(failure or '')+';QUAL_POST_READBACK:'+str(e)
        signal.signal(signal.SIGTERM,old_term);signal.signal(signal.SIGINT,old_int)
    equal=before is not None and before==after
    competent=post_before and post_after and equal
    if not intent:status='BLOCKED_PRECONDITION';effect='NONE'
    elif not joined or not competent or not witness or rc!=0 or failure or interrupted:
        status='STOP_RECONCILE_UNKNOWN';effect='UNKNOWN'
    else:status='PASS';effect='PRIVATE_RESTORATION_ATTESTED_SCOPED'
    emit('QUAL_HOST_TERMINAL',status=status,reason=failure,child_exit=rc,child_group_absent=joined,
         host_before=before,host_after=after,host_equal=equal,identity_before_readback=post_before,
         identity_after_readback=post_after,readback_competent=competent,receipt_validated=witness,
         receipt_eof=eof,receipt_bytes=len(data),receipt_sha256=hashlib.sha256(data).hexdigest(),
         private_namespace=private_ns,qualification_effect=effect,
         anonymous_namespace_no_persistent_binding=True,config_effect='NONE',native_effect='NONE',Product_effect='NONE')
    return status

def main():
    # No creation, import of runner, or privilege effects before exact binding.
    try:
        runner,config,probe,effective_identity=validate_binding()
    except BaseException as e:
        emit('WRAPPER_TERMINAL',status='BLOCKED_PRECONDITION',reason=str(e),config_effect='NONE',native_effect='NONE',Product_effect='NONE')
        return 2
    qual=qualify_once(probe,effective_identity)
    if qual!='PASS':
        emit('WRAPPER_TERMINAL',status=qual,reason='SAME_VM_QUALIFICATION_NOT_PASS',
             qualification_status=qual,config_effect='NONE',native_effect='NONE',Product_effect='NONE')
        return 2 if qual=='BLOCKED_PRECONDITION' else 1
    try:
        need(verify_effective_toolchain()==effective_identity,'QUAL_POST_IDENTITY_DRIFT')
    except BaseException as e:
        emit('WRAPPER_TERMINAL',status='STOP_RECONCILE_UNKNOWN',reason=str(e),
             qualification_status='IDENTITY_LOST',qualification_effect='UNKNOWN',
             config_effect='NONE',native_effect='NONE',Product_effect='NONE')
        return 1
    if not absent(config):
        emit('WRAPPER_TERMINAL',status='BLOCKED_PRECONDITION',reason='CONFIG_COLLISION',
             qualification_status='PASS',config_effect='NONE',native_effect='NONE',Product_effect='NONE')
        return 2
    emit('SAME_VM_CAPABILITY_PASS',kernel=effective_identity['kernel'],boot_id=effective_identity['boot_id'],
         namespace=effective_identity['namespace'],probe_sha256=QUALIFICATION_SHA256)
    recorded=None
    config_effect='UNKNOWN'
    native_effect='NONE'
    native_status=None
    qualification_identity_lost=False
    child=None
    launch_intent=False
    joined=False
    failure=None
    cleanup_error=None
    config_retained=False
    config_absent=None
    # The child owns fixture reconciliation; wrapper owns only its config root.
    # Do not turn a missing child terminal receipt into an absence claim.
    interrupted=[]
    def observe_signal(sig, frame):
        interrupted.append(sig)
    old_term=signal.signal(signal.SIGTERM,observe_signal)
    old_int=signal.signal(signal.SIGINT,observe_signal)
    try:
        emit('CONFIG_CREATE_INTENT',name=config.name)
        config.mkdir(mode=0o700,exist_ok=False)
        recorded=identity(config)
        need(not any(config.iterdir()),'CONFIG_NOT_EMPTY')
        config_effect='CONFIRMED'
        need(not interrupted,'INTERRUPTED_BEFORE_CHILD')
        try:
            need(verify_effective_toolchain()==effective_identity,'QUAL_PRE_NATIVE_IDENTITY_DRIFT')
        except BaseException:
            qualification_identity_lost=True
            raise
        need(not interrupted,'INTERRUPTED_BEFORE_NATIVE_LAUNCH')
        keys=('GITHUB_ACTIONS','GITHUB_REPOSITORY','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','RUNNER_OS','RUNNER_ARCH')
        env={k:os.environ[k] for k in keys}
        env.update(PATH=CHILD_PATH,HOME='/root',LC_ALL='C.UTF-8',PYTHONDONTWRITEBYTECODE='1',DOCKER_CONFIG=str(config))
        env['T1_BOUND_ATTEMPT']=ATTEMPT
        # Direct script imports only its pinned sibling checks.py and raw_cleanup.py;
        # the owner workflow must freeze the containing directory and sanitize the environment.
        native_effect='UNKNOWN'
        launch_intent=True
        emit('NATIVE_CHILD_INTENT',source_sha256=RUNNER_SHA256,raw_sha256=RAW_SHA256,
             checks_sha256=CHECKS_SHA256,source_commit=SOURCE_COMMIT,source_tree=SOURCE_TREE,
             namespace=os.readlink('/proc/self/ns/net'))
        child=subprocess.Popen([sys.executable,'-B',str(runner)],cwd=str(runner.parent),env=env,
                               start_new_session=True)
        p=child
        # Join original child; on signal request its own bounded SIGTERM cleanup,
        # never start another child or guess fixture IDs.
        import time
        end=time.monotonic()+540
        term_sent=False
        while p.poll() is None:
            if interrupted or time.monotonic()>=end:
                if not term_sent:
                    p.terminate()
                    term_sent=True
                    end=time.monotonic()+30
                elif time.monotonic()>=end:
                    p.kill()
                    p.wait(timeout=5)
                    raise RuntimeError('NATIVE_CHILD_JOIN_TIMEOUT')
            try:p.wait(timeout=1)
            except subprocess.TimeoutExpired:pass
        native_status=joined_child_group_absent(p)
        joined=True
        native_effect='CHILD_EXIT_AND_GROUP_ABSENCE_OBSERVED'
        if term_sent or interrupted:
            raise RuntimeError('INTERRUPTED_NATIVE_CHILD')
        need(native_status==0,'NATIVE_CHILD_NONZERO')
    except BaseException as e:
        failure=str(e)
    finally:
        # If observation/termination failed, perform at most one bounded
        # same-child terminal observation. Never launch or signal another child.
        if launch_intent and not joined and child is not None:
            try:
                native_status=joined_child_group_absent(child)
                joined=True
                native_effect='CHILD_EXIT_AND_GROUP_ABSENCE_OBSERVED'
            except BaseException as e:
                cleanup_error='CHILD_RECONCILIATION_UNKNOWN:'+str(e)
        if not launch_intent or joined:
            try:
                cleanup_config(config,recorded)
                config_absent=absent(config)
                need(config_absent,'CONFIG_RESIDUAL')
            except BaseException as e:
                cleanup_error=str(e)
        else:
            # Even an observed absent path cannot prove a live/unknown child's
            # dependency is safe to release. Preserve exact path and ownership.
            config_retained=True
            cleanup_error=cleanup_error or 'CHILD_LAUNCH_OR_JOIN_UNKNOWN'
            emit('CONFIG_RETAINED',path=str(config),recorded_identity=recorded,
                 launch_intent=launch_intent,child_pid=child.pid if child is not None else None)
        signal.signal(signal.SIGTERM,old_term)
        signal.signal(signal.SIGINT,old_int)
    # A wrapper PASS is never sufficient for native T1 PASS: Control must join
    # the exact child TERMINAL, all required native markers, and provider status.
    cleanup_ok=cleanup_error is None and config_absent is True and (not launch_intent or joined)
    status='WRAPPER_PASS_REQUIRES_CHILD_RECEIPT' if not failure and cleanup_ok and not interrupted else 'STOP_RECONCILE_UNKNOWN'
    emit('WRAPPER_TERMINAL',status=status,reason=failure,config_effect=config_effect,config_absent=config_absent,
         config_retained=config_retained,config_path=str(config),config_identity=recorded,
         child_launch_intent=launch_intent,child_joined_group_absent=joined,
         config_cleanup_error=cleanup_error,native_effect=native_effect,native_exit=native_status,
         qualification_effect='UNKNOWN' if qualification_identity_lost else 'PRIVATE_RESTORATION_ATTESTED_SCOPED',Product_effect='NONE')
    return 0 if status=='WRAPPER_PASS_REQUIRES_CHILD_RECEIPT' else 1


if __name__=='__main__':
    sys.exit(main())
