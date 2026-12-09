import sys
import time
import subprocess
from pathlib import Path

from rollback_demo import cmd, set_network, ROUTER, PREFIX

ROOT = Path(__file__).resolve().parent
LEAF = "clab-ojan-fabric-leaf1"

def observe():
    p = subprocess.run(
        [sys.executable, str(ROOT / "agent_networkx.py")],
        cwd=ROOT,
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
    config = cmd("docker", "exec", ROUTER,
                 "vtysh", "-c", "show running-config")

    return f"network {PREFIX}" in [
        line.strip() for line in config.splitlines()
    ]

def link_up():
    flags = cmd("docker", "exec", LEAF, "cat",
                "/sys/class/net/eth1/flags")

    return bool(int(flags.strip(), 16) & 1)

def restore_link():
    cmd("docker", "exec", LEAF, "ip", "link",
        "set", "dev", "eth1", "up")

def main():
    print("=== DYNAMIC ROLLBACK AGENT ===")
    check_only = "--check" in sys.argv

    while True:
        state, detail = observe()
        prefix_ok = has_prefix()
        link_ok = link_up()

        if check_only:
            print("STATE:", state)
            print("Prefix OK:", prefix_ok)
            print("Link OK:", link_ok)
            return 0 if state == "HEALTHY" and prefix_ok and link_ok else 1

        action = None

        if state == "HEALTHY" and prefix_ok and link_ok:
            print("MONITORING: HEALTHY")

        elif (
            state == "VIOLATION"
            and "Jalur independen: 2" in detail.splitlines()
            and "Rute BGP: FAIL" in detail.splitlines()
            and not prefix_ok
            and link_ok
        ):
            action = "prefix"

        elif (
            state == "DEGRADED"
            and detail.count(": DOWN") == 1
            and "LINK leaf1 <-> spine1: DOWN" in detail
            and not link_ok
            and prefix_ok
        ):
            action = "link"

        else:
            print("UNKNOWN CONDITION: Tidak ada perubahan konfigurasi")

        if action:
            print("ROOT CAUSE:", action)
            print("DECISION: AUTOMATIC ROLLBACK")

            if action == "prefix":
                set_network(True)
            else:
                restore_link()

            for attempt in range(20):
                state, _ = observe()

                if state == "HEALTHY" and has_prefix() and link_up():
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
