import sys
import time
import json
import subprocess
from pathlib import Path
from agent_networkx_multi import run, LAB

ROOT = Path(__file__).resolve().parent
PREFIX = "192.168.20.0/24"

LINKS = [
    ("leaf1", "eth1", "LINK leaf1 <-> spine1: DOWN"),
    ("spine2", "ethernet-1/1", "LINK leaf1 <-> spine2: DOWN"),
    ("spine2", "ethernet-1/2", "LINK leaf2 <-> spine2: DOWN")
]

def observe():
    p = subprocess.run(
        [sys.executable, str(ROOT / "agent_networkx_multi.py")],
        capture_output=True,
        text=True,
        timeout=90
    )

    print(p.stdout, flush=True)

    for state in ("HEALTHY", "DEGRADED", "VIOLATION"):
        if f"STATE: {state}" in p.stdout.splitlines():
            if p.returncode == (0 if state == "HEALTHY" else 1):
                return state, p.stdout

    raise RuntimeError("Monitoring gagal: " + p.stderr)

def has_prefix():
    config = run("leaf2", "vtysh", "-c", "show running-config")
    return f"network {PREFIX}" in [
        line.strip() for line in config.splitlines()
    ]

def restore_prefix():
    run(
        "leaf2", "vtysh",
        "-c", "configure terminal",
        "-c", "router bgp 65102",
        "-c", "address-family ipv4 unicast",
        "-c", f"network {PREFIX}"
    )

def admin_up(node, interface):
    if node == "spine2":
        data = json.loads(run(
            node, "sr_cli", "-d",
            f"info from state / interface {interface} admin-state | as json"
        ))
        return data["interface"][0]["admin-state"] == "enable"

    flags = run(
        node, "cat", f"/sys/class/net/{interface}/flags"
    )
    return bool(int(flags.strip(), 16) & 1)

def restore_link(node, interface):
    if node == "spine2":
        commands = (
            "enter candidate\n"
            f"set / interface {interface} admin-state enable\n"
            "commit now\n"
        )

        result = subprocess.run(
            ["docker", "exec", "-i", LAB + node, "sr_cli", "-ed"],
            input=commands,
            text=True,
            capture_output=True,
            timeout=40
        )

        print(result.stdout, flush=True)

        if result.returncode != 0 or not admin_up(node, interface):
            raise RuntimeError("Rollback Nokia gagal: " + result.stderr)

    else:
        run(node, "ip", "link", "set", "dev", interface, "up")

def get_faults():
    return [
        (node, interface, detail)
        for node, interface, detail in LINKS
        if not admin_up(node, interface)
    ]

def main():
    print("=== MULTI-VENDOR DYNAMIC ROLLBACK AGENT ===")
    check_only = "--check" in sys.argv

    while True:
        state, detail = observe()
        prefix_ok = has_prefix()
        faults = get_faults()

        print("Prefix OK:", prefix_ok)
        print("Disabled interfaces:", faults)

        if check_only:
            print("STATE:", state)
            return 0 if state == "HEALTHY" and prefix_ok and not faults else 1

        if state == "HEALTHY" and prefix_ok and not faults:
            print("MONITORING: HEALTHY")

        elif (
            state == "VIOLATION"
            and "Jalur independen: 2" in detail.splitlines()
            and "Rute BGP: FAIL" in detail.splitlines()
            and not prefix_ok
            and not faults
        ):
            print("ROOT CAUSE: Missing BGP prefix")
            print("DECISION: AUTOMATIC ROLLBACK")
            restore_prefix()

        elif (
            state == "DEGRADED"
            and prefix_ok
            and len(faults) == 1
            and detail.count(": DOWN") == 1
            and faults[0][2] in detail.splitlines()
        ):
            node, interface, _ = faults[0]
            vendor = "Nokia SR Linux" if node == "spine2" else "FRRouting"

            print("ROOT CAUSE:", node, interface)
            print("VENDOR:", vendor)
            print("DECISION: AUTOMATIC ROLLBACK")

            restore_link(node, interface)

        else:
            print("UNKNOWN CONDITION: Tidak ada perubahan")
            time.sleep(2)
            continue

        if state != "HEALTHY":
            for attempt in range(20):
                state, _ = observe()

                if state == "HEALTHY" and has_prefix() and not get_faults():
                    print("RECOVERY: SUCCESS")
                    print("AGENT ROLLBACK: PASS")
                    break

                time.sleep(2)
            else:
                print("AGENT ROLLBACK: FAIL")
                return 1

        time.sleep(2)

if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nAgent dihentikan")
    except Exception as exc:
        print("AGENT ERROR:", exc)
        sys.exit(1)
