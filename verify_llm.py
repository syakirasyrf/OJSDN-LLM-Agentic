import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Baca intent yang dihasilkan Ollama
intent = json.loads((ROOT / "llm_intent.json").read_text())

clients = {
    "client1": "192.168.10.10",
    "client2": "192.168.20.10"
}

# Validasi intent sebelum menjalankan perintah jaringan
valid = (
    intent.get("source") in clients
    and intent.get("destination") in clients
    and intent["source"] != intent["destination"]
    and intent.get("protocol") == "ICMP"
    and intent.get("required_reachability") is True
)

if not valid:
    sys.exit("FAIL: Intent AI tidak didukung atau tidak valid")

source = intent["source"]
destination = intent["destination"]

print("=== VERIFIKASI INTENT DARI AI ===", flush=True)
print(f"Source: {source}", flush=True)
print(f"Destination: {destination}", flush=True)

# Uji konektivitas berdasarkan JSON dari AI
ping = subprocess.run(
    [
        "docker", "exec", f"clab-ojan-fabric-{source}",
        "ping", "-c", "2", "-W", "2", clients[destination]
    ],
    capture_output=True,
    text=True,
    timeout=20
)

print("Reachability:", "PASS" if ping.returncode == 0 else "FAIL", flush=True)

# Jalankan verifier BGP yang sudah dibuat sebelumnya
fabric = subprocess.run(
    [sys.executable, str(ROOT / "verify.py")],
    cwd=ROOT,
    timeout=40
)

if ping.returncode == 0 and fabric.returncode == 0:
    print("HASIL AKHIR AI VERIFICATION: PASS")
else:
    print("HASIL AKHIR AI VERIFICATION: FAIL")
    sys.exit(1)
