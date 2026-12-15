import collections
import hashlib
import re
import shlex


def raw_direct_matches(snapshot, bridge, address, port):
    """Only exact v28 NAT published-port direct DROP; never count generic drops."""
    expected = ["-A", "PREROUTING", "-d", address + "/32", "!", "-i", bridge,
                "-p", "tcp", "-m", "tcp", "--dport", str(port), "-j", "DROP"]
    table = None
    matches = []
    for line in snapshot.splitlines():
        if line.startswith("*"):
            table = line[1:]
        elif line == "COMMIT":
            table = None
        elif table == "raw":
            m = re.fullmatch(r"\[(\d+):(\d+)\] (.*)", line)
            if m and shlex.split(m[3]) == expected:
                matches.append(int(m[1]))
    return matches


def exact_link_map(rows):
    if not isinstance(rows, list) or not rows:
        raise RuntimeError('LINK_INVENTORY_FORMAT')
    result = {}
    indexes = set()
    for row in rows:
        if not isinstance(row, dict):
            raise RuntimeError('LINK_INVENTORY_FORMAT')
        name, index = row.get('ifname'), row.get('ifindex')
        if (not isinstance(name, str) or not name or type(index) is not int or index <= 0
                or name in result or index in indexes):
            raise RuntimeError('LINK_INVENTORY_IDENTITY')
        result[name] = index
        indexes.add(index)
    if 'lo' not in result:
        raise RuntimeError('LINK_INVENTORY_LOOPBACK_MISSING')
    return result


def owned_rule_prefix(actual, expected):
    """Exact tag uniqueness/order; caller separately checks each full rule spec with -C."""
    if len(expected) != len(set(expected)) or len(actual) < len(expected):
        raise RuntimeError('RULE_ORDER')
    tags = []
    for line in actual:
        tokens = shlex.split(line)
        if tokens.count('--comment') > 1:
            raise RuntimeError('RULE_COMMENT_AMBIGUOUS')
        tag = None
        if '--comment' in tokens:
            i = tokens.index('--comment')
            if i+1 >= len(tokens):
                raise RuntimeError('RULE_COMMENT_FORMAT')
            tag = tokens[i+1]
        tags.append(tag)
    if tags[:len(expected)] != expected or any(tags.count(x) != 1 for x in expected):
        raise RuntimeError('RULE_ORDER_OR_DUPLICATE')
    return tuple(actual[:len(expected)])


def final_equality(base_inventory, base_firewall, observed_inventory, observed_firewall,
                   observed_links, owned_links, temp_absent):
    errors = []
    if observed_inventory is None or observed_inventory != base_inventory:
        errors.append('INVENTORY_DRIFT_OR_UNKNOWN')
    if observed_firewall is None or observed_firewall != base_firewall:
        errors.append('FIREWALL_DRIFT_OR_UNKNOWN')
    if not isinstance(observed_links, dict) or set(observed_links).intersection(owned_links):
        errors.append('LINK_RESIDUAL_OR_UNKNOWN')
    if temp_absent is not True:
        errors.append('TEMP_RESIDUAL_OR_UNKNOWN')
    return errors


def firewall_delta_summary(before, after, *, known=None, scope=None):
    """Strict equality is external; diagnostic attribution never waives drift.

    Match exact previously verified canonical owner lines or exact raw native DROP.
    Docker-named structures are not proof of ownership. Unknown content stays hashed.
    Detect relative order among surviving records independently of additions/removals.
    """
    known = set(known or ())
    def records(snapshot):
        table = None
        rows = []
        positions = collections.Counter()
        seen = collections.Counter()
        for line in snapshot.splitlines():
            if line.startswith('*'):
                table = line[1:]
                kind, chain = 'TABLE', ''
            elif line == 'COMMIT':
                table = None
                continue
            elif line.startswith(':'):
                kind, chain = 'CHAIN', line[1:].split()[0]
            elif line.startswith('-A '):
                kind, chain = 'RULE', shlex.split(line)[1]
            else:
                continue
            key = (table, kind, chain, line)
            seen[key] += 1
            group = (table, kind, chain if kind == 'RULE' else '')
            positions[group] += 1
            rows.append((key, seen[key], group, positions[group]))
        return rows
    b, a = records(before), records(after)
    bcounts = collections.Counter(x[0] for x in b)
    acounts = collections.Counter(x[0] for x in a)
    def classify(key):
        table, kind, chain, line = key
        if kind == 'RULE' and table == 'filter' and line in known:
            return 'EXACT_OBSERVED_OWNED_RULE'
        if scope and kind == 'RULE' and table == 'raw':
            bridge, address, port = scope
            if raw_direct_matches('*raw\n[0:0] '+line+'\nCOMMIT', bridge, address, port) == [0]:
                return 'EXACT_NATIVE_DIRECT_DROP_SIGNATURE'
        if key in (('raw','TABLE','','*raw'),
                   ('raw','CHAIN','PREROUTING',':PREROUTING ACCEPT [0:0]'),
                   ('raw','CHAIN','OUTPUT',':OUTPUT ACCEPT [0:0]')):
            return 'RAW_BUILTIN_STRUCTURE_UNATTRIBUTED'
        if kind == 'CHAIN' and table in ('filter','nat','raw') and chain in {
                'DOCKER','DOCKER-USER','DOCKER-FORWARD','DOCKER-BRIDGE','DOCKER-CT','DOCKER-ISOLATION-STAGE-1','DOCKER-ISOLATION-STAGE-2'}:
            return 'DOCKER_NAMED_STRUCTURE_UNATTRIBUTED'
        return 'UNKNOWN_OR_UNRELATED'
    def safe_name(name, allowed):
        if name in allowed:
            return name
        return 'sha256:'+hashlib.sha256(str(name).encode()).hexdigest()
    def describe(row):
        (table,kind,chain,line),occ,_,pos = row
        return {'table':safe_name(table,{'raw','filter','nat','mangle','security'}), 'kind':kind,
                'chain':safe_name(chain,{'','INPUT','OUTPUT','FORWARD','PREROUTING','POSTROUTING','DOCKER','DOCKER-USER','DOCKER-FORWARD','DOCKER-BRIDGE','DOCKER-CT'}),
                'position':pos,'occurrence':occ,'sha256':hashlib.sha256(line.encode()).hexdigest(),
                'classification':classify(row[0])}
    removed=[x for x in b if x[1]>acounts[x[0]]]
    added=[x for x in a if x[1]>bcounts[x[0]]]
    bcommon=[x for x in b if x[1]<=acounts[x[0]]]
    acommon=[x for x in a if x[1]<=bcounts[x[0]]]
    # Relative order across tables/chains and within each chain; compare only survivors.
    bseq=[(x[0],x[1]) for x in bcommon]
    aseq=[(x[0],x[1]) for x in acommon]
    moved=[]
    beforepos={key:i for i,key in enumerate(bseq)}
    for i,x in enumerate(acommon):
        key=(x[0],x[1]); prev=beforepos[key]
        if prev!=i:
            moved.append({**describe(x),'surviving_order_before':prev+1,'surviving_order_after':i+1})
    limit=32
    summary={'removed':[describe(x) for x in removed[:limit]],'added':[describe(x) for x in added[:limit]],
             'order_changed':bseq!=aseq,'order_moves':moved[:limit],
             'counts':{'removed':len(removed),'added':len(added),'order_moves':len(moved)},
             'classification_counts':dict(collections.Counter(classify(x[0]) for x in removed+added)),
             'truncated':any(len(x)>limit for x in (removed,added,moved)),
             'strict_equal':before==after,'order_or_other_drift':before!=after and bcounts==acounts}
    return summary
