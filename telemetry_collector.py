import csv
import json
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROUTERS = ["spine1", "spine2", "leaf1", "leaf2"]
OUTPUT = ROOT / "telemetry_bgp.csv"

def docker_exec(router, *args):
    result = subprocess.run(
        [
            "docker", "exec",
            f"clab-ojan-fabric-{router}",
            *args
        ],
        capture_output=True,
        text=True,
        timeout=15,
        check=True
    )
    return result.stdout.strip()

print("=== BGP TELEMETRY COLLECTOR ===", flush=True)

with OUTPUT.open("a", newline="") as f:
    writer = csv.writer(f)

    if f.tell() == 0:
        writer.writerow([
            "timestamp",
            "router",
            "total_peers",
            "established_peers",
            "eth1_status",
            "eth2_status"
        ])

    for sample in range(1, 4):
        print(f"\nSAMPEL {sample}/3", flush=True)

        for router in ROUTERS:
            data = json.loads(
                docker_exec(
                    router,
                    "vtysh",
                    "-c",
                    "show bgp summary json"
                )
            )

            peers = data["ipv4Unicast"]["peers"]

            total = len(peers)
            established = sum(
                1 for peer in peers.values()
                if peer.get("state") == "Established"
            )

            eth1 = docker_exec(
                router, "cat",
                "/sys/class/net/eth1/operstate"
            )

            eth2 = docker_exec(
                router, "cat",
                "/sys/class/net/eth2/operstate"
            )

            writer.writerow([
                datetime.now().isoformat(
                    timespec="milliseconds"
                ),
                router,
                total,
                established,
                eth1,
                eth2
            ])

            print(
                f"{router}: BGP {established}/{total}, "
                f"eth1={eth1}, eth2={eth2}",
                flush=True
            )

        f.flush()

        if sample < 3:
            time.sleep(2)

print("\nTELEMETRY COLLECTION: SELESAI")
print("Data tersimpan: telemetry_bgp.csv")
