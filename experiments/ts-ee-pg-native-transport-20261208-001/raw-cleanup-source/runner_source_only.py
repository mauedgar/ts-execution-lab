#!/usr/bin/env python3
"""Synthetic public-lab T1 only. No Product source, credentials or data."""
import hashlib
import ipaddress
import json
import os
import pathlib
import re
import shutil
import socket
import struct
import subprocess
import signal
import threading
import sys
import stat
import time
from checks import raw_direct_matches, firewall_delta_summary, exact_link_map, owned_rule_prefix, final_equality
from raw_cleanup import stable_readback,stable_absent,stable_active,restore_residual

IMAGE = "docker.io/library/postgres@sha256:a197bcc7150b0a7e35796ef0c110693cba6edd41e92b564cc50b976f17532423"
ATTEMPT = "UNADMITTED_SOURCE_ONLY"
# Prospective raw cleanup delta; A001/A002 are immutable.
NET = "ts-ee-t1-pg"
BR = "tst1pg0"
NAME = "ts-ee-t1-pg"
PEER = "tst1peer"
VH, VP = "tst1host", "tst1peer0"
SUBNET, GW, PG = "172.30.250.0/29", "172.30.250.1", "172.30.250.2"
PEER_NET, HOST, REMOTE = "198.18.250.0/30", "198.18.250.1", "198.18.250.2"
UID = 29173
PORT = 5432
TAG = "ts-ee-t1"
ROLE = "t1_lease"
PW = "synthetic-t1-only"
ADMIN = "synthetic-admin-only"

def need(condition, code):
    if not condition:
        raise RuntimeError(code)

def call(*args, check=True, timeout=20, input=None, env=None):
    p = subprocess.run(args, input=input, text=True, capture_output=True,
                       timeout=timeout, env=env)
    if check and p.returncode:
        raise RuntimeError(f"COMMAND_FAILED {args[0]} {args[1]} exit={p.returncode}: {p.stderr[-400:]}")
    return p

def out(*args, **kw):
    return call(*args, **kw).stdout.strip()

def emit(kind, **fields):
    print(json.dumps({"attempt": ATTEMPT, "kind": kind, "run_id":os.environ.get("GITHUB_RUN_ID"),
                      "run_attempt":os.environ.get("GITHUB_RUN_ATTEMPT"), **fields}, sort_keys=True), flush=True)

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

def inventory():
    return {
        "containers": sorted(out("docker", "ps", "-a", "--no-trunc", "-q").splitlines()),
        "networks": sorted(out("docker", "network", "ls", "--no-trunc", "-q").splitlines()),
        "volumes": sorted(out("docker", "volume", "ls", "-q").splitlines()),
        "namespaces": sorted(out("ip", "netns", "list").splitlines()),
    }

def firewall():
    # Preserve chain policies and ordered rule semantics, excluding counters/timestamps.
    return {t: "\n".join(re.sub(r"\[\d+:\d+\]$", "[0:0]", l) for l in out(t).splitlines()
                        if l.startswith(("*", ":", "-A ", "COMMIT")))
            for t in ("iptables-save", "ip6tables-save")}

def links():
    return exact_link_map(json.loads(out("ip","-j","link","show")))

def no_links():
    need(not set(links()).intersection((BR,VH,VP)),"LINK_COLLISION_OR_RESIDUAL")

def forward_hook():
    rules=[x for x in out("iptables","-w","-S","FORWARD").splitlines() if x.startswith("-A FORWARD ")]
    need(bool(rules) and rules[0]=="-A FORWARD -j DOCKER-USER" and rules.count(rules[0])==1,"DOCKER_USER_HOOK_ORDER")

def restricted_identity():
    code="""import os
assert os.getuid()==os.geteuid()==29173 and os.getgid()==os.getegid()==29173 and not os.getgroups()
s=dict(x.split(':',1) for x in open('/proc/self/status') if ':' in x)
assert all(int(s[k].strip(),16)==0 for k in ('CapInh','CapPrm','CapEff','CapBnd','CapAmb'))
assert s['NoNewPrivs'].strip()=='1'
"""
    call(*probe_prefix(restricted=True),sys.executable,"-I","-c",code)

def sink_ports_free(prefix, addr, port):
    # Successful socket inventory; refuse wildcard or exact address collision.
    for line in out(*prefix,"ss","-H","-lntu",f"( sport = :{port} )").splitlines():
        fields=line.split()
        need(len(fields)>=6,"SOCKET_INVENTORY_FORMAT")
        local=fields[4]
        host=local.rsplit(":",1)[0].strip("[]")
        need(host not in (addr,"*","0.0.0.0","::"),"SINK_PORT_COLLISION")

def no_route_collision():
    for route in json.loads(out("ip", "-j", "-4", "route", "show", "table", "all")):
        target = route.get("dst", "default")
        if target == "default":
            continue
        try:
            current = ipaddress.ip_network(target, strict=False)
        except ValueError:
            raise RuntimeError("UNKNOWN_ROUTE")
        need(not any(current.overlaps(ipaddress.ip_network(s))
                     for s in (SUBNET, PEER_NET)), "ROUTE_COLLISION")

def preflight():
    need(os.geteuid() == 0, "ROOT_REQUIRED")
    need(out("docker", "version", "--format", "{{.Server.Version}}") == "28.0.4", "ENGINE_VERSION_BINDING")
    for tool in ("iptables","ip6tables"):
        need(out(tool,"--version")==tool+" v1.8.10 (nf_tables)","FIREWALL_BACKEND_BINDING "+tool)
        front,save=shutil.which(tool),shutil.which(tool+"-save")
        need(front is not None and save is not None and os.path.realpath(front)==os.path.realpath(save)
             and os.path.basename(os.path.realpath(front))=="xtables-nft-multi","FIREWALL_SAVE_BACKEND "+tool)
    need(os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("GITHUB_REPOSITORY") == "mauedgar/ts-execution-lab" and
         os.environ.get("GITHUB_RUN_ATTEMPT") == "1" and
         os.environ.get("RUNNER_OS") == "Linux" and
         os.environ.get("RUNNER_ARCH") == "X64", "HOSTED_OWNER_BINDING")
    need(not any(os.environ.get(k) for k in ("DOCKER_HOST", "DOCKER_CONTEXT")), "DOCKER_OVERRIDE")
    config=pathlib.Path(os.environ.get("DOCKER_CONFIG",""))
    need(config.is_absolute() and config.is_dir() and not config.is_symlink() and
         not any(config.iterdir()),"ANONYMOUS_DOCKER_CONFIG")
    need(out("docker", "context", "show") == "default", "DOCKER_CONTEXT")
    need(out("docker", "context", "inspect", "default", "--format", "{{.Endpoints.docker.Host}}") ==
         "unix:///var/run/docker.sock", "DOCKER_ENDPOINT")
    need(out("docker", "version", "--format", "{{.Server.Os}}/{{.Server.Arch}}") == "linux/amd64", "ENGINE")
    daemon = out("pidof", "dockerd")
    need(bool(re.fullmatch(r"\d+", daemon)), "DAEMON_ID")
    need(os.readlink("/proc/self/ns/net") == os.readlink(f"/proc/{daemon}/ns/net"), "DAEMON_NAMESPACE")
    need(out("sysctl", "-n", "net.ipv4.ip_forward") == "1", "FORWARDING")
    forward_hook()
    for name in ("ip", "iptables", "ip6tables", "iptables-save", "ip6tables-save", "nsenter",
                 "openssl", "psql", "setpriv", "ss", "timeout"):
        need(shutil.which(name), "MISSING_TOOL " + name)
    need(not out("docker", "ps", "-q"), "ACTIVE_CONTAINERS")
    need(not out("ss", "-H", "-ltn", "( sport = :5432 )"), "PG_PORT_OCCUPIED")
    need(call("getent", "passwd", str(UID), check=False).returncode == 2, "UID_COLLISION")
    need(call("getent", "group", str(UID), check=False).returncode == 2, "GID_COLLISION")
    need(not any(str(UID) in line.split() for line in out("ps","-eo","uid=,gid=").splitlines()), "ACTIVE_UID_COLLISION")
    no_links()
    restricted_identity()
    need(PEER not in [x.split()[0] for x in out("ip", "netns", "list").splitlines()], "NAMESPACE_COLLISION")
    require_free(NAME,out("docker","ps","-a","--format","{{.Names}}").splitlines(),"CONTAINER_COLLISION")
    networks=out("docker","network","ls","--format","{{.Name}}").splitlines()
    require_free(NET,networks,"NETWORK_COLLISION")
    # Existing default bridge is a real foreign object: reject its name and
    # ownership without attempting any mutation.
    foreign=json.loads(out("docker","network","inspect","bridge"))[0]
    need("bridge" in networks,"DEFAULT_BRIDGE_MISSING")
    expected_rejection(lambda:require_free("bridge",networks,"NETWORK_COLLISION"),"NETWORK_COLLISION")
    expected_rejection(lambda:check_owner("network",foreign,foreign["Id"],os.environ["GITHUB_RUN_ID"]),"OWNER_MISMATCH")
    emit("COLLISION_AND_FOREIGN_OWNER_NEGATIVE_PASS")
    need(not any(TAG in x for x in firewall().values()), "RULE_COLLISION")
    no_route_collision()
    emit("PREFLIGHT_PASS", engine=out("docker", "version", "--format", "{{.Server.Version}}"),
         namespace=os.readlink("/proc/self/ns/net"), iptables=out("iptables", "--version"))

def check_owner(kind, obj, ident, run):
    labels = (obj["Config"]["Labels"] if kind == "container" else obj["Labels"]) or {}
    need(obj["Id"] == ident and labels.get("ts.ee.run") == run, "OWNER_MISMATCH")
    need((obj["Name"].lstrip("/") if kind == "container" else obj["Name"]) == NAME, "OWNER_NAME")
    return obj

def verify_owner(kind, ident, run):
    obj = json.loads(out("docker", kind, "inspect", ident))[0]
    return check_owner(kind,obj,ident,run)

def require_free(name, names, reason):
    need(name not in names,reason)

def expected_rejection(fn, reason):
    try:fn()
    except RuntimeError as e:
        need(str(e)==reason,"WRONG_NEGATIVE_REASON")
    else:raise RuntimeError("NEGATIVE_ACCEPTED")

def probe_prefix(pid=None, peer=False, restricted=False):
    if pid is not None:
        return ["nsenter", "-t", str(pid), "-n", "--"]
    if peer:
        return ["ip", "netns", "exec", PEER]
    if restricted:
        return ["setpriv","--reuid",str(UID),"--regid",str(UID),"--clear-groups","--no-new-privs",
                "--bounding-set=-all","--inh-caps=-all","--ambient-caps=-all","--"]
    return []

PROBE = """import socket,sys
family,proto,addr,port,mode=sys.argv[1:]
s=socket.socket(socket.AF_INET6 if family=='6' else socket.AF_INET,socket.SOCK_STREAM if proto=='tcp' else socket.SOCK_DGRAM)
s.settimeout(2)
try:
 if proto=='tcp':
  s.connect((addr,int(port)))
  if mode=='deny':sys.exit(3)
  s.sendall(b't1');data=s.recv(16)
 else:
  s.sendto(b't1',(addr,int(port)));data=s.recv(16)
except (OSError,TimeoutError):
 sys.exit(0 if mode=='deny' else 2)
finally:
 s.close()
sys.exit(0 if mode=='allow' and data==b't1' else 3)
"""
# The DNS sink responds NXDOMAIN only. All addresses are explicit local fixture addresses.
SINK = """import socket,select,struct,sys
ip,kind=sys.argv[1:]
fam=socket.AF_INET6 if ':' in ip else socket.AF_INET
p=53 if kind=='dns' else 15432
s=[]
for typ in (socket.SOCK_STREAM,socket.SOCK_DGRAM):
 z=socket.socket(fam,typ);z.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
 z.bind((ip,p))
 if typ==socket.SOCK_STREAM:z.listen(8)
 s.append(z)
print('READY',flush=True)
while True:
 for z in select.select(s,[],[],1)[0]:
  if z.type==socket.SOCK_STREAM:
   c,_=z.accept();c.settimeout(2)
   with c:
    b=c.recv(4096)
    if kind=='dns':
     if len(b)<14:continue
     n=struct.unpack('!H',b[:2])[0]
     q=b[2:]
     while len(q)<n:
      more=c.recv(n-len(q))
      if not more:break
      q+=more
     if len(q)!=n:continue
     r=q[:2]+b'\\x81\\x83'+q[4:6]+b'\\x00'*6+q[12:]
     c.sendall(struct.pack('!H',len(r))+r);print('DNS_TCP',flush=True)
    else:c.sendall(b);print('TCP',flush=True)
  else:
   q,a=z.recvfrom(4096)
   if kind=='dns':
    if len(q)<12:continue
    r=q[:2]+b'\\x81\\x83'+q[4:6]+b'\\x00'*6+q[12:]
    z.sendto(r,a);print('DNS_UDP',flush=True)
   else:z.sendto(q,a);print('UDP',flush=True)
"""
DNS = """import socket,struct,sys
proto,addr=sys.argv[1:]
q=b'\\x13\\x37\\x01\\x00\\x00\\x01'+b'\\x00'*6+b'\\x02t1\\x05proof\\x07invalid\\x00\\x00\\x01\\x00\\x01'
s=socket.socket(socket.AF_INET,socket.SOCK_STREAM if proto=='tcp' else socket.SOCK_DGRAM)
s.settimeout(4)
if proto=='tcp':
 s.connect((addr,53));s.sendall(struct.pack('!H',len(q))+q)
 h=s.recv(2)
 assert len(h)==2
 n=struct.unpack('!H',h)[0];r=b''
 while len(r)<n:
  b=s.recv(n-len(r));assert b;r+=b
else:
 s.sendto(q,(addr,53));r,_=s.recvfrom(4096)
assert r[:2]==q[:2] and (r[3]&15)==3
s.close()
"""

def selftest():
    for snippet in (PROBE, SINK, DNS):
        compile(snippet, "<synthetic probe>", "exec")
    need(ipaddress.ip_address(PG) in ipaddress.ip_network(SUBNET), "PG_SUBNET")
    need(ipaddress.ip_address(GW) in ipaddress.ip_network(SUBNET), "GW_SUBNET")
    need(not ipaddress.ip_network(SUBNET).overlaps(ipaddress.ip_network(PEER_NET)), "SUBNET_OVERLAP")
    need(all(len(x)<=15 for x in (BR,VH,VP)), "INTERFACE_LENGTH")
    expected_rejection(lambda:require_free(NAME,[NAME],"CONTAINER_COLLISION"),"CONTAINER_COLLISION")
    expected_rejection(lambda:check_owner("network",{"Id":"actual","Name":NAME,"Labels":{"ts.ee.run":"foreign"}},"actual","owned"),"OWNER_MISMATCH")
    # A listening but silent TCP endpoint must not satisfy the negative oracle.
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1",0));listener.listen(1)
        port=listener.getsockname()[1]
        listener.settimeout(5)
        def silent():
            with listener.accept()[0]:
                time.sleep(.2)
        thread=threading.Thread(target=silent)
        thread.start()
        try:
            p=call(sys.executable,"-c",PROBE,"4","tcp","127.0.0.1",str(port),"deny",check=False,timeout=5)
            need(p.returncode==3,"FALSE_TCP_DENY")
        finally:
            thread.join(6)
            need(not thread.is_alive(),"SOURCE_TEST_THREAD")
    # Positive/negative local echo and local DNS wire response in a separate
    # unprivileged process are covered by the runtime's real listener oracles.
    emit("SOURCE_SELFTEST_PASS", scope="syntax_static_constants_and_tcp_accept_negative_control")

def main():
    selftest()
    preflight()
    run = os.environ["GITHUB_RUN_ID"]
    need(bool(re.fullmatch(r"\d+", run)), "RUN_ID")
    # Read all baseline/preconditions before first external or filesystem effect.
    baseline, base_fw = inventory(), stable_absent(out,firewall)
    raw_namespace=os.readlink("/proc/self/ns/net")
    raw_birth=None
    need(not raw_direct_matches(out("iptables-save", "-c"), BR, PG, PORT), "DIRECT_DROP_COLLISION")
    temp=pathlib.Path("/tmp")/("ts-ee-t1-"+run)
    def absent_temp():
        try:temp.lstat()
        except FileNotFoundError:return True
        return False
    need(absent_temp(),"TEMP_COLLISION")
    emit("BASELINE",inventory=baseline,firewall_sha256={k:digest(v) for k,v in base_fw.items()})
    rules, children = [], []
    known_rules={"iptables-save":set(),"ip6tables-save":set()}
    nid = cid = None
    peer_created = veth_created = False
    peer_inode = veth_index = None
    temp_intent=False
    temp_identity=None
    image_effect="NONE"
    image_id=None
    pending = set()
    failure = None

    def begin(label):
        need(not pending,"UNRECONCILED_SETUP_INTENT")
        pending.add(label)

    def settled(label):
        need(pending=={label},"SETUP_INTENT_IDENTITY")
        pending.remove(label)

    def rule(tool, chain, tag, *match):
        need(match[-2]=="-j","RULE_TARGET")
        spec = [*match[:-2], "-m", "comment", "--comment", TAG + "-" + tag, *match[-2:]]
        need(call(tool, "-w", "-C", chain, *spec, check=False).returncode == 1, "RULE_EXISTS_OR_UNAVAILABLE")
        # Record intent before insertion; cleanup reconciles exact tagged rule existence.
        label="rule-insert:"+tag
        begin(label)
        rules.append((tool,chain,spec))
        call(tool, "-w", "-I", chain, "1", *spec)
        call(tool, "-w", "-C", chain, *spec)
        settled(label)
    def count(tool, chain, tag):
        lines = [l for l in out(tool,"-w","-L",chain,"-v","-n","-x").splitlines()
                 if "/* "+TAG+"-"+tag+" */" in l]
        need(len(lines)==1 and lines[0].split()[0].isdigit(), "COUNTER_ID")
        return int(lines[0].split()[0])
    def sink(prefix, addr, kind, label):
        sink_ports_free(prefix,addr,53 if kind=="dns" else 15432)
        log=temp/(label+".log")
        f=log.open("x")
        intent="sink-launch:"+label
        begin(intent)
        try:p=subprocess.Popen([*prefix,sys.executable,"-u","-c",SINK,addr,kind],stdout=f,stderr=f)
        except BaseException:
            f.close()
            raise
        children.append((p,f))
        settled(intent)
        for _ in range(30):
            if log.read_text().splitlines()[:1]==["READY"]: return log
            need(p.poll() is None,"SINK_EXIT")
            time.sleep(.1)
        raise RuntimeError("SINK_READY")
    def probe(prefix, fam, proto, addr, mode, port=15432):
        call(*prefix,sys.executable,"-c",PROBE,str(fam),proto,addr,str(port),mode,timeout=5)
    def denied(prefix,fam,proto,addr,tool,chain,tag,port=15432):
        before=count(tool,chain,tag)
        probe(prefix,fam,proto,addr,"deny",port)
        after=count(tool,chain,tag)
        if after <= before:
            emit("DENY_COUNTER_MISSING",tag=tag,protocol=proto,family=fam,chain=chain,before=before,after=after)
        need(after>before,"DENY_COUNTER")
        emit("DENY_PASS",tag=tag,protocol=proto,before=before,after=after)
    def admin(sql):
        return out("docker","exec",cid,"psql","-X","-v","ON_ERROR_STOP=1","-U","postgres","-d","postgres","-Atqc",sql)
    try:
        # Account for acquisition intent even if the pull or identity query fails.
        image_effect="UNKNOWN"
        emit("IMAGE_ACQUISITION_INTENT",digest=IMAGE.split("@")[1])
        call("docker","pull","--platform","linux/amd64",IMAGE,timeout=150)
        image=json.loads(out("docker","image","inspect",IMAGE))[0]
        need(image["Os"]=="linux" and image["Architecture"]=="amd64" and
             any(x.endswith(IMAGE.split("@")[1]) for x in image["RepoDigests"]),"IMAGE_PIN")
        image_id=image["Id"]
        image_effect="CONFIRMED"
        emit("IMAGE_ACQUIRED",image_id=image_id,digest=IMAGE.split("@")[1],image_effect=image_effect)
        need(inventory()==baseline and firewall()==base_fw,"POST_IMAGE_BASELINE_DRIFT")
        temp_intent=True
        begin("temp-create")
        temp.mkdir(mode=0o755,exist_ok=False)
        st=temp.lstat()
        need(stat.S_ISDIR(st.st_mode) and st.st_uid==os.geteuid(),"TEMP_OWNER")
        temp_identity=(st.st_dev,st.st_ino,st.st_uid)
        settled("temp-create")
        # Build certificate material before fixture activation. UID is read from the pinned image
        # in a disposable network-none helper; auto-removal and baseline equality are required.
        helper = NAME+"-uid"
        need(helper not in out("docker","ps","-a","--format","{{.Names}}").splitlines(),"HELPER_COLLISION")
        begin("uid-helper")
        pguid = out("docker","run","--rm","--pull=never","--network","none","--name",helper,
                    "--label","ts.ee.run="+run,"--entrypoint","id",IMAGE,"-u","postgres")
        need(pguid.isdigit() and inventory()==baseline,"UID_HELPER_RESIDUAL")
        settled("uid-helper")
        ca, cert = temp/"ca", temp/"cert"
        ca.mkdir(mode=0o700);cert.mkdir(mode=0o755)
        call("openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-sha256","-keyout",str(ca/"key"),"-out",str(ca/"ca.crt"),"-subj","/CN=TS EE synthetic CA")
        call("openssl","req","-newkey","rsa:2048","-nodes","-keyout",str(cert/"server.key"),"-out",str(ca/"server.csr"),"-subj","/CN=localhost")
        (ca/"ext").write_text("subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n")
        call("openssl","x509","-req","-in",str(ca/"server.csr"),"-CA",str(ca/"ca.crt"),"-CAkey",str(ca/"key"),"-CAcreateserial","-out",str(cert/"server.crt"),"-days","1","-sha256","-extfile",str(ca/"ext"))
        client_ca=temp/"client-ca.crt";shutil.copyfile(ca/"ca.crt",client_ca);os.chmod(client_ca,0o644)
        os.chown(cert/"server.key",int(pguid),-1);os.chmod(cert/"server.key",0o600);os.chmod(cert/"server.crt",0o644)
        # Reserve an exact normal NAT bridge with IPv6 disabled, not host/internal networking.
        begin("network-create")
        nid=out("docker","network","create","--driver","bridge","--subnet",SUBNET,"--gateway",GW,
                "--ipv6=false","--opt","com.docker.network.bridge.name="+BR,
                "--opt","com.docker.network.bridge.gateway_mode_ipv4=nat",
                "--label","ts.ee.run="+run,NET)
        need(bool(re.fullmatch(r"[a-f0-9]{64}",nid)),"NETWORK_ID")
        n=verify_owner("network",nid,run)
        need(n["Driver"]=="bridge" and not n["Internal"] and not n["EnableIPv6"] and not n["Containers"],"NETWORK_BINDING")
        def check_network(n):
            need(n["Driver"]=="bridge" and not n["Internal"] and not n["EnableIPv6"],"NETWORK_MODE")
            need(n["Options"].get("com.docker.network.bridge.name")==BR and
                 n["Options"].get("com.docker.network.bridge.gateway_mode_ipv4")=="nat","BRIDGE_BINDING")
            need(n["IPAM"]["Config"]==[{"Subnet":SUBNET,"Gateway":GW}],"NETWORK_IPAM")
            bridge=links().get(BR)
            need(bridge is not None,"BRIDGE_ABSENT")
            info=json.loads(out("ip","-j","-d","link","show","dev",BR))
            need(len(info)==1 and info[0]["ifindex"]==bridge and info[0].get("linkinfo",{}).get("info_kind")=="bridge","BRIDGE_IDENTITY")
            return bridge
        bridge_index=check_network(n)
        settled("network-create")
        # Restrict owned bridge before starting PG. Allow only exact established PG replies
        # and the explicitly local synthetic DNS sink; no external resolver or broad egress.
        rule("iptables","INPUT","input-deny","-i",BR,"-j","DROP")
        rule("iptables","INPUT","peer-published-deny","-i",VH,"-s",REMOTE,"-d",HOST,"-p","tcp","--dport","5432","-j","DROP")
        rule("iptables","INPUT","pg-reply","-i",BR,"-s",PG,"-p","tcp","--sport","5432","-m","conntrack","--ctstate","ESTABLISHED","-j","ACCEPT")
        for proto in ("tcp","udp"):
            rule("iptables","INPUT","dns-"+proto,"-i",BR,"-s",PG,"-d",GW,"-p",proto,"--dport","53","-j","ACCEPT")
        rule("iptables","DOCKER-USER","forward-out","-i",BR,"-j","DROP")
        rule("iptables","DOCKER-USER","forward-in","-o",BR,"-j","DROP")
        rule("ip6tables","INPUT","v6-in","-i",BR,"-j","DROP")
        rule("ip6tables","FORWARD","v6-out","-i",BR,"-j","DROP")
        rule("ip6tables","FORWARD","v6-forward-in","-o",BR,"-j","DROP")
        rule("iptables","OUTPUT","uid-deny","-m","owner","--uid-owner",str(UID),"-j","REJECT")
        rule("iptables","OUTPUT","uid-loop","-m","owner","--uid-owner",str(UID),"-d","127.0.0.0/8","-j","ACCEPT")
        rule("iptables","OUTPUT","uid-pg","-m","owner","--uid-owner",str(UID),"-p","tcp","-d",PG,"--dport","5432",
             "-m","conntrack","--ctorigdst","127.0.0.1","--ctorigdstport","5432","-j","ACCEPT")
        rule("ip6tables","OUTPUT","uid-v6","-m","owner","--uid-owner",str(UID),"-j","REJECT")
        # Bind exact canonical renderings plus checked full specs and order.
        def verify_rules():
            forward_hook()
            result={}
            for tool,chain in sorted(set((t,c) for t,c,_ in rules)):
                specs=[spec for t,c,spec in reversed(rules) if t==tool and c==chain]
                expected=[spec[spec.index("--comment")+1] for spec in specs]
                for spec in specs:call(tool,"-w","-C",chain,*spec)
                actual=[l for l in out(tool,"-w","-S",chain).splitlines() if l.startswith("-A "+chain+" ")]
                prefix=owned_rule_prefix(actual,expected)
                result[(tool,chain)]=prefix
                known_rules[tool+"-save"].update(prefix)
            return result
        before_rules=verify_rules()
        dnslog=sink([],GW,"dns","dns")
        hostlog=sink([],GW,"echo","host")
        looplog=sink([],"127.0.0.1","echo","loop")
        sink([],"::1","echo","loop6")
        # Local-only peer for actual forwarded traffic; it has no default route.
        begin("peer-setup")
        call("ip","netns","add",PEER);peer_created=True
        peer_inode=os.stat("/run/netns/"+PEER).st_ino
        call("ip","link","add",VH,"type","veth","peer","name",VP);veth_created=True
        veth_index=json.loads(out("ip","-j","link","show","dev",VH))[0]["ifindex"]
        call("ip","link","set",VP,"netns",PEER)
        call("ip","addr","add",HOST+"/30","dev",VH);call("ip","link","set",VH,"up")
        call("ip","-n",PEER,"addr","add",REMOTE+"/30","dev",VP)
        call("ip","-n",PEER,"link","set",VP,"up");call("ip","-n",PEER,"link","set","lo","up")
        call("ip","-n",PEER,"route","add",SUBNET,"via",HOST)
        need(not out("ip","-n",PEER,"route","show","default"),"PEER_DEFAULT_ROUTE")
        settled("peer-setup")
        peerlog=sink(probe_prefix(peer=True),REMOTE,"echo","peer")
        peerhostlog=sink([],HOST,"echo","peer-host")
        route=json.loads(out("ip","-n",PEER,"-j","route","get",PG))
        need(len(route)==1 and route[0].get("dev")==VP and route[0].get("gateway")==HOST and
             route[0].get("prefsrc")==REMOTE,"PEER_ROUTE_BINDING")
        need(os.stat("/run/netns/"+PEER).st_ino==peer_inode and links().get(VH)==veth_index,"PEER_OWNER_BINDING")
        probe(probe_prefix(peer=True),4,"tcp",HOST,"allow")
        stable_absent(out,firewall)
        begin("container-create-start")
        cid=out("docker","run","-d","--pull=never","--name",NAME,"--label","ts.ee.run="+run,
                "--network",NET,"--ip",PG,"--publish","127.0.0.1:5432:5432","--dns",GW,
                "--sysctl","net.ipv6.conf.all.disable_ipv6=1","--sysctl","net.ipv6.conf.default.disable_ipv6=1",
                "-e","POSTGRES_PASSWORD="+ADMIN,"-v",str(cert)+":/t1-certs:ro",IMAGE,
                "-c","ssl=on","-c","ssl_cert_file=/t1-certs/server.crt","-c","ssl_key_file=/t1-certs/server.key")
        need(bool(re.fullmatch(r"[a-f0-9]{64}",cid)),"CONTAINER_ID")
        c=verify_owner("container",cid,run)
        need(c["Image"]==image["Id"] and c["HostConfig"]["Dns"]==[GW],"CONTAINER_IMAGE_DNS")
        need(c["HostConfig"]["PortBindings"]=={"5432/tcp":[{"HostIp":"127.0.0.1","HostPort":"5432"}]},"PORT_BINDING")
        need(set(c["NetworkSettings"]["Networks"])=={NET} and c["NetworkSettings"]["Networks"][NET]["NetworkID"]==nid
             and c["NetworkSettings"]["Networks"][NET]["IPAddress"]==PG,"CONTAINER_NETWORK")
        network=verify_owner("network",nid,run)
        need(set(network["Containers"])=={cid} and check_network(network)==bridge_index,"NETWORK_MEMBERS")
        need(verify_rules()==before_rules,"POST_ACTIVATION_RULE_IDENTITY_OR_ORDER")
        for tool in ("iptables","ip6tables"):
            need(out(tool,"--version")==tool+" v1.8.10 (nf_tables)","POST_ACTIVATION_BACKEND")
        restricted_identity()
        need(c["NetworkSettings"]["Ports"].get("5432/tcp")==[{"HostIp":"127.0.0.1","HostPort":"5432"}],"EFFECTIVE_PORT_BINDING")
        emit("POST_ACTIVATION_RULES_PASS",scope="exact checked owned specs, canonical prefix equality, first DOCKER-USER hook, dual backend")
        pid=c["State"]["Pid"];need(isinstance(pid,int) and pid>0,"CONTAINER_PID")
        need(not out("nsenter","-t",str(pid),"-n","--","ip","-6","addr","show","scope","global"),"IPV6_GLOBAL")
        need(out("nsenter","-t",str(pid),"-n","--","sysctl","-n","net.ipv6.conf.all.disable_ipv6")=="1","IPV6_DISABLED")
        resolv=out("docker","exec",cid,"cat","/etc/resolv.conf")
        need([l.split()[1] for l in resolv.splitlines() if l.startswith("nameserver ")]==["127.0.0.11"],"EMBEDDED_DNS")
        raw_birth=stable_active(out,firewall,BR,PG,PORT,raw_direct_matches)
        emit("RAW_BIRTH_BOUND",table=raw_birth["table"]["handle"],chain=raw_birth["chain"]["handle"],
             rule=raw_birth["rule_handle"],namespace=raw_namespace)
        settled("container-create-start")
        emit("OWNED_NETWORK_PASS",network=nid,container=cid,ip=PG,dns=GW)
        for proto in ("tcp","udp"):
            # Actual listeners first, then denied traffic and rule counters.
            probe([],4,proto,GW,"allow")
            probe([],4,proto,REMOTE,"allow")
            probe([],6,proto,"::1","allow")
            probe(probe_prefix(restricted=True),4,proto,"127.0.0.1","allow")
            denied(probe_prefix(restricted=True),4,proto,GW,"iptables","OUTPUT","uid-deny")
            denied(probe_prefix(restricted=True),6,proto,"::1","ip6tables","OUTPUT","uid-v6")
            denied(probe_prefix(pid=pid),4,proto,GW,"iptables","INPUT","input-deny")
            denied(probe_prefix(pid=pid),4,proto,REMOTE,"iptables","DOCKER-USER","forward-out")
        # TCP from a routed peer toward the real PG listener must match the ingress deny.
        # Readiness is confirmed through the owned admin socket before lease admission.
        for _ in range(45):
            p=call("docker","exec","-e","PGPASSWORD="+ADMIN,"-e","PGSSLMODE=require","-e","PGCONNECT_TIMEOUT=2",
                   cid,"psql","-X","-h","127.0.0.1","-U","postgres","-d","postgres","-Atqc",
                   "SELECT current_setting('server_version_num')||':'||ssl::text FROM pg_stat_ssl WHERE pid=pg_backend_pid()",check=False,timeout=5)
            if p.returncode==0:
                need(p.stdout.strip()=="180007:true","PG_VERSION_TLS");break
            time.sleep(1)
        else: raise RuntimeError("PG_NOT_READY")
        # Docker 28.0.4 NAT direct access drops published TCP in raw PREROUTING.
        # Never remove or disable Docker's native protection to force a later counter.
        def native_direct_count():
            matched=raw_direct_matches(out("iptables-save","-c"), BR, PG, PORT)
            need(len(matched)==1,"NATIVE_DIRECT_DROP_IDENTITY")
            return matched[0]
        before=native_direct_count()
        probe(probe_prefix(peer=True),4,"tcp",PG,"deny",PORT)
        after=native_direct_count()
        need(after>before,"NATIVE_DIRECT_DROP_COUNTER")
        emit("NATIVE_DIRECT_DROP_OBSERVED",table="raw",chain="PREROUTING",
             protocol="tcp",before=before,after=after,destination=PG,port=PORT,bridge=BR)
        # Independently witness owner-controlled filter policy on a live, unpublished
        # echo service inside the owned container network namespace, TCP and UDP.
        # The original UDP 5432 target had no proven UDP listener.
        sink(probe_prefix(pid=pid),PG,"echo","container-echo")
        for proto in ("tcp","udp"):
            probe(probe_prefix(pid=pid),4,proto,PG,"allow")
            denied(probe_prefix(peer=True),4,proto,PG,"iptables","DOCKER-USER","forward-in")
        probe(probe_prefix(peer=True),4,"tcp",HOST,"allow")
        denied(probe_prefix(peer=True),4,"tcp",HOST,"iptables","INPUT","peer-published-deny",5432)
        need(verify_rules()==before_rules,"FINAL_ACTIVE_RULE_IDENTITY_OR_ORDER")
        for proto in ("udp","tcp"):
            call(*probe_prefix(pid=pid),sys.executable,"-c",DNS,proto,"127.0.0.11",timeout=8)
        dnsseen=dnslog.read_text()
        need("DNS_UDP\n" in dnsseen and "DNS_TCP\n" in dnsseen,"LOCAL_DNS_SINK")
        emit("DNS_AND_IPV6_PASS",explicit_resolver=GW,embedded="127.0.0.11",ipv6_disabled=True)
        admin("REVOKE ALL ON DATABASE postgres FROM PUBLIC; CREATE ROLE t1_lease LOGIN PASSWORD 'synthetic-t1-only' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION; GRANT CONNECT ON DATABASE postgres TO t1_lease; REVOKE CREATE ON SCHEMA public FROM PUBLIC; ALTER ROLE t1_lease SET default_transaction_read_only=on")
        admin("CREATE TABLE public.t1_readonly_probe (v integer NOT NULL); INSERT INTO public.t1_readonly_probe VALUES (1); GRANT SELECT ON public.t1_readonly_probe TO t1_lease")
        env={"PATH":os.environ["PATH"],"HOME":str(temp),"PGPASSWORD":PW,"PGCONNECT_TIMEOUT":"5",
             "PGSSLMODE":"verify-full","PGSSLROOTCERT":str(client_ca),"PGAPPNAME":ATTEMPT}
        sql="SELECT pg_backend_pid(),current_user,current_setting('server_version_num'),current_setting('transaction_read_only'),ssl,(SELECT v FROM public.t1_readonly_probe) FROM pg_stat_ssl WHERE pid=pg_backend_pid()"
        p=call(*probe_prefix(restricted=True),"psql","-X","-v","ON_ERROR_STOP=1","-d",
               "host=localhost hostaddr=127.0.0.1 port=5432 dbname=postgres user=t1_lease","-At","-F","|","-c",sql,env=env,timeout=12)
        cols=p.stdout.strip().split("|")
        need(len(cols)==6 and cols[0].isdigit() and cols[1:]==[ROLE,"180007","on","t","1"],"TLS_LEASE")
        backend=int(cols[0])
        # psql exit 0 and independent admin query. No second lease/automatic replay.
        for _ in range(15):
            if admin(f"SELECT count(*) FROM pg_stat_activity WHERE pid={backend}")=="0":break
            time.sleep(.2)
        else:raise RuntimeError("BACKEND_RESIDUAL")
        emit("TLS_LEASE_PASS",backend_pid=backend,backend_absent=True,client_exit=0,role=ROLE,peer="localhost",sslmode="verify-full")
        # A default read-only setting alone is not an authorization boundary.
        # Explicitly try a write in a read-write transaction against the synthetic table.
        neg_env={**env,"PGAPPNAME":ATTEMPT+"-write-negative"}
        need(bool(re.fullmatch(r"[A-Za-z0-9-]{1,63}",neg_env["PGAPPNAME"])),"NEGATIVE_APP_ID")
        neg=call(*probe_prefix(restricted=True),"psql","-X","-v","ON_ERROR_STOP=1","-v","VERBOSITY=verbose","-d",
                 "host=localhost hostaddr=127.0.0.1 port=5432 dbname=postgres user=t1_lease",
                 "-c","BEGIN READ WRITE; INSERT INTO public.t1_readonly_probe VALUES (2)",env=neg_env,check=False,timeout=12)
        need(neg.returncode!=0 and bool(re.search(r"ERROR:\s+42501:",neg.stderr)),"WRITE_AUTHORIZATION_NEGATIVE")
        need(admin("SELECT count(*)||':'||min(v)||':'||max(v) FROM public.t1_readonly_probe")=="1:1:1","WRITE_NEGATIVE_STATE")
        for _ in range(15):
            if admin("SELECT count(*) FROM pg_stat_activity WHERE application_name='"+neg_env["PGAPPNAME"]+"'")=="0":break
            time.sleep(.2)
        else:raise RuntimeError("NEGATIVE_BACKEND_RESIDUAL")
        emit("WRITE_AUTHORIZATION_NEGATIVE_PASS",sqlstate="42501",state_unchanged=True,backend_absent=True)
    except BaseException as e:
        failure=str(e)
        emit("EXPERIMENT_FAILED",reason=failure,pending_intents=sorted(pending))
    finally:
        # Reconcile known original children first, independently of uncertain
        # fixture setup. A successful inventory is not a terminal mutation receipt.
        errors=[]
        retained=[]
        def clean(label,action):
            try:
                action()
                return True
            except BaseException as e:
                errors.append(label+":"+str(e))
                return False
        joined=True
        for p,f in reversed(children):
            def close_child(p=p,f=f):
                if p.poll() is None:
                    p.terminate()
                rc=p.wait(timeout=5)
                need(isinstance(rc,int) and p.returncode==rc,"SINK_JOIN_UNPROVEN")
                f.close()
            if not clean("sink",close_child):
                joined=False
        # Any unreconciled setup mutation, unknown image acquisition or
        # unjoined helper retains ALL potentially dependent fixture resources.
        release_allowed=not pending and joined and image_effect!="UNKNOWN"
        fixture_absent=False
        if release_allowed and cid and re.fullmatch(r"[a-f0-9]{64}",cid):
            def drop_c():
                verify_owner("container",cid,run)
                need(raw_birth is not None and stable_active(out,firewall,BR,PG,PORT,raw_direct_matches)==raw_birth,
                    "RAW_BIRTH_CHANGED_BEFORE_CONTAINER_REMOVAL")
                call("docker","rm","-fv",cid,timeout=30)
            release_allowed=clean("container",drop_c)
        if release_allowed:
            def observe_absence():
                nonlocal fixture_absent
                fixture_absent=inventory()["containers"]==baseline["containers"]
                need(fixture_absent,"CONTAINER_INVENTORY_DRIFT")
            release_allowed=clean("container_absence",observe_absence)
        if release_allowed and peer_created:
            def drop_peer():
                need(peer_inode is not None and os.stat("/run/netns/"+PEER).st_ino==peer_inode,"PEER_OWNER")
                call("ip","netns","del",PEER)
                need(PEER not in [x.split()[0] for x in inventory()["namespaces"]],"PEER_RESIDUAL")
            release_allowed=clean("peer",drop_peer)
        if release_allowed and veth_created:
            def drop_veth():
                observed=links()
                if VH in observed:
                    need(veth_index is not None and observed[VH]==veth_index,"VETH_OWNER")
                    call("ip","link","del",VH)
                need(VH not in links(),"VETH_RESIDUAL")
            release_allowed=clean("veth",drop_veth)
        # Keep the owned containment rules installed through the exact
        # network removal. A failed removal cannot authorize later teardown.
        if release_allowed and nid and re.fullmatch(r"[a-f0-9]{64}",nid):
            def drop_n():
                n=verify_owner("network",nid,run);need(not n["Containers"],"NETWORK_FOREIGN_MEMBER")
                call("docker","network","rm",nid)
                need(inventory()["networks"]==baseline["networks"],"NETWORK_RESIDUAL")
            release_allowed=clean("network",drop_n)
        for tool,chain,spec in reversed(rules):
            if not release_allowed:
                break
            def drop_rule(tool=tool,chain=chain,spec=spec):
                current=out(tool,"-w","-S",chain)
                tag=spec[spec.index("--comment")+1]
                matches=[l for l in current.splitlines() if re.search(r"--comment\s+\"?"+re.escape(tag)+r"\"?(?:\s|$)",l)]
                if matches:
                    need(len(matches)==1,"RULE_OWNER_COLLISION")
                    call(tool,"-w","-C",chain,*spec)
                    call(tool,"-w","-D",chain,*spec)
                    need(not any(tag in l for l in out(tool,"-w","-S",chain).splitlines()),"RULE_RESIDUAL")
            release_allowed=clean("rule",drop_rule)
        if release_allowed and temp_intent:
            def drop_temp():
                if absent_temp():return
                st=temp.lstat()
                need(temp_identity is not None and stat.S_ISDIR(st.st_mode) and
                     (st.st_dev,st.st_ino,st.st_uid)==temp_identity,"TEMP_OWNER_UNPROVEN")
                shutil.rmtree(temp)
                need(absent_temp(),"TEMP_RESIDUAL")
            release_allowed=clean("temp",drop_temp)
        if release_allowed:
            # All owned fixture mutations are settled, no pending intents, all
            # children joined, exact container/network teardown already verified.
            release_allowed=clean("raw-structure",lambda:restore_residual(
                out=out,firewall=firewall,inventory=inventory,baseline=baseline,base_fw=base_fw,
                birth=raw_birth,namespace=raw_namespace,run=run,attempt=ATTEMPT,emit=emit,
                fixture_links=links,owned_links=(BR,VH,VP),temp_absent=absent_temp))
        if not release_allowed:
            # These are retention candidates, not assertions that every named
            # resource exists. No guessed ownership or additional mutation.
            retained=["containment","network","namespace","veth","fixture-temp"]
            errors.append("DEPENDENT_TEARDOWN_WITHHELD")
            emit("DEPENDENCIES_RETAINED",pending_intents=sorted(pending),
                 children_joined=joined,image_effect=image_effect,resources=retained,
                 network_id=nid,container_id=cid,temp_path=str(temp))
        # The SAME final observations drive both receipt and status, not an earlier comparison.
        after_inv=after_fw=observed=None
        final_links=None
        temp_absent=None
        try:
            after_inv=inventory()
            observed,final_raw=stable_readback(out,firewall)
            after_fw={k:digest(v) for k,v in observed.items()}
            final_links=links()
            temp_absent=absent_temp()
            for table in base_fw:
                if observed[table]!=base_fw[table]:
                    emit("FIREWALL_DELTA",tool=table,**firewall_delta_summary(base_fw[table],observed[table],
                         known=known_rules[table],scope=(BR,PG,PORT)))
            errors.extend(final_equality(baseline,base_fw,after_inv,observed,final_links,(BR,VH,VP),temp_absent))
            need(final_raw==[],"RAW_NATIVE_FINAL_RESIDUAL")
        except BaseException as e:
            errors.append("final_readback:"+str(e))
        cleanup_ok=not errors and not pending and joined and release_allowed and image_effect!="UNKNOWN"
        emit("CLEANUP",status="PASS" if cleanup_ok else "UNKNOWN",errors=errors,
             inventory_after=after_inv,firewall_after_sha256=after_fw,
             firewall_baseline_sha256={k:digest(v) for k,v in base_fw.items()},
             owned_links_absent=final_links is not None and not set(final_links).intersection((BR,VH,VP)),
             temp_absent=temp_absent,image_effect=image_effect,image_id=image_id,
             pending_intents=sorted(pending),children_joined=joined,retention_candidates=retained,
             effect_unknown=not cleanup_ok)
        status="PASS" if not failure and cleanup_ok else ("FAIL_CLEANUP_CONFIRMED" if cleanup_ok else "STOP_RECONCILE_UNKNOWN")
        emit("TERMINAL",status=status,reason=failure,cleanup_errors=errors,Product_effect="NONE",
             network_id=nid,container_id=cid,earlier_container_inventory_equal=fixture_absent,
             image_effect=image_effect,image_id=image_id,pending_intents=sorted(pending),
             children_joined=joined,retention_candidates=retained,
             scope="synthetic transport only; no Product execution")
        return 0 if status=="PASS" else 1

if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:
        selftest()
    elif not sys.argv[1:]:
        emit("BLOCKED_PRECONDITION",reason="SOURCE_ONLY_NOT_ADMITTED",Product_effect="NONE")
        sys.exit(2)
    else:
        sys.exit(2)
