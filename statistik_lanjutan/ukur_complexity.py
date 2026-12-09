import csv
import sys
import time
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAB = "clab-ojan-fabric-"

targets = [
    ("leaf1", "eth1"),
    ("leaf2", "eth1"),
    ("leaf1", "eth2")
]

def set_link(node, interface, enable):
    subprocess.run([
        "docker", "exec", LAB + node,
        "ip", "link", "set", "dev", interface,
        "up" if enable else "down"
    ], check=True, timeout=20)

def observe():
    p = subprocess.run(
        [sys.executable, str(ROOT / "agent_networkx.py")],
        cwd=ROOT, capture_output=True,
        text=True, timeout=90
    )

    for state in ["HEALTHY", "DEGRADED", "VIOLATION"]:
        if f"STATE: {state}" in p.stdout.splitlines():
            if p.returncode == (0 if state == "HEALTHY" else 1):
                return state

    raise RuntimeError(p.stdout + p.stderr)

def wait_healthy():
    deadline = time.monotonic() + 90

    while time.monotonic() < deadline:
        if observe() == "HEALTHY":
            return time.monotonic()
        time.sleep(0.5)

    raise RuntimeError("Jaringan belum HEALTHY")

file = ROOT / "statistik_lanjutan/hasil_complexity.csv"

with file.open("w", newline="") as f:
    writer = csv.writer(f)

    writer.writerow([
        "complexity", "actions", "trial",
        "intent", "execution_s",
        "convergence_s", "total_s", "status"
    ])

    for level, count in [
        ("Low", 1),
        ("Medium", 2),
        ("High", 3)
    ]:
        selected = targets[:count]

        intent = {
            "action": "restore_interfaces",
            "targets": selected
        }

        for trial in range(1, 4):
            print(
                f"\n{level} - {trial}/3",
                flush=True
            )

            if observe() != "HEALTHY":
                sys.exit("STOP: Kondisi awal belum normal")

            try:
                for node, interface in selected:
                    set_link(node, interface, False)

                fault_state = observe()
                print("Fault state:", fault_state)

                if fault_state == "HEALTHY":
                    raise RuntimeError("Gangguan belum terdeteksi")

                start = time.monotonic()

                for node, interface in intent["targets"]:
                    set_link(node, interface, True)

                applied = time.monotonic()
                recovered = wait_healthy()

                execution = round(applied-start, 3)
                convergence = round(recovered-applied, 3)
                total = round(recovered-start, 3)

                writer.writerow([
                    level, count, trial,
                    json.dumps(intent),
                    execution, convergence,
                    total, "PASS"
                ])
                f.flush()

                print("Execution:", execution, "s")
                print("Convergence:", convergence, "s")
                print("Total:", total, "s")
                print("STATUS: PASS", flush=True)

            finally:
                for node, interface in selected:
                    set_link(node, interface, True)

                wait_healthy()

print("\nDATA SAVED:", file)
