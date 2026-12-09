"""T1 residual-only: private anonymous network namespace, no Docker/PG/traffic."""
import hashlib
import json
import os
import re
import subprocess
import sys

def need(ok,code):
    if not ok:raise RuntimeError(code)

def cmd(*args):
    p=subprocess.run(args,text=True,capture_output=True,timeout=8)
    need(p.returncode==0,'COMMAND_FAILED '+args[0]+' '+str(p.returncode))
    return p.stdout.strip()

def emit(kind,**fields):
    print(json.dumps(dict(kind=kind,run_id=os.environ['GITHUB_RUN_ID'],**fields),sort_keys=True),flush=True)

def snapshot():
    return {t:'\n'.join(re.sub(r'\[\d+:\d+\]$','[0:0]',l) for l in cmd(t).splitlines()
             if l.startswith(('*',':','-A ','COMMIT'))) for t in ('iptables-save','ip6tables-save')}

def hashes(s):
    return {k:hashlib.sha256(v.encode()).hexdigest() for k,v in s.items()}

def child(host):
    own=os.readlink('/proc/self/ns/net')
    need(own!=host and os.geteuid()==0,'ISOLATION_REQUIRED')
    need(json.loads(cmd('ip','-j','link','show'))[0]['ifname']=='lo','LINK_INVENTORY')
    need(len(json.loads(cmd('ip','-j','link','show')))==1,'NONEMPTY_NAMESPACE')
    need(cmd('iptables','--version')=='iptables v1.8.10 (nf_tables)','BACKEND')
    need(cmd('ip6tables','--version')=='ip6tables v1.8.10 (nf_tables)','BACKEND6')
    base=snapshot()
    need(base=={'iptables-save':'','ip6tables-save':''},'INITIAL_FIREWALL_NOT_EMPTY')
    initial=json.loads(cmd('nft','-j','-a','list','ruleset'))['nftables']
    need(len(initial)==1 and 'metainfo' in initial[0],'INITIAL_NFT_NOT_EMPTY')
    emit('RAW_NAMESPACE_BASELINE',namespace=own,hashes=hashes(base))
    # Intentionally initialize only raw in our own empty namespace.
    emit('RAW_INIT_INTENT')
    cmd('iptables','-w','-t','raw','-S')
    observed=snapshot()
    expected='*raw\n:PREROUTING ACCEPT [0:0]\n:OUTPUT ACCEPT [0:0]\nCOMMIT'
    need(observed=={'iptables-save':expected,'ip6tables-save':''},'RAW_INIT_SHAPE_MISMATCH')
    objects=json.loads(cmd('nft','-j','-a','list','ruleset'))['nftables']
    actual=[x for x in objects if 'metainfo' not in x]
    need(len(actual)==3 and sum('table' in x for x in actual)==1 and sum('chain' in x for x in actual)==2,'RAW_OBJECT_SET')
    table=next(x['table'] for x in actual if 'table' in x)
    need(table['family']=='ip' and table['name']=='raw' and type(table.get('handle')) is int,'RAW_TABLE_ID')
    chains={x['chain']['name']:x['chain'] for x in actual if 'chain' in x}
    need(set(chains)=={'PREROUTING','OUTPUT'},'RAW_CHAIN_NAMES')
    for name,hook in [('PREROUTING','prerouting'),('OUTPUT','output')]:
        c=chains[name]
        need(c['family']=='ip' and c['table']=='raw' and c['type']=='filter' and c['hook']==hook and c['prio']==-300 and c['policy']=='accept','RAW_CHAIN_SEMANTICS')
    emit('RAW_INIT_EXACT',hashes=hashes(observed),table_handle=table['handle'])
    # Test guard refuses any different live structure. No foreign object deleted.
    cmd('iptables','-w','-t','raw','-A','OUTPUT','-j','ACCEPT')
    need(snapshot()!=observed,'NEGATIVE_WITNESS_MISSING')
    emit('RAW_NONEMPTY_DENIAL_PASS')
    cmd('iptables','-w','-t','raw','-D','OUTPUT','-j','ACCEPT')
    need(snapshot()==observed,'OWN_RULE_RESTORE')
    reread=json.loads(cmd('nft','-j','-a','list','ruleset'))['nftables']
    need(reread==objects,'RAW_IDENTITY_DRIFT')
    # Delete only the namespace-owned table from the original empty namespace.
    need(os.readlink('/proc/self/ns/net')==own and own!=host,'NAMESPACE_DRIFT')
    emit('RAW_RESTORE_INTENT',table_handle=table['handle'])
    cmd('nft','delete','table','ip','raw')
    final=snapshot()
    last=json.loads(cmd('nft','-j','-a','list','ruleset'))['nftables']
    need(final==base and last==initial,'RAW_RESTORE_MISMATCH')
    emit('RAW_NAMESPACE_TERMINAL',status='PASS',hashes=hashes(final),namespace=own)

def main():
    host=os.readlink('/proc/self/ns/net')
    need(os.geteuid()==0 and os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_REPOSITORY')=='mauedgar/ts-execution-lab' and os.environ.get('GITHUB_RUN_ATTEMPT')=='1','OWNER')
    before=snapshot()
    # Only child may change any firewall; child unshare namespace has no NIC or routes.
    result=None
    try:
        result=subprocess.run(['unshare','--net','--',sys.executable,'-I','-B',__file__,'--child',host],timeout=60)
    finally:
        after=snapshot()
        emit('RAW_HOST_TERMINAL',status='PASS' if result is not None and result.returncode==0 and after==before else 'STOP_RECONCILE_UNKNOWN',before=hashes(before),after=hashes(after),child_exit=None if result is None else result.returncode,Product_effect='NONE')
    need(result.returncode==0 and before==after,'RESIDUAL_FAILED')

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--child':child(sys.argv[2])
    elif len(sys.argv)==1:main()
    else:raise SystemExit(2)
