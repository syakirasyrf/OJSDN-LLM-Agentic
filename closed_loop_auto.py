import subprocess
import sys
import time

from rollback_demo import cmd, set_network, ROUTER, PREFIX

def observe():
    p = subprocess.run(
        [sys.executable, "agent_networkx.py"],
        capture_output=True,
        text=True,
        timeout=90
    )

    print(p.stdout, flush=True)

    for state in ["HEALTHY", "DEGRADED", "VIOLATION"]:
        if f"STATE: {state}" in p.stdout.splitlines():
            if p.returncode == (0 if state == "HEALTHY" else 1):
                return state, p.stdout

    raise RuntimeError("Monitoring gagal: " + p.stderr)

def has_prefix():
    config = cmd(
        "docker", "exec", ROUTER,
        "vtysh", "-c", "show running-config"
    )
    return any(
        line.strip() == f"network {PREFIX}"
        for line in config.splitlines()
    )

print("=== AUTOMATIC CLOSED-LOOP ===")

state, _ = observe()

if state != "HEALTHY" or not has_prefix():
    sys.exit("STOP: Kondisi awal belum normal")

repaired = False
recovered = False

try:
    print("FAULT INJECTION")
    set_network(False)

    for i in range(12):
        print(f"\n=== MONITORING {i+1} ===")
        state, detail = observe()

        if (
            state == "VIOLATION"
            and "Jalur independen: 2" in detail.splitlines()
            and "Rute BGP: FAIL" in detail.splitlines()
            and not has_prefix()
            and not repaired
        ):
            print("ROOT CAUSE: Prefix advertisement hilang")
            print("DECISION: AUTOMATIC ROLLBACK")
            set_network(True)
            repaired = True

        elif repaired and state == "HEALTHY" and has_prefix():
            recovered = True
            print("RECOVERY: SUCCESS")
            break

        time.sleep(1)

finally:
    if not recovered:
        print("SAFETY CLEANUP")
        set_network(True)

print("Automatic rollback:", repaired)
print("Recovery:", recovered)

if repaired and recovered:
    print("CLOSED-LOOP: PASS")
else:
    sys.exit("CLOSED-LOOP: FAIL")
