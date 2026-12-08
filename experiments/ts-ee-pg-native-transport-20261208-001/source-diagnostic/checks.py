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


def firewall_delta_summary(before, after):
    """Report exact structural drift without exposing unrelated rule contents."""
    def records(snapshot):
        table = None
        result = collections.Counter()
        for line in snapshot.splitlines():
            if line.startswith("*"):
                table = line[1:]
                result[(table, "TABLE", line)] += 1
            elif line == "COMMIT":
                table = None
            elif line.startswith(":") or line.startswith("-A "):
                kind = "CHAIN" if line.startswith(":") else "RULE"
                result[(table, kind, line)] += 1
        return result
    b, a = records(before), records(after)
    def entries(delta):
        return [{"table": t, "kind": k, "sha256": hashlib.sha256(l.encode()).hexdigest(),
                 "count": n} for (t,k,l),n in sorted(delta.items())]
    return {"removed": entries(b-a), "added": entries(a-b),
            "order_or_other_drift": before != after and b == a}
