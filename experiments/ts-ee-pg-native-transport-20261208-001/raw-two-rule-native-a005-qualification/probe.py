"""NONPRODUCT: same-VM capability witness in a fresh anonymous private netns only.
No Docker, PostgreSQL, Product data, or host mutation. Launched by the pinned owner wrapper.
"""
import errno,hashlib,importlib.util,json,os,pathlib,re,subprocess,sys
ATTEMPT='ATTENDANCE-C010-T1-HOSTED-A005'
REPO='mauedgar/ts-execution-lab'
WF='mauedgar/ts-execution-lab/.github/workflows/ts-ee-pg-t1-capability-native-a005-20261215.yml@refs/heads/experiment/ts-ee-pg-transport-preflight-20261208-001'
ROOT=pathlib.Path(__file__).resolve().parent.parent/'raw-two-rule-native-a005-source'
PINS={'raw_cleanup.py':'131e91b9cf9317bb5e69eef28999de5d260c4064f4edfd57f6f8f67fbeaa06b6','checks.py':'ddfe552168b0147aa89fb170815f24a16804fd70aa294603b307043539b92b43'}
BR,PG,PORT='tst1pg0','172.30.250.2',5432
WITNESS_BINDING={}
def need(ok,reason):
    if not ok:raise RuntimeError(reason)
def emit(kind,**fields):
    print(json.dumps(dict(kind=kind,attempt=ATTEMPT,run_id=os.environ.get('GITHUB_RUN_ID'),run_attempt=os.environ.get('GITHUB_RUN_ATTEMPT'),**WITNESS_BINDING,**fields),sort_keys=True),flush=True)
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
def child(host,kernel,boot,nonce,source_commit,source_tree):
    need(re.fullmatch(r'[0-9a-f]{64}',nonce) is not None and
         re.fullmatch(r'[0-9a-f]{40}',source_commit) is not None and
         re.fullmatch(r'[0-9a-f]{40}',source_tree) is not None,'RECEIPT_BINDING')
    WITNESS_BINDING.update(nonce=nonce,source_commit=source_commit,source_tree=source_tree,
         probe_sha256=sha(pathlib.Path(__file__).read_bytes()),adapter_sha256=PINS['raw_cleanup.py'],
         checks_sha256=PINS['checks.py'],pid=os.getpid(),host_namespace=host,
         boot_identity=boot,kernel_release=kernel)
    owner();own=os.readlink('/proc/self/ns/net')
    need(own!=host and re.fullmatch(r'net:\[\d+\]',own) is not None,'NAMESPACE')
    need(os.uname().release==kernel and pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip()==boot,'VM_IDENTITY')
    def scope():
        need(os.geteuid()==0 and os.readlink('/proc/self/ns/net')==own and own!=host,'PRIVATE_SCOPE_LOST')
    scope()
    need([x['ifname'] for x in json.loads(cmd('ip','-j','link','show'))]==['lo'],'LINKS')
    need(cmd('iptables','--version')=='iptables v1.8.10 (nf_tables)' and
         cmd('ip6tables','--version')=='ip6tables v1.8.10 (nf_tables)','BACKEND')
    nft=cmd('nft','--version');need(nft.startswith('nftables v1.0.9 '),'NFT_VERSION')
    import shutil
    paths={t:os.path.realpath(shutil.which(t) or '') for t in ('iptables','ip6tables','iptables-save','ip6tables-save','nft')}
    need(len({paths[t] for t in ('iptables','ip6tables','iptables-save','ip6tables-save')})==1 and
         os.path.basename(paths['iptables'])=='xtables-nft-multi','BACKEND_PATH')
    m=load('raw_cleanup');checks=load('checks')
    need(all(sha(pathlib.Path(paths[t]).read_bytes())==('3f1c21553e62716ef1abfcf31f51ff94eb73ff4234a6653bac754a42f936d1c7' if t=='nft' else 'a1610dd70bb5ab04180671280df65b0077b680b627c0b6c51480b327732a762d') for t in paths),'TOOL_HASH')
    base=save()
    need(base=={'iptables-save':'','ip6tables-save':''},'INITIAL_CANONICAL')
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
    emit('QUAL_SHAPE_PASS',namespace=own,rule_handles=b1['rule_handles'],table=b1['table']['handle'],chain=b1['chain']['handle'],kernel=kernel)
    def native():
        return [x for x in json.loads(cmd('nft','-j','-a','list','ruleset'))['nftables'] if 'metainfo' not in x]
    def stable():
        scope()
        g=m.generation();fw=save();objects=native()
        need(m.generation()==g,'QUAL_GENERATION_DRIFT')
        return g,fw,objects
    table,chain=b1['table']['handle'],b1['chain']['handle']
    def batch(g):
        scope()
        return m.guarded_batch(own,os.environ['GITHUB_RUN_ID'],ATTEMPT,
            lambda kind,**fields:emit('QUAL_'+kind,**fields),g,table,chain)
    g,fw,objects=stable()
    need(g==g2 and m.capture_active({'nftables':objects},fw['iptables-save'],BR,PG,PORT,
         {'loopback':1,'direct':1})==b1,'QUAL_ACTIVE_DRIFT')
    need(batch(g)==errno.EBUSY,'QUAL_OCCUPIED_NOT_EBUSY')
    need(stable()==(g,fw,objects),'QUAL_OCCUPIED_CHANGED')
    emit('QUAL_OCCUPIED_DENIAL_PASS',namespace=own,error=errno.EBUSY,generation=g,unchanged=True)
    for address,iface in (('127.0.0.1','lo'),(PG,BR)):
        scope()
        cmd('iptables','-w','-t','raw','-D','PREROUTING','-p','tcp','-d',address,'--dport',str(PORT),'!','-i',iface,'-j','DROP')
    stale,empty,empty_native=stable()
    need(m.validate_empty_residual(base,empty,empty_native,b1)==(table,chain),'QUAL_EMPTY_IDENTITY')
    emit('QUAL_EMPTY_PASS',namespace=own,generation=stale,table=table,chain=chain)
    scope()
    cmd('nft','add','table','ip','attendance_genid_probe')
    current,fw,objects=stable()
    need(current!=stale,'QUAL_STALE_NOT_DISTINCT')
    need(batch(stale)==85,'QUAL_STALE_NOT_ERESTART')
    need(stable()==(current,fw,objects),'QUAL_STALE_CHANGED')
    emit('QUAL_STALE_DENIAL_PASS',namespace=own,error=85,stale=stale,current=current,unchanged=True)
    scope()
    cmd('nft','delete','table','ip','attendance_genid_probe')
    g,fw,objects=stable()
    need(fw==empty and objects==empty_native and
         m.validate_empty_residual(base,fw,objects,b1)==(table,chain),'QUAL_RESTORE_PRECONDITION')
    emit('QUAL_RESTORE_INTENT',namespace=own,generation=g,table=table,chain=chain)
    need(batch(g)==0,'QUAL_RESTORE_REJECTED')
    _,fw,objects=stable()
    need(fw==base and objects==[],'QUAL_RESTORE_POSTCONDITION')
    emit('QUAL_CHILD_TERMINAL',status='PASS',namespace=own,kernel=kernel,boot_id=boot,
         canonical_hashes=hashes(fw),native_empty=True,Product_effect='NONE')
if __name__=='__main__':
    if len(sys.argv)!=8 or sys.argv[1]!='--child':sys.exit(2)
    try:child(*sys.argv[2:])
    except BaseException as e:
        emit('QUAL_CHILD_TERMINAL',status='FAIL',reason=str(e)[:200],namespace=os.readlink('/proc/self/ns/net'),Product_effect='NONE')
        sys.exit(1)
