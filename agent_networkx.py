import csv
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parent
LAB = "clab-ojan-fabric-"

# Topologi dan pasangan alamat BGP asli OJAN
LINKS = [
    ("leaf1", "eth1", "10.0.11.2", 65001,
     "spine1", "eth1", "10.0.11.1", 65101),

    ("leaf1", "eth2", "10.0.12.2", 65002,
     "spine2", "eth1", "10.0.12.1", 65101),

    ("leaf2", "eth1", "10.0.21.2", 65001,
     "spine1", "eth2", "10.0.21.1", 65102),

    ("leaf2", "eth2", "10.0.22.2", 65002,
     "spine2", "eth2", "10.0.22.1", 65102),
]

def run(node, *command):
    result = subprocess.run(
        ["docker", "exec", LAB + node, *command],
        capture_output=True,
        text=True,
        timeout=20
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"{node}: {result.stderr.strip()}"
        )

    return result.stdout

def main():
    print("=== OJAN NETWORKX VERIFIER ===", flush=True)

    routers = ("leaf1", "leaf2", "spine1", "spine2")
    peers = {}

    # 1. Ambil kondisi BGP langsung dari semua router
    for router in routers:
        data = json.loads(
            run(
                router,
                "vtysh",
                "-c",
                "show bgp summary json"
            )
        )

        peers[router] = data["ipv4Unicast"]["peers"]

    # 2. Bentuk graph dari link yang benar-benar aktif
    graph = nx.Graph()
    graph.add_nodes_from(routers)

    down_links = []

    for a, ia, ipb, asb, b, ib, ipa, asa in LINKS:

        a_up = run(
            a, "cat", f"/sys/class/net/{ia}/operstate"
        ).strip() == "up"

        b_up = run(
            b, "cat", f"/sys/class/net/{ib}/operstate"
        ).strip() == "up"

        ab = peers[a].get(ipb, {})
        ba = peers[b].get(ipa, {})

        bgp_ok = (
            ab.get("state") == "Established"
            and ab.get("remoteAs") == asb
            and ba.get("state") == "Established"
            and ba.get("remoteAs") == asa
        )

        if a_up and b_up and bgp_ok:
            graph.add_edge(a, b)
            print(f"LINK {a} <-> {b}: UP")
        else:
            down_links.append(f"{a}<->{b}")
            print(f"LINK {a} <-> {b}: DOWN")

    # 3. Hitung jalur independen antara dua leaf
    if nx.has_path(graph, "leaf1", "leaf2"):
        paths = list(
            nx.edge_disjoint_paths(
                graph, "leaf1", "leaf2"
            )
        )
    else:
        paths = []

    # 4. Periksa rute ke jaringan Client 2
    routes = run(
        "leaf1",
        "vtysh",
        "-c",
        "show ip route bgp"
    )

    route_ok = any(
        line.strip().startswith(
            "B>* 192.168.20.0/24 "
        )
        for line in routes.splitlines()
    )

    # 5. Periksa konektivitas sebenarnya
    ping = subprocess.run(
        [
            "docker", "exec",
            LAB + "client1",
            "ping", "-c", "2", "-W", "2",
            "192.168.20.10"
        ],
        capture_output=True,
        text=True,
        timeout=15
    )

    if ping.returncode not in (0, 1):
        raise RuntimeError(
            "Perintah ping gagal: " + ping.stderr
        )

    reachable = ping.returncode == 0

    # 6. Tentukan kondisi jaringan
    if len(paths) >= 2 and route_ok and reachable:
        state = "HEALTHY"
        action = "Tidak perlu perubahan konfigurasi"

    elif paths and route_ok and reachable:
        state = "DEGRADED"
        action = "Periksa link/BGP yang bermasalah"

    else:
        state = "VIOLATION"
        action = "Investigasi penyebab sebelum rollback"

    # 7. Tampilkan hasil
    print("\n=== HASIL ANALISIS AGENT ===")
    print("Jalur independen:", len(paths))

    for path in paths:
        print("JALUR:", " -> ".join(path))

    print("Rute BGP:", "PASS" if route_ok else "FAIL")
    print("Reachability:", "PASS" if reachable else "FAIL")
    print("STATE:", state)
    print("REKOMENDASI:", action)

    # 8. Simpan data untuk eksperimen
    csv_file = ROOT / "hasil_agent_networkx.csv"

    with csv_file.open("a", newline="") as f:
        writer = csv.writer(f)

        if f.tell() == 0:
            writer.writerow([
                "timestamp", "paths", "route_ok",
                "ping_ok", "state", "down_links"
            ])

        writer.writerow([
            datetime.now().isoformat(timespec="seconds"),
            len(paths),
            route_ok,
            reachable,
            state,
            ";".join(down_links)
        ])

    print("Data tersimpan:", csv_file.name)

    return 0 if state == "HEALTHY" else 1

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        OSError, RuntimeError, ValueError, KeyError,
        subprocess.TimeoutExpired
    ) as error:
        sys.exit("ERROR membaca jaringan: " + str(error))
