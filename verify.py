"""Verifikasi rute, kedua peer BGP, dan konektivitas client (lab 6 node)."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LAB = "clab-ojan-fabric-"


def docker_exec(node, *command):
    # Jalankan script menggunakan sudo python3 verify.py jika perlu izin Docker.
    result = subprocess.run(
        ["docker", "exec", LAB + node, *command],
        capture_output=True, text=True, timeout=15,
    )
    return result


def main():
    intent = json.loads((ROOT / "intent.json").read_text())
    source = intent["source_router"]
    results = {}

    routes = docker_exec(source, "vtysh", "-c", "show ip route bgp")
    results["Rute BGP ke client2"] = (
        routes.returncode == 0 and
        any(line.strip().startswith("B>* " + intent["expected_prefix"] + " ")
            for line in routes.stdout.splitlines())
    )

    summary = docker_exec(source, "vtysh", "-c", "show bgp summary json")
    try:
        peers = json.loads(summary.stdout)["ipv4Unicast"]["peers"] if summary.returncode == 0 else {}
    except (ValueError, KeyError, TypeError):
        peers = {}
    for address, asn in intent["expected_neighbors"].items():
        peer = peers.get(address, {})
        results[f"BGP {address} Established / AS {asn}"] = (
            peer.get("state") == "Established" and peer.get("remoteAs") == asn
        )

    ping = docker_exec(
        intent["source_client"], "ping", "-c", "2", "-W", "2",
        intent["destination_client_ip"],
    )
    results["Ping client1 ke client2"] = ping.returncode == 0

    print("=== VERIFIKASI FABRIC 6 NODE ===")
    for check, value in results.items():
        print(f"{check}: {'PASS' if value else 'FAIL'}")
    success = all(results.values())
    print("HASIL AKHIR:", "PASS" if success else "FAIL")
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
