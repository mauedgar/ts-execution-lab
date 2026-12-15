"""NONPRODUCT: exact two-rule serializer qualification, anonymous private netns only."""
import hashlib,importlib.util,json,os,pathlib,re,signal,subprocess,sys
ATTEMPT='ATTENDANCE-C010-T1-ISOLATED-NATIVE-SHAPE-20261215-001'
REPO='mauedgar/ts-execution-lab'
WF='mauedgar/ts-execution-lab/.github/workflows/ts-ee-pg-t1-isolated-native-shape-20261215.yml@refs/heads/experiment/ts-ee-pg-transport-preflight-20261208-001'
ROOT=pathlib.Path(__file__).resolve().parent.parent/'raw-two-rule-residual-source'
PINS={'raw_cleanup.py':'131e91b9cf9317bb5e69eef28999de5d260c4064f4edfd57f6f8f67fbeaa06b6','checks.py':'ddfe552168b0147aa89fb170815f24a16804fd70aa294603b307043539b92b43'}
BR,PG,PORT='tst1pg0','172.30.250.2',5432
def need(ok,reason):
    if not ok:raise RuntimeError(reason)
def emit(kind,**fields):
    print(json.dumps(dict(kind=kind,attempt=ATTEMPT,run_id=os.environ.get('GITHUB_RUN_ID'),run_attempt=os.environ.get('GITHUB_RUN_ATTEMPT'),**fields),sort_keys=True),flush=True)
def sha(data):return hashlib.sha256(data).hexdigest()
def cmd(*args):
    p=subprocess.run(args,capture_output=True,text=True,timeout=8)
    need(p.returncode==0,'COMMAND_FAILED '+args[0]+' '+str(p.returncode))
    return p.stdout.strip()
def save():
    return {t:'\n'.join(re.sub(r'\[\d+:\d+\]$','[0:0]',l) for l in cmd(t).splitlines()
            if l.startswith(('*',':','-A ','COMMIT'))) for t in ('iptables-save','ip6tables-save')}
def hashes(d):return {k:sha(v.encode()) for k,v in d.items()}
def load(name):
    p=ROOT/(name+'.py');data=p.read_bytes()
    need(not p.is_symlink() and sha(data)==PINS[p.name],'SOURCE_PIN')
    spec=importlib.util.spec_from_file_location(name,p)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod
def owner():
    need(os.geteuid()==0 and os.environ.get('GITHUB_ACTIONS')=='true' and
         os.environ.get('GITHUB_REPOSITORY')==REPO and os.environ.get('GITHUB_RUN_ATTEMPT')=='1' and
         os.environ.get('GITHUB_EVENT_NAME')=='push' and os.environ.get('GITHUB_WORKFLOW_REF')==WF and
         os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted' and
         os.environ.get('RUNNER_OS')=='Linux' and os.environ.get('RUNNER_ARCH')=='X64' and
         re.fullmatch(r'\d+',os.environ.get('GITHUB_RUN_ID','')) is not None,'OWNER')
def child(host):
    owner();own=os.readlink('/proc/self/ns/net')
    need(own!=host and re.fullmatch(r'net:\[\d+\]',own) is not None,'NAMESPACE')
    need([x['ifname'] for x in json.loads(cmd('ip','-j','link','show'))]==['lo'],'LINKS')
    need(cmd('iptables','--version')=='iptables v1.8.10 (nf_tables)' and
         cmd('ip6tables','--version')=='ip6tables v1.8.10 (nf_tables)','BACKEND')
    nft=cmd('nft','--version');need(nft.startswith('nftables v1.0.9 '),'NFT_VERSION')
    import shutil
    paths={t:os.path.realpath(shutil.which(t) or '') for t in ('iptables','ip6tables','iptables-save','ip6tables-save','nft')}
    need(len({paths[t] for t in ('iptables','ip6tables','iptables-save','ip6tables-save')})==1 and
         os.path.basename(paths['iptables'])=='xtables-nft-multi','BACKEND_PATH')
    m=load('raw_cleanup');checks=load('checks')
    # No mutation protocol is called: disable its entrypoint defensively.
    def denied(*a,**k):raise RuntimeError('RESTORE_FORBIDDEN_IN_DIAGNOSTIC')
    m.guarded_batch=denied
    need(save()=={'iptables-save':'','ip6tables-save':''},'INITIAL_CANONICAL')
    doc=json.loads(cmd('nft','-j','-a','list','ruleset'))
    need(isinstance(doc.get('nftables'),list) and all(set(x)=={'metainfo'} for x in doc['nftables']),'INITIAL_NATIVE')
    emit('SHAPE_PREFLIGHT_PASS',namespace=own,host=host,kernel=cmd('uname','-r'),nft=nft,
         iptables=cmd('iptables','--version'),executables={k:dict(path=v,sha256=sha(pathlib.Path(v).read_bytes())) for k,v in paths.items()})
    # Only the fixed two synthetic rules in an anonymous, otherwise empty namespace.
    for address,iface in (('127.0.0.1','lo'),(PG,BR)):
        need(os.readlink('/proc/self/ns/net')==own and own!=host,'NAMESPACE_CHANGED')
        cmd('iptables','-w','-t','raw','-A','PREROUTING','-p','tcp','-d',address,'--dport',str(PORT),'!','-i',iface,'-j','DROP')
    def observation():
        g=m.generation();canonical=save();counted=cmd('iptables-save','-c')
        d=json.loads(cmd('nft','-j','-a','list','ruleset'))
        need(m.generation()==g,'GENERATION_DRIFT')
        objects=[x for x in d['nftables'] if 'metainfo' not in x]
        raw=m.raw_objects(d);need(objects==raw,'FOREIGN_OBJECT')
        counts={'loopback':len(checks.raw_direct_matches(counted,'lo','127.0.0.1',PORT)),
                'direct':len(checks.raw_direct_matches(counted,BR,PG,PORT))}
        expected=m.expected_active_block(BR,PG,PORT)
        need(canonical=={'iptables-save':expected,'ip6tables-save':''} and counts=={'loopback':1,'direct':1},'CANONICAL_PAIR')
        hs=[sha(l.encode()) for l in expected.splitlines() if l.startswith('-A ')]
        need(hs==['01d563c21749de36060651595bb955f862ac2d548391dfce58d97658519403e1','241b0fc6e0dfb03ba676f637d9add27ea066e3f1fce84c13a290b30f7408ece7'],'A003_HASH')
        # Namespace has only the synthetic fixture. Bound publication and ensure
        # exact object cardinality before any full evidence is emitted.
        need(len(objects)==4 and sum('table' in x for x in objects)==1 and sum('chain' in x for x in objects)==1 and sum('rule' in x for x in objects)==2,'SHAPE_OBJECTS')
        norm=[{'rule':m.normalized_rule(x['rule'])} if 'rule' in x else x for x in objects]
        encoded=json.dumps(norm,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
        need(len(encoded)<=16384,'EVIDENCE_LIMIT')
        emit('SHAPE_OBSERVATION',namespace=own,generation=g,canonical_sha256=hs,counts=counts,
             normalized_sha256=sha(encoded),normalized_objects=norm)
        birth=m.capture_active(d,canonical['iptables-save'],BR,PG,PORT,counts)
        return g,birth
    g1,b1=observation();g2,b2=observation()
    need(g1==g2 and b1==b2,'REPEATED_SHAPE_DRIFT')
    emit('SHAPE_CHILD_TERMINAL',status='PASS_ISOLATED_NATIVE_SHAPE',namespace=own,rule_handles=b1['rule_handles'])
def main():
    owner();host=os.readlink('/proc/self/ns/net');before=save();p=None;rc=None;failure=None;group_absent=False
    try:
        p=subprocess.Popen(['unshare','--net','--',sys.executable,'-I','-B',__file__,'--child',host],start_new_session=True)
        rc=p.wait(timeout=60)
    except BaseException as e:
        failure=type(e).__name__
        if p is not None and p.poll() is None:
            p.terminate()
            try:rc=p.wait(timeout=8)
            except subprocess.TimeoutExpired:
                p.kill();rc=p.wait(timeout=5)
    finally:
        if p is not None and p.poll() is not None:
            try:os.killpg(p.pid,0)
            except ProcessLookupError:group_absent=True
        after=save()
        status='PASS' if rc==0 and group_absent and before==after and failure is None else 'STOP_RECONCILE_UNKNOWN'
        emit('SHAPE_HOST_TERMINAL',status=status,child_exit=rc,child_group_absent=group_absent,
             anonymous_namespace_no_persistent_binding=True,host_before=hashes(before),host_after=hashes(after),
             host_equal=before==after,failure=failure,Product_effect='NONE')
    return 0 if status=='PASS' else 1
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--child':
        try:child(sys.argv[2])
        except BaseException as e:
            emit('SHAPE_CHILD_TERMINAL',status='SHAPE_NOT_QUALIFIED',reason=str(e)[:200],namespace=os.readlink('/proc/self/ns/net'))
            sys.exit(1)
    elif len(sys.argv)==1:sys.exit(main())
    else:sys.exit(2)
