"""NONPRODUCT: qualify one conditional nftables removal in a fresh private netns.
Never call mutation functions in the original host namespace. No network traffic.
Linux UAPI: nfnetlink.h, nf_tables.h, netlink.h; only ip/raw test objects.
"""
import errno,hashlib,json,os,re,socket,struct,subprocess,sys
REQ,ACK,NONREC=1,4,0x100
SUBSYS=10<<8
GETGEN,NEWGEN,DELCHAIN,DELTABLE=SUBSYS+16,SUBSYS+15,SUBSYS+5,SUBSYS+2
BEGIN,END=16,17
def need(ok,code):
    if not ok:raise RuntimeError(code)
def emit(kind,**fields):
    print(json.dumps(dict(kind=kind,run_id=os.environ['GITHUB_RUN_ID'],**fields),sort_keys=True),flush=True)
def cmd(*a):
    p=subprocess.run(a,text=True,capture_output=True,timeout=8)
    need(p.returncode==0,'COMMAND_FAILED '+a[0]+' '+str(p.returncode))
    return p.stdout.strip()
def save():
    return {t:'\n'.join(re.sub(r'\[\d+:\d+\]$','[0:0]',l) for l in cmd(t).splitlines()
             if l.startswith(('*',':','-A ','COMMIT'))) for t in ('iptables-save','ip6tables-save')}
def objects():
    return [x for x in json.loads(cmd('nft','-j','-a','list','ruleset'))['nftables'] if 'metainfo' not in x]
def hashes(s):return {k:hashlib.sha256(v.encode()).hexdigest() for k,v in s.items()}
def align(n):return (n+3)&~3
def attr(kind,data):
    n=len(data)+4
    return struct.pack('=HH',n,kind)+data+b'\0'*(align(n)-n)
def message(kind,flags,seq,family,resource,attrs=b''):
    body=struct.pack('!BBH',family,0,resource)+attrs
    return struct.pack('=IHHII',16+len(body),kind,flags,seq,0)+body
def parse(data):
    while data:
        need(len(data)>=16,'NETLINK_HEADER')
        n,k,flags,seq,pid=struct.unpack_from('=IHHII',data)
        need(16<=n<=len(data) and align(n)<=len(data),'NETLINK_FRAME')
        yield k,seq,data[16:n]
        data=data[align(n):]
def attrs(data):
    while data:
        need(len(data)>=4,'ATTR_HEADER')
        n,k=struct.unpack_from('=HH',data)
        need(4<=n<=len(data) and align(n)<=len(data),'ATTR_FRAME')
        yield k&0x3fff,data[4:n]
        data=data[align(n):]
def sock():
    s=socket.socket(socket.AF_NETLINK,socket.SOCK_RAW,12)
    s.bind((0,0));s.settimeout(4)
    return s
def recv(s):
    data,anc,flags,addr=s.recvmsg(65536)
    need(addr==(0,0) and not (flags&socket.MSG_TRUNC),'KERNEL_SENDER_OR_TRUNCATED')
    return list(parse(data))
def generation():
    with sock() as s:
        s.sendto(message(GETGEN,REQ,1,0,0),(0,0))
        replies=recv(s)
        need(len(replies)==1 and replies[0][:2]==(NEWGEN,1),'GETGEN_REPLY')
        body=replies[0][2]
        need(len(body)>=4,'GEN_HEADER')
        g=[v for k,v in attrs(body[4:]) if k==1]
        need(len(g)==1 and len(g[0])==4,'GEN_ATTR')
        v=struct.unpack('!I',g[0])[0]
        need(v!=0,'GENID_ZERO_UNCONDITIONED')
        return v
def guarded_batch(host,gen,table_handle,chain_handle):
    need(os.readlink('/proc/self/ns/net')!=host and os.geteuid()==0,'HOST_MUTATION_FORBIDDEN')
    need(0<gen<2**32 and type(table_handle) is int and table_handle>0 and type(chain_handle) is int and chain_handle>0,'IDENTITY')
    # One batch with exact handle-based nonrecursive deletions. No automatic retry.
    packet=message(BEGIN,REQ,10,0,10,attr(1,struct.pack('!I',gen)))
    packet+=message(DELCHAIN,REQ|ACK|NONREC,11,2,0,attr(1,b'raw\0')+attr(2,struct.pack('!Q',chain_handle)))
    packet+=message(DELTABLE,REQ|ACK|NONREC,12,2,0,attr(4,struct.pack('!Q',table_handle)))
    packet+=message(END,REQ|ACK,13,0,10)
    with sock() as s:
        s.sendto(packet,(0,0))
        seen={}
        while len(seen)<3:
            for k,seq,body in recv(s):
                need(k==2 and seq in (10,11,12,13) and seq not in seen and len(body)>=20,'ACK_FRAME')
                result=struct.unpack_from('=i',body)[0]
                seen[seq]=result
                if result<0:
                    emit('BATCH_REJECT',seq=seq,error=-result)
                    return -result
                need(result==0 and seq!=10,'ACK_VALUE')
            if set(seen)=={11,12,13}:return 0
        raise RuntimeError('INCOMPLETE_ACK')
def inspect_raw():
    n=objects()
    ts=[x['table'] for x in n if 'table' in x and x['table']['family']=='ip' and x['table']['name']=='raw']
    cs=[x['chain'] for x in n if 'chain' in x and x['chain']['family']=='ip' and x['chain']['table']=='raw']
    need(len(ts)==1 and len(cs)==1,'REAL_RAW_IDENTITY')
    c=cs[0]
    need(c['name']=='PREROUTING' and c['hook']=='prerouting' and c['type']=='filter' and c['prio']==-300 and c['policy']=='accept','CHAIN_SEMANTICS')
    return ts[0]['handle'],c['handle']
def child(host):
    own=os.readlink('/proc/self/ns/net')
    need(os.geteuid()==0 and own!=host,'ISOLATION')
    need([x['ifname'] for x in json.loads(cmd('ip','-j','link','show'))]==['lo'],'NONEMPTY_NAMESPACE')
    need(cmd('iptables','--version')=='iptables v1.8.10 (nf_tables)' and cmd('ip6tables','--version')=='ip6tables v1.8.10 (nf_tables)','BACKEND')
    base=save();initial=objects()
    need(base=={'iptables-save':'','ip6tables-save':''} and initial==[],'INITIAL_NOT_EMPTY')
    # New fixture specifically for conditional-removal witnesses, not earlier diagnostic replay.
    spec=('iptables','-w','-t','raw')
    rule=('PREROUTING','-m','comment','--comment','attendance-private-genid-probe','-j','ACCEPT')
    cmd(*spec,'-A',*rule)
    table,chain=inspect_raw()
    g=generation();before=save();native=objects()
    need(generation()==g,'GENERATION_DRIFT_BEFORE_NONREC')
    need(guarded_batch(host,g,table,chain)==errno.EBUSY,'NONEMPTY_NOT_EBUSY')
    need(save()==before and objects()==native,'NONEMPTY_CHANGED')
    emit('NONRECURSIVE_NONEMPTY_DENIAL_PASS',table=table,chain=chain)
    cmd(*spec,'-D',*rule)
    empty=save();n=objects()
    need(empty['iptables-save']=='*raw\n:PREROUTING ACCEPT [0:0]\n:OUTPUT ACCEPT [0:0]\nCOMMIT' and empty['ip6tables-save']=='' and len(n)==2 and inspect_raw()==(table,chain),'EMPTY_RAW_SHAPE')
    stale=generation()
    # Change only a separate owned table. Target remains empty and same identity.
    cmd('nft','add','table','ip','attendance_genid_probe')
    before=save();native=objects();current=generation()
    need(current!=stale,'GENERATION_DID_NOT_ADVANCE')
    need(guarded_batch(host,stale,table,chain)==85,'STALE_GENERATION_NOT_ERESTART')
    need(save()==before and objects()==native and generation()==current,'STALE_CHANGED')
    emit('STALE_GENERATION_DENIAL_PASS',stale=stale,current=current)
    cmd('nft','delete','table','ip','attendance_genid_probe')
    # Bind the exact fresh generation around the observed empty owned table.
    g=generation()
    need(save()==empty and objects()==n and inspect_raw()==(table,chain) and generation()==g,'FINAL_REMOVAL_PRECONDITION')
    emit('CONDITIONAL_RESTORE_INTENT',generation=g,table=table,chain=chain)
    need(guarded_batch(host,g,table,chain)==0,'CONDITIONAL_RESTORE_REJECTED')
    need(save()==base and objects()==initial,'FINAL_NOT_EXACT')
    emit('RAW_GENID_TERMINAL',status='PASS',namespace=own,hashes=hashes(save()))
def main():
    need(os.geteuid()==0 and os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_REPOSITORY')=='mauedgar/ts-execution-lab' and os.environ.get('GITHUB_RUN_ATTEMPT')=='1','OWNER')
    host=os.readlink('/proc/self/ns/net');before=save();result=None
    try:result=subprocess.run(['unshare','--net','--',sys.executable,'-I','-B',__file__,'--child',host],timeout=75)
    finally:
        after=save()
        emit('HOST_TERMINAL',status='PASS' if result is not None and result.returncode==0 and before==after else 'STOP_RECONCILE_UNKNOWN',before=hashes(before),after=hashes(after),child_exit=None if result is None else result.returncode,Product_effect='NONE')
    need(result.returncode==0 and before==after,'RESIDUAL_FAILED')
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--child':child(sys.argv[2])
    elif len(sys.argv)==1:main()
    else:raise SystemExit(2)
