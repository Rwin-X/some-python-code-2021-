"""nftables backend, log parsing and LAN discovery. No Qt imports."""
import ipaddress, json, os, re, shutil, socket, subprocess, sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

TABLE = "inet netward"
STORE = Path.home() / ".config" / "netward" / "rules.json"
LIVE = sys.platform.startswith("linux") and os.geteuid() == 0 and bool(shutil.which("nft"))
CHAINS = {"in": "input", "forward": "forward", "out": "output"}
SENSITIVE = {"22", "23", "445", "3389", "5900"}


@dataclass
class Rule:
    action: str
    direction: str
    ip: str = ""
    proto: str = "any"
    port: str = ""

    def __post_init__(self):
        if self.action not in ("drop", "accept") or self.direction not in CHAINS:
            raise ValueError("Invalid action or direction")
        if self.proto not in ("any", "tcp", "udp"):
            raise ValueError("Invalid protocol")
        if self.ip:
            if "%" in self.ip:
                raise ValueError("Scoped addresses are not supported")
            self.ip = str(ipaddress.ip_network(self.ip, strict=False))
        if self.port:
            if self.proto == "any" or not (self.port.isdigit() and 0 < int(self.port) < 65536):
                raise ValueError("Port must be 1-65535 and needs tcp or udp")

    def match(self):
        parts = []
        if self.ip:
            family = "ip6" if ":" in self.ip else "ip"
            side = "daddr" if self.direction == "out" else "saddr"
            parts.append(f"{family} {side} {self.ip}")
        if self.port:
            parts.append(f"{self.proto} dport {self.port}")
        elif self.proto != "any":
            parts.append(f"meta l4proto {self.proto}")
        return " ".join(parts)


def render(rules, deny_inbound):
    lines = [f"table {TABLE}", f"delete table {TABLE}", f"table {TABLE} {{"]
    for direction, chain in CHAINS.items():
        policy = "drop" if deny_inbound and chain == "input" else "accept"
        lines.append(f"chain {chain} {{ type filter hook {chain} priority 0; policy {policy};")
        if chain == "input":
            lines.append('iifname "lo" accept')
        if chain == "output":
            lines.append('oifname "lo" accept')
        for r in (r for r in rules if r.direction == direction):
            tag = "DROP" if r.action == "drop" else "ALLOW"
            lines.append(f'{r.match()} limit rate 10/second log prefix "NW {tag} "')
            lines.append(f"{r.match()} {r.action}".strip())
        lines.append("ct state established,related accept")
        if chain == "input":
            if deny_inbound:
                lines += ["meta l4proto { icmp, ipv6-icmp } accept", "udp dport { 68, 546 } accept"]
            tag = "DROP" if deny_inbound else "ALLOW"
            lines.append(f'ct state new limit rate 5/second log prefix "NW {tag} "')
        lines.append("}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _run(args, text=None):
    done = subprocess.run(args, input=text, capture_output=True, text=True, timeout=15)
    if done.returncode:
        raise RuntimeError(done.stderr.strip() or "command failed")
    return done.stdout


def apply(rules, deny_inbound):
    if LIVE:
        script = render(rules, deny_inbound)
        _run(["nft", "-c", "-f", "-"], script)
        _run(["nft", "-f", "-"], script)


def disable():
    if LIVE:
        _run(["nft", "-f", "-"], f"table {TABLE}\ndelete table {TABLE}\n")


def save(rules):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps([asdict(r) for r in rules], indent=2))


def load():
    try:
        return [Rule(**item) for item in json.loads(STORE.read_text())]
    except (OSError, ValueError, TypeError):
        return []


class Analyzer:
    """Turns kernel log lines into rows and flags scans and floods."""

    def __init__(self):
        self.ports, self.drops = defaultdict(set), defaultdict(int)

    def parse(self, line):
        found = re.search(r"NW (DROP|ALLOW) ", line)
        if not found:
            return None
        f = dict(re.findall(r"(\w+)=(\S*)", line))
        src, port, level = f.get("SRC", ""), f.get("DPT", ""), found[1]
        if level == "DROP":
            self.drops[src] += 1
            self.ports[src].add(port)
            if len(self.ports[src]) >= 8:
                level = "SCAN"
            elif self.drops[src] >= 50:
                level = "FLOOD"
            elif port in SENSITIVE:
                level = "SENSITIVE"
        return [line.split()[0], level, src, f.get("DST", ""), f.get("PROTO", ""), port]


def local_ips():
    if not LIVE:
        return {"192.168.1.10"}
    return set(re.findall(r"inet6? ([0-9a-f.:]+)/", _run(["ip", "-o", "addr"])))


def scan(ctx):
    if not LIVE:
        return [("192.168.1.1", "aa:bb:cc:00:00:01", "router", "DEMO"),
                ("192.168.1.23", "aa:bb:cc:00:00:23", "phone", "DEMO")]
    dev = re.search(r"dev (\S+)", _run(["ip", "route", "show", "default"]))[1]
    cidr = re.search(r"inet (\S+)", _run(["ip", "-4", "-o", "addr", "show", "dev", dev]))[1]
    net = ipaddress.ip_interface(cidr).network
    if net.prefixlen < 24:
        net = ipaddress.ip_network(cidr.split("/")[0] + "/24", strict=False)

    def ping(host):
        if not ctx.cancelled:
            subprocess.run(["ping", "-c1", "-W1", str(host)], capture_output=True)

    with ThreadPoolExecutor(64) as pool:
        list(pool.map(ping, net.hosts()))
    result = []
    for ip, mac, state in re.findall(r"(\S+) lladdr (\S+).*?(\w+)$",
                                     _run(["ip", "-4", "neigh", "show", "dev", dev]), re.M):
        try:
            name = socket.gethostbyaddr(ip)[0]
        except OSError:
            name = ""
        result.append((ip, mac, name, state))
    return result
