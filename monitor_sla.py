import csv
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLIENTS = {
    "client1": "192.168.10.10",
    "client2": "192.168.20.10"
}

MAX_RTT_MS = 20.0
MAX_LOSS_PCT = 1.0

try:
    intent = json.loads(
        (ROOT / "llm_intent.json").read_text()
    )
except (OSError, ValueError) as e:
    sys.exit(f"ERROR membaca intent: {e}")

src = intent.get("source")
dst = intent.get("destination")

if not (
    src in CLIENTS
    and dst in CLIENTS
    and src != dst
    and intent.get("protocol") == "ICMP"
    and intent.get("required_reachability") is True
):
    sys.exit("ERROR: Intent tidak valid")

print("=== OJAN SLA MONITOR ===", flush=True)

try:
    result = subprocess.run(
        [
            "docker", "exec",
            f"clab-ojan-fabric-{src}",
            "ping", "-c", "20", "-i", "0.2",
            "-W", "1", CLIENTS[dst]
        ],
        capture_output=True,
        text=True,
        timeout=30
    )
except (OSError, subprocess.TimeoutExpired) as e:
    sys.exit(f"ERROR ping: {e}")

output = result.stdout + "\n" + result.stderr

loss_match = re.search(
    r"([\d.]+)%\s+packet loss", output
)
rtt_match = re.search(
    r"(?:round-trip|rtt)\s+min/avg/max"
    r"(?:/mdev)?\s*=\s*[\d.]+/([\d.]+)/",
    output
)

loss = float(loss_match.group(1)) if loss_match else None
rtt = float(rtt_match.group(1)) if rtt_match else None

healthy = (
    result.returncode == 0
    and loss is not None
    and rtt is not None
    and loss <= MAX_LOSS_PCT
    and rtt <= MAX_RTT_MS
)

status = "PASS" if healthy else "VIOLATION"

with (ROOT / "hasil_monitor_sla.csv").open(
    "a", newline=""
) as f:
    writer = csv.writer(f)
    if f.tell() == 0:
        writer.writerow([
            "timestamp", "avg_rtt_ms",
            "loss_pct", "status"
        ])
    writer.writerow([
        datetime.now().isoformat(timespec="seconds"),
        rtt if rtt is not None else "",
        loss if loss is not None else "",
        status
    ])

print("Rata-rata RTT:", rtt, "ms")
print("Packet Loss:", loss, "%")
print("SLA STATUS:", status)
print("Tersimpan: hasil_monitor_sla.csv")

if rtt is None or loss is None:
    print("Detail ping:", output)

sys.exit(0 if healthy else 1)
