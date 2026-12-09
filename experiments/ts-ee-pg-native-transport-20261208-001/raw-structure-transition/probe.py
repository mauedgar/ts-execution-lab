"""Distinct raw transition witness in an anonymous network namespace only."""
import hashlib,json,os,re,subprocess,sys

def need(x,c):
    if not x:raise RuntimeError(c)

def cmd(*a):
    p=subprocess.run(a,capture_output=True,text=True,timeout=8)
    need(p.returncode==0,'COMMAND_FAILED '+a[0]+' '+str(p.returncode))
    return p.stdout.strip()

def emit(kind,**k):
    print(json.dumps(dict(kind=kind,run_id=os.environ['GITHUB_RUN_ID'],**k),sort_keys=True),flush=True)

def save():
    return {t:'\n'.join(re.sub(r'\[\d+:\d+\]$','[0:0]',l) for l in cmd(t).splitlines()
             if l.startswith(('*',':','-A ','COMMIT'))) for t in ('iptables-save','ip6tables-save')}

def hashes(s):
    return {k:hashlib.sha256(v.encode()).hexdigest() for k,v in s.items()}

def observe(label):
    s=save()
    n=[x for x in json.loads(cmd('nft','-j','-a','list','ruleset'))['nftables'] if 'metainfo' not in x]
    # Only anonymous namespace data is emitted, before any assertion.
    emit('RAW_TRANSITION',phase=label,save=s,objects=n)
    return s,n

def exact_empty_raw(s,n):
    # Record order is observed, not assumed; final restoration still exact.
    lines=s['iptables-save'].splitlines()
    need(s['ip6tables-save']=='' and len(lines)==4 and lines[0]=='*raw' and lines[-1]=='COMMIT'
         and set(lines[1:3])=={':PREROUTING ACCEPT [0:0]',':OUTPUT ACCEPT [0:0]'},'RAW_SAVE_SHAPE')
    need(len(n)==3 and sum('table' in x for x in n)==1 and sum('chain' in x for x in n)==2,'RAW_OBJECT_SET')
    tab=next(x['table'] for x in n if 'table' in x)
    need(tab['family']=='ip' and tab['name']=='raw' and type(tab.get('handle')) is int,'RAW_TABLE_ID')
    ch={x['chain']['name']:x['chain'] for x in n if 'chain' in x}
    need(set(ch)=={'PREROUTING','OUTPUT'},'RAW_CHAIN_NAMES')
    for name,hook in [('PREROUTING','prerouting'),('OUTPUT','output')]:
        c=ch[name]
        need(c['family']=='ip' and c['table']=='raw' and c['type']=='filter' and c['hook']==hook and c['prio']==-300 and c['policy']=='accept','RAW_CHAIN_SEMANTICS')
    return tab['handle']

def child(host):
    own=os.readlink('/proc/self/ns/net')
    need(os.geteuid()==0 and own!=host,'ISOLATION')
    need([x['ifname'] for x in json.loads(cmd('ip','-j','link','show'))]==['lo'],'NONEMPTY_NAMESPACE')
    need(cmd('iptables','--version')=='iptables v1.8.10 (nf_tables)' and cmd('ip6tables','--version')=='ip6tables v1.8.10 (nf_tables)','BACKEND')
    base,initial=observe('initial')
    need(base=={'iptables-save':'','ip6tables-save':''} and initial==[],'INITIAL_NOT_EMPTY')
    cmd('iptables','-w','-t','raw','-S')
    listed,ln=observe('after-list')
    if listed!=base or ln!=initial:
        exact_empty_raw(listed,ln)
    # First real rule creation (not merely listing); no packets are sent.
    emit('OWN_RULE_INSERT_INTENT')
    cmd('iptables','-w','-t','raw','-A','OUTPUT','-m','comment','--comment','attendance-t1-private-raw-probe','-j','ACCEPT')
    active,an=observe('after-insert')
    try:exact_empty_raw(active,an)
    except RuntimeError:emit('NONEMPTY_RESTORE_GUARD_DENIED')
    else:raise RuntimeError('NONEMPTY_RESTORE_GUARD_ACCEPTED')
    need(sum('rule' in x for x in an)==1 and sum('attendance-t1-private-raw-probe' in x for x in active['iptables-save'].splitlines())==1,'OWN_RULE_WITNESS')
    cmd('iptables','-w','-t','raw','-D','OUTPUT','-m','comment','--comment','attendance-t1-private-raw-probe','-j','ACCEPT')
    empty,en=observe('after-delete-own-rule')
    handle=exact_empty_raw(empty,en)
    check,cn=observe('before-table-restore')
    need(check==empty and cn==en and exact_empty_raw(check,cn)==handle and os.readlink('/proc/self/ns/net')==own and own!=host,'RESTORE_PRECONDITION')
    emit('RAW_RESTORE_INTENT',table_handle=handle)
    cmd('nft','delete','table','ip','raw')
    final,fn=observe('final')
    need(final==base and fn==initial,'RESTORE_NOT_EXACT')
    emit('RAW_TRANSITION_TERMINAL',status='PASS',namespace=own,list_effect='NONE' if listed==base and ln==initial else 'CONFIRMED',hashes=hashes(final))

def main():
    need(os.geteuid()==0 and os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_REPOSITORY')=='mauedgar/ts-execution-lab' and os.environ.get('GITHUB_RUN_ATTEMPT')=='1','OWNER')
    host=os.readlink('/proc/self/ns/net')
    before=save();result=None
    try:result=subprocess.run(['unshare','--net','--',sys.executable,'-I','-B',__file__,'--child',host],timeout=60)
    finally:
        after=save()
        emit('HOST_TERMINAL',status='PASS' if result is not None and result.returncode==0 and before==after else 'STOP_RECONCILE_UNKNOWN',before=hashes(before),after=hashes(after),child_exit=None if result is None else result.returncode,Product_effect='NONE')
    need(result.returncode==0 and before==after,'TRANSITION_FAILED')
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--child':child(sys.argv[2])
    elif len(sys.argv)==1:main()
    else:raise SystemExit(2)
