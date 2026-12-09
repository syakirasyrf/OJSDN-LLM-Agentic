import csv
import json
import math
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

print("=== OJAN LLM-BASED SLA MONITOR ===", flush=True)

# 1. Baca hasil intent dari Llama
try:
    intent = json.loads(
        (ROOT / "llm_sla_intent.json").read_text()
    )

    source = intent["source"]
    destination = intent["destination"]
    max_rtt = intent["max_avg_rtt_ms"]
    max_loss = intent["max_packet_loss_pct"]

    if not (
        source in CLIENTS
        and destination in CLIENTS
        and source != destination
        and intent.get("protocol") == "ICMP"
        and intent.get("required_reachability") is True
        and type(max_rtt) in (int, float)
        and type(max_loss) in (int, float)
        and math.isfinite(max_rtt)
        and math.isfinite(max_loss)
        and 0 < max_rtt <= 10000
        and 0 <= max_loss <= 100
    ):
        raise ValueError("Intent tidak valid atau tidak didukung")

except (OSError, ValueError, KeyError, TypeError) as error:
    sys.exit(f"ERROR membaca intent Llama: {error}")

print(f"Source: {source}")
print(f"Destination: {destination}")
print(f"Batas latency: {max_rtt} ms")
print(f"Batas packet loss: {max_loss} %")

# 2. Ukur kondisi jaringan
try:
    result = subprocess.run(
        [
            "docker", "exec",
            f"clab-ojan-fabric-{source}",
            "ping", "-c", "20",
            "-i", "0.2", "-W", "1",
            CLIENTS[destination]
        ],
        capture_output=True,
        text=True,
        timeout=30
    )
except (OSError, subprocess.TimeoutExpired) as error:
    sys.exit(f"ERROR pengukuran jaringan: {error}")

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

# 3. Bandingkan hasil dengan intent Llama
healthy = (
    result.returncode == 0
    and rtt is not None
    and loss is not None
    and rtt <= max_rtt
    and loss <= max_loss
)

status = "PASS" if healthy else "VIOLATION"

print("\n=== HASIL VERIFIKASI SLA ===")
print(f"Latency aktual: {rtt} ms")
print(f"Packet loss aktual: {loss} %")
print(f"SLA STATUS: {status}")

# 4. Simpan hasil pengujian
csv_file = ROOT / "hasil_sla_llm.csv"

with csv_file.open("a", newline="") as f:
    writer = csv.writer(f)

    if f.tell() == 0:
        writer.writerow([
            "timestamp", "source", "destination",
            "max_rtt_ms", "max_loss_pct",
            "actual_rtt_ms", "actual_loss_pct", "status"
        ])

    writer.writerow([
        datetime.now().isoformat(timespec="seconds"),
        source, destination,
        max_rtt, max_loss,
        rtt if rtt is not None else "",
        loss if loss is not None else "",
        status
    ])

print("Data tersimpan: hasil_sla_llm.csv")

if rtt is None or loss is None:
    print("Detail pengukuran:", output)

sys.exit(0 if healthy else 1)
