import sys
import time
import subprocess

from rollback_demo import cmd, set_network, ROUTER, PREFIX

LEAF = "clab-ojan-fabric-leaf1"

def observe():
    p = subprocess.run(
        [sys.executable, "agent_networkx.py"],
        capture_output=True, text=True, timeout=90
    )
    print(p.stdout, flush=True)

    for state in ["HEALTHY", "DEGRADED", "VIOLATION"]:
        if f"STATE: {state}" in p.stdout.splitlines():
            if p.returncode == (0 if state == "HEALTHY" else 1):
                return state, p.stdout

    raise RuntimeError(p.stderr or "Monitoring gagal")

def has_prefix():
    config = cmd("docker", "exec", ROUTER,
                 "vtysh", "-c", "show running-config")
    return f"network {PREFIX}" in [
        x.strip() for x in config.splitlines()
    ]

def link_up():
    flags = cmd("docker", "exec", LEAF, "cat",
                "/sys/class/net/eth1/flags")
    return bool(int(flags.strip(), 16) & 1)

def set_link(enable):
    cmd("docker", "exec", LEAF, "ip", "link",
        "set", "dev", "eth1", "up" if enable else "down")

fault = sys.argv[1] if len(sys.argv) == 2 else ""

if fault not in ("prefix", "link"):
    sys.exit("Gunakan parameter prefix atau link")

state, _ = observe()

if state != "HEALTHY" or not has_prefix() or not link_up():
    sys.exit("STOP: Jaringan awal belum normal")

actions = {"prefix": set_network, "link": set_link}
repaired = recovered = False

try:
    print("FAULT INJECTION:", fault)
    actions[fault](False)

    for i in range(20):
        state, detail = observe()
        action = None

        if repaired and state == "HEALTHY":
            if has_prefix() and link_up():
                recovered = True
                break

        if not repaired:
            if (
                state == "VIOLATION"
                and "Jalur independen: 2" in detail.splitlines()
                and "Rute BGP: FAIL" in detail.splitlines()
                and not has_prefix()
            ):
                action = "prefix"

            elif (
                state == "DEGRADED"
                and detail.count(": DOWN") == 1
                and "LINK leaf1 <-> spine1: DOWN" in detail
                and not link_up()
            ):
                action = "link"

            if action:
                if action != fault:
                    raise RuntimeError("Gangguan di luar skenario")

                print("ROOT CAUSE:", action)
                print("AUTOMATIC RECOVERY:", action)
                actions[action](True)
                repaired = True

        time.sleep(2)

finally:
    if not recovered:
        print("SAFETY CLEANUP")
        actions[fault](True)

print("Automatic rollback:", repaired)
print("Recovery:", recovered)
print("DYNAMIC ROLLBACK:", "PASS" if recovered else "FAIL")
sys.exit(0 if recovered else 1)
