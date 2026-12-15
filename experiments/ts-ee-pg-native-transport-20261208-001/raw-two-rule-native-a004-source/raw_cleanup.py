"""T1-specific raw lifecycle adapter; no CLI or standalone effects.
Qualified protocol bytes from 7b3a0f6e4dd4a6e820004eac11d3143c5f87fc0c; admission remains source-only.
"""
import hashlib,json,os,re,socket,struct
REQ,ACK,NONREC=1,4,0x100
SUBSYS=10<<8
GETGEN,NEWGEN,DELCHAIN,DELTABLE=SUBSYS+16,SUBSYS+15,SUBSYS+5,SUBSYS+2
BEGIN,END=16,17
def need(ok,code):
    if not ok:raise RuntimeError(code)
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
def guarded_batch(namespace,run,attempt,emit,gen,table_handle,chain_handle):
    need(os.geteuid()==0 and os.readlink('/proc/self/ns/net')==namespace and
         os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_REPOSITORY')=='mauedgar/ts-execution-lab' and
         os.environ.get('GITHUB_RUN_ATTEMPT')=='1' and os.environ.get('GITHUB_RUN_ID')==run and
         re.fullmatch(r'ATTENDANCE-C010-T1-HOSTED-A[0-9]{3}',attempt) is not None and
         attempt not in ('ATTENDANCE-C010-T1-HOSTED-A001','ATTENDANCE-C010-T1-HOSTED-A002',
                         'ATTENDANCE-C010-T1-HOSTED-A003'),'RAW_RESTORE_SCOPE')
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
            if set(seen)=={11,12,13}:
                emit('RAW_BATCH_ACK',generation=gen,table=table_handle,chain=chain_handle,
                     namespace=namespace,acks={str(k):v for k,v in sorted(seen.items())})
                return 0
        raise RuntimeError('INCOMPLETE_ACK')

RAW_EMPTY="*raw\n:PREROUTING ACCEPT [0:0]\n:OUTPUT ACCEPT [0:0]\nCOMMIT"

def raw_block(text):
    blocks=[];current=None;seen=set()
    for line in text.splitlines():
        if line.startswith('*'):
            need(current is None and line not in seen,'SAVE_TABLE_FRAMING')
            current=[line];seen.add(line)
        else:
            need(current is not None,'SAVE_OUTSIDE_TABLE')
            current.append(line)
            if line=='COMMIT':
                blocks.append('\n'.join(current));current=None
    need(current is None,'SAVE_UNTERMINATED')
    matching=[x for x in blocks if x.splitlines()[0]=='*raw']
    need(len(matching)<=1,'SAVE_RAW_DUPLICATE')
    return matching[0] if matching else None,'\n'.join(x for x in blocks if x.splitlines()[0]!='*raw')

def raw_objects(document):
    need(isinstance(document,dict) and isinstance(document.get('nftables'),list),'NFT_FORMAT')
    result=[]
    for item in document['nftables']:
        need(isinstance(item,dict) and len(item)==1,'NFT_RECORD')
        kind,value=next(iter(item.items()))
        need(isinstance(value,dict),'NFT_RECORD_VALUE')
        if kind=='metainfo':continue
        need(isinstance(value.get('family'),str),'NFT_FAMILY')
        if value['family']!='ip':continue
        if kind=='table':
            need(isinstance(value.get('name'),str),'NFT_TABLE_NAME')
            belongs=value['name']=='raw'
        else:
            need(isinstance(value.get('table'),str),'NFT_TABLE_BINDING')
            belongs=value['table']=='raw'
        if belongs:
            need(kind in ('table','chain','rule'),'RAW_FOREIGN_OBJECT')
            result.append(item)
    return result

def read_raw(out):
    return raw_objects(json.loads(out('nft','-j','-a','list','ruleset')))

BIRTH_SCHEMA='RAW_TWO_RULE_V1'
LOOPBACK_ADDRESS='127.0.0.1'
LOOPBACK_INTERFACE='lo'
MAX_OBSERVATION_BYTES=16384

def expected_active_block(bridge,address,port):
    # Exact Moby v28.0.4 order observed in A003: loopback, then direct access.
    # A different order or a third rule requires a new disposition.
    lines=['-A PREROUTING -d '+ip+'/32 ! -i '+iface+
           ' -p tcp -m tcp --dport '+str(port)+' -j DROP'
           for ip,iface in ((LOOPBACK_ADDRESS,LOOPBACK_INTERFACE),(address,bridge))]
    return RAW_EMPTY.replace('\nCOMMIT','\n'+'\n'.join(lines)+'\nCOMMIT')

def normalized_rule(rule):
    need(isinstance(rule,dict) and isinstance(rule.get('expr'),list) and
         bool(rule['expr']),'RAW_RULE_EXPR')
    expressions=[]
    for expr in rule['expr']:
        need(isinstance(expr,dict) and len(expr)==1,'RAW_EXPR_FORMAT')
        if 'counter' in expr:
            counter=expr['counter']
            need(isinstance(counter,dict) and set(counter)=={'packets','bytes'} and
                 all(type(v) is int and v>=0 for v in counter.values()),'RAW_COUNTER_FORMAT')
            expressions.append({'counter':{'packets':0,'bytes':0}})
        else:
            expressions.append(expr)
    return {**rule,'expr':expressions}

def native_guard(rule,interface,address,port):
    # A conservative supported JSON subset, not a claim of the actual A003
    # representation. An opaque xt match, unexpected operation or predicate
    # is evidence-only and cannot authorize teardown/restoration.
    expressions=rule['expr']
    need(len(expressions) in (5,6) and
         expressions[-2:]==[{'counter':{'packets':0,'bytes':0}},{'drop':None}],
         'RAW_NATIVE_GUARD_SHAPE')
    seen=set()
    for expr in expressions[:-2]:
        need(set(expr)=={'match'} and isinstance(expr['match'],dict),'RAW_NATIVE_GUARD_MATCH')
        m=expr['match']
        need(set(m)=={'op','left','right'},'RAW_NATIVE_GUARD_MATCH')
        left,right,op=m['left'],m['right'],m['op']
        role=None
        if left=={'payload':{'protocol':'ip','field':'daddr'}} and op=='==':
            if right==address or right==address+'/32' or right=={'prefix':{'addr':address,'len':32}}:
                role='address'
        elif left=={'meta':{'key':'iifname'}} and op=='!=' and right==interface:
            role='interface'
        elif left=={'payload':{'protocol':'tcp','field':'dport'}} and op=='==' and type(right) is int and right==port:
            role='port'
        elif left in ({'payload':{'protocol':'ip','field':'protocol'}},{'meta':{'key':'l4proto'}}) and op=='==':
            if right=='tcp' or (type(right) is int and right==6):
                role='protocol'
        need(role is not None and role not in seen,'RAW_NATIVE_GUARD_PREDICATE')
        seen.add(role)
    # Typed tcp payload plus exact canonical -p tcp is the protocol witness
    # when nft JSON elides the redundant explicit protocol dependency.
    need(seen in ({'address','interface','port'},{'address','interface','port','protocol'}),
         'RAW_NATIVE_GUARD_PREDICATES')

def capture_active(document,canonical,bridge,address,port,match_counts):
    objects=raw_objects(document)
    need(len(objects)==4 and sum('table' in x for x in objects)==1 and
         sum('chain' in x for x in objects)==1 and sum('rule' in x for x in objects)==2,'RAW_ACTIVE_OBJECTS')
    tab=next(x['table'] for x in objects if 'table' in x)
    chain=next(x['chain'] for x in objects if 'chain' in x)
    rules=[x['rule'] for x in objects if 'rule' in x]
    def handle(x):return type(x.get('handle')) is int and x['handle']>0
    need(handle(tab) and set(tab)=={'family','name','handle'},'RAW_TABLE_ATTRIBUTES')
    need(handle(chain) and set(chain)=={'family','table','name','handle','type','hook','prio','policy'}
         and chain['name']=='PREROUTING' and chain['type']=='filter' and chain['hook']=='prerouting'
         and chain['prio']==-300 and chain['policy']=='accept','RAW_CHAIN_ATTRIBUTES')
    expected=expected_active_block(bridge,address,port)
    block,_=raw_block(canonical)
    need(block==expected and match_counts=={'loopback':1,'direct':1},'RAW_ACTIVE_RULE_EXACT')
    normalized=[]
    for rule,iface,ip in zip(rules,(LOOPBACK_INTERFACE,bridge),(LOOPBACK_ADDRESS,address)):
        need(handle(rule) and set(rule)=={'family','table','chain','handle','expr'} and
             rule['chain']=='PREROUTING','RAW_RULE_IDENTITY')
        record=normalized_rule(rule)
        native_guard(record,iface,ip,port)
        normalized.append(record)
    handles=[r['handle'] for r in normalized]
    need(len(set(handles))==2 and chain['handle'] not in handles,'RAW_RULE_HANDLE_COLLISION')
    return {'schema':BIRTH_SCHEMA,'table':tab,'chain':chain,'rule_handles':handles,
            'rules':normalized,'active_block':expected}

def active_observation(objects,canonical,bridge,address,port,counts,gen,namespace,emit):
    # Only the bounded synthetic raw subset is eligible for full expression
    # evidence. Other shapes are fingerprinted, never accepted or published
    # wholesale. This function is observation only and cannot mutate.
    block,_=raw_block(canonical)
    expected=expected_active_block(bridge,address,port)
    encoded=json.dumps(objects,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
    fields={'generation':gen,'namespace':namespace,'object_count':len(objects),
            'object_kinds':[next(iter(x)) for x in objects[:16]],
            'native_observation_sha256':hashlib.sha256(encoded).hexdigest(),
            'native_observation_bytes':len(encoded),'canonical_exact':block==expected,
            'match_counts':counts,'full_normalized_evidence':False}
    if (block==expected and len(objects)==4 and len(encoded)<=MAX_OBSERVATION_BYTES and
        sum('table' in x for x in objects)==1 and sum('chain' in x for x in objects)==1 and
        sum('rule' in x for x in objects)==2):
        try:
            normalized=[{'rule':normalized_rule(x['rule'])} if 'rule' in x else x for x in objects]
        except RuntimeError:
            normalized=None
        if normalized is not None:
            data=json.dumps(normalized,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
            if len(data)<=MAX_OBSERVATION_BYTES:
                fields.update(full_normalized_evidence=True,normalized_objects=normalized,
                              normalized_sha256=hashlib.sha256(data).hexdigest(),
                              canonical_block=block)
    emit('RAW_ACTIVE_OBSERVATION',**fields)

def stable_absent(out,firewall):
    gen=generation()
    observed=firewall()
    need(raw_block(observed['iptables-save'])[0] is None and read_raw(out)==[] and generation()==gen,
         'RAW_ABSENCE_OR_GENERATION_DRIFT')
    return observed

def stable_active(out,firewall,bridge,address,port,matcher,*,namespace,emit):
    gen=generation()
    document=json.loads(out('nft','-j','-a','list','ruleset'))
    canonical=firewall()['iptables-save']
    counted=out('iptables-save','-c')
    counts={'loopback':len(matcher(counted,LOOPBACK_INTERFACE,LOOPBACK_ADDRESS,port)),
            'direct':len(matcher(counted,bridge,address,port))}
    need(generation()==gen,'RAW_ACTIVE_GENERATION_DRIFT')
    objects=raw_objects(document)
    active_observation(objects,canonical,bridge,address,port,counts,gen,namespace,emit)
    return capture_active(document,canonical,bridge,address,port,counts)

def validate_empty_residual(base,current,objects,birth):
    need(isinstance(birth,dict),'RAW_BIRTH_MISSING')
    need(birth.get('schema')==BIRTH_SCHEMA and isinstance(birth.get('rules'),list) and
         len(birth['rules'])==2 and isinstance(birth.get('rule_handles'),list) and
         len(birth['rule_handles'])==2 and
         all(type(x) is int and x>0 for x in birth['rule_handles']) and
         len(set(birth['rule_handles']))==2 and
         all(isinstance(x,dict) for x in birth['rules']) and
         [x.get('handle') for x in birth['rules']]==birth['rule_handles'],
         'RAW_TWO_RULE_BIRTH_REQUIRED')
    before,other=raw_block(base['iptables-save'])
    now,rest=raw_block(current['iptables-save'])
    need(before is None and now==RAW_EMPTY and rest==other and
         current['ip6tables-save']==base['ip6tables-save'],'RAW_ONLY_RESIDUAL_REQUIRED')
    need(len(objects)==2 and {'table':birth['table']} in objects and
         {'chain':birth['chain']} in objects,'RAW_RETAINED_IDENTITY')
    return birth['table']['handle'],birth['chain']['handle']

def stable_readback(out,firewall):
    # Canonical IPv4/IPv6 and native raw belong to one finite generation window.
    gen=generation()
    observed=firewall()
    objects=read_raw(out)
    need(generation()==gen,'RAW_READBACK_GENERATION_DRIFT')
    return observed,objects

def require_fixture_absence(fixture_links,owned_links,temp_absent):
    # fixture_links is the runner's existing exact link-map observer.
    need(not set(fixture_links()).intersection(owned_links) and temp_absent() is True,
         'RAW_FIXTURE_LINK_OR_TEMP_RESIDUAL')

def restore_residual(*,out,firewall,inventory,baseline,base_fw,birth,namespace,run,attempt,emit,
                     fixture_links,owned_links,temp_absent):
    need(inventory()==baseline,'RAW_FIXTURE_INVENTORY')
    # Generation encloses the actual readback used for the conditional commit.
    gen=generation()
    observed=firewall();objects=read_raw(out)
    if observed==base_fw and objects==[]:
        require_fixture_absence(fixture_links,owned_links,temp_absent)
        need(inventory()==baseline and generation()==gen,'RAW_NOOP_DRIFT')
        emit('RAW_RESTORE_NOT_REQUIRED',generation=gen,namespace=namespace,mutation='NONE')
        return
    table,chain=validate_empty_residual(base_fw,observed,objects,birth)
    require_fixture_absence(fixture_links,owned_links,temp_absent)
    need(inventory()==baseline and generation()==gen,'RAW_GENERATION_OR_INVENTORY_DRIFT')
    emit('RAW_RESTORE_INTENT',generation=gen,table=table,chain=chain,namespace=namespace)
    need(guarded_batch(namespace,run,attempt,emit,gen,table,chain)==0,'RAW_CONDITIONAL_RESTORE_REJECTED')
    post_fw,post_raw=stable_readback(out,firewall)
    need(post_fw==base_fw and post_raw==[] and inventory()==baseline,'RAW_RESTORE_POSTCONDITION')
    emit('RAW_RESTORE_PASS',table=table,chain=chain,namespace=namespace)
