import os
import subprocess
import json
import re
import networkx as nx
from pathlib import Path
from datetime import datetime, timezone

PREFIX = "clab-ojan-multivendor-"

def run(node, *cmd):
    return subprocess.run(
        ["docker", "exec", PREFIX + node, *cmd],
        capture_output=True,
        text=True,
        timeout=15,
        check=True
    ).stdout

def bgp_frr(node):
    data = json.loads(run(
        node, "vtysh", "-c", "show bgp summary json"
    ))
    peers = data["ipv4Unicast"]["peers"]
    return sum(
        p["state"].lower() == "established"
        for p in peers.values()
    )

def bgp_nokia():
    output = run(
        "spine2", "sr_cli",
        "show network-instance default protocols bgp neighbor"
    )
    match = re.search(
        r"(\d+) configured sessions are established",
        output
    )
    if not match:
        raise RuntimeError("Status BGP Nokia tidak terbaca")
    return int(match.group(1))

def interface_up(node, interface):
    if node == "spine2":
        from pygnmi.client import gNMIclient

        ip = subprocess.check_output(
            ["docker", "inspect", "-f",
             "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
             PREFIX + node],
            text=True
        ).strip()

        with gNMIclient(
            target=(ip, 57400),
            username="admin",
            password=os.environ["NOKIA_GNMI_PASSWORD"],
            skip_verify=True,
            timeout=10
        ) as client:
            result = client.get(
                path=[f"/interface[name={interface}]/oper-state"],
                encoding="json_ietf"
            )

        values = [
            u["val"]
            for n in result["notification"]
            for u in n["update"]
        ]

        print(f"gNMI Nokia {interface}: {values}")
        return values == ["up"]

    return run(
        node, "cat",
        f"/sys/class/net/{interface}/operstate"
    ).strip() == "up"

print("=== MULTI-VENDOR VERIFIER ===")

peers = {}

for node in ["spine1", "spine2", "leaf1", "leaf2"]:
    vendor = "Nokia" if node == "spine2" else "FRR"
    count = bgp_nokia() if node == "spine2" else bgp_frr(node)
    peers[node] = count
    print(f"{node} [{vendor}]: BGP {count}/2")

graph = nx.Graph()
graph.add_nodes_from([
    "spine1", "spine2", "leaf1", "leaf2"
])

links = [
    ("leaf1", "eth1", "spine1", "eth1"),
    ("leaf1", "eth2", "spine2", "ethernet-1/1"),
    ("leaf2", "eth1", "spine1", "eth2"),
    ("leaf2", "eth2", "spine2", "ethernet-1/2")
]

link_status = {}

for a, ai, b, bi in links:
    up_a = interface_up(a, ai)
    up_b = interface_up(b, bi)
    up = up_a and up_b
    link_status[f"{a}-{b}"] = up

    if up:
        graph.add_edge(a, b)

    print(f"LINK {a} <-> {b}: {'UP' if up else 'DOWN'}")

paths = list(nx.node_disjoint_paths(
    graph, "leaf1", "leaf2"
)) if nx.has_path(graph, "leaf1", "leaf2") else []

print(f"Jalur independen: {len(paths)}")

for path in paths:
    print("JALUR:", " -> ".join(path))

def ping(source, destination):
    result = subprocess.run(
        ["docker", "exec", PREFIX + source,
         "ping", "-c", "3", "-W", "1", destination],
        capture_output=True,
        text=True,
        timeout=10
    )
    return bool(re.search(
        r"\b0% packet loss", result.stdout
    ))

forward = ping("client1", "192.168.20.10")
reverse = ping("client2", "192.168.10.10")
reachable = forward and reverse
bgp_ok = all(count == 2 for count in peers.values())

if not reachable or len(paths) == 0:
    state = "VIOLATION"
elif len(paths) < 2 or not bgp_ok:
    state = "DEGRADED"
else:
    state = "HEALTHY"

print("BGP:", "PASS" if bgp_ok else "FAIL")
print("Reachability:", "PASS" if reachable else "FAIL")
print("STATE:", state)

report = {
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "mode": "READ_ONLY",
    "bgp_peers": peers,
    "links": link_status,
    "active_paths": len(paths),
    "paths": paths,
    "reachability": reachable,
    "state": state
}

output = Path(__file__).resolve().parent / "verifier_report.json"
output.write_text(json.dumps(report, indent=2))

print("Laporan tersimpan:", output)
