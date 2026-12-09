import os
import subprocess
import sys
import json
import time
from pathlib import Path
from pygnmi.client import gNMIclient

BASE = Path(__file__).resolve().parent
NODE = "clab-ojan-multivendor-spine2"
PATH = "/interface[name=ethernet-1/1]/admin-state"

ip = subprocess.check_output(
    ["docker", "inspect", "-f",
     "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
     NODE], text=True
).strip()

def verify():
    subprocess.run(
        [sys.executable, "-B",
         str(BASE / "agent_multivendor.py")],
        check=True
    )
    return json.loads(
        (BASE / "verifier_report.json").read_text()
    )

def connection():
    return gNMIclient(
        target=(ip, 57400),
        username="admin",
        password=os.environ["NOKIA_GNMI_PASSWORD"],
        skip_verify=True,
        timeout=10
    )

def admin_state():
    with connection() as client:
        result = client.get(
            path=[PATH],
            encoding="json_ietf"
        )
    return [
        u["val"]
        for n in result["notification"]
        for u in n["update"]
    ]

print("=== MULTI-VENDOR ROLLBACK AGENT ===")

if verify()["state"] != "HEALTHY":
    raise SystemExit("Baseline tidak HEALTHY. Rollback dibatalkan.")

if admin_state() != ["enable"]:
    raise SystemExit("Baseline interface tidak sesuai.")

print("MONITORING ACTIVE", flush=True)
print("Menunggu gangguan pada interface Nokia...", flush=True)

while True:
    if admin_state() == ["disable"]:
        detected = time.monotonic()
        print("FAULT DETECTED: Nokia ethernet-1/1")

        report = verify()
        links = report["links"]

        if (links.get("leaf1-spine2") is not False
                or not all(v for k, v in links.items()
                           if k != "leaf1-spine2")):
            raise SystemExit("Gangguan di luar skenario. Stop.")

        print("DECISION: AUTOMATIC ROLLBACK")

        with connection() as client:
            client.set(
                update=[
    ("/interface[name=ethernet-1/1]",
     {"admin-state": "enable"})
],
                encoding="json_ietf"
            )

        print("ROLLBACK EXECUTED")

        deadline = time.monotonic() + 60

        while time.monotonic() < deadline:
            if verify()["state"] == "HEALTHY":
                elapsed = time.monotonic() - detected
                print("RECOVERY: SUCCESS")
                print(f"Recovery time: {elapsed:.3f} seconds")
                print("DYNAMIC ROLLBACK: PASS")
                sys.exit(0)
            time.sleep(2)

        raise SystemExit("RECOVERY: FAIL")

    time.sleep(2)
