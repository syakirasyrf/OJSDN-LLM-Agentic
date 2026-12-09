import json
import time
import csv
import subprocess
import math
import os
import re
import shutil
import sys
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent

print("=== OPTIMIZED DYNAMIC INTENT ===")
print("Masukkan instruksi jaringan:")
instruksi = input("> ").strip()
t_start = time.monotonic()

if not instruksi:
    sys.exit("ERROR: Instruksi tidak boleh kosong")

# Validasi independen atas angka dan client dari instruksi
clients = re.findall(r"\bclient[12]\b", instruksi, re.I)
latency = re.search(
    r"(?:latency|latensi)\D{0,30}(\d+(?:[.,]\d+)?)\s*ms",
    instruksi, re.I
)
loss = re.search(
    r"packet\s*loss\D{0,30}(\d+(?:[.,]\d+)?)\s*%",
    instruksi, re.I
)

if (
    len(clients) != 2
    or clients[0].lower() == clients[1].lower()
    or not latency
    or not loss
    or not re.search(r"\bping\b", instruksi, re.I)
):
    sys.exit(
        "ERROR: Gunakan format: "
        "Dari client1 ke client2, lakukan ping "
        "dengan latency maksimal 20 ms "
        "dan packet loss maksimal 1%."
    )

# Versi awal: client pertama = sumber, kedua = tujuan
source_expected = clients[0].lower()
dest_expected = clients[1].lower()
rtt_expected = float(latency.group(1).replace(",", "."))
loss_expected = float(loss.group(1).replace(",", "."))

if not (0 < rtt_expected <= 10000 and
        0 <= loss_expected <= 100):
    sys.exit("ERROR: Batas SLA di luar rentang yang diizinkan")

schema = {
    "type": "object",
    "properties": {
        "source": {
            "type": "string",
            "enum": ["client1", "client2"]
        },
        "destination": {
            "type": "string",
            "enum": ["client1", "client2"]
        },
        "protocol": {
            "type": "string",
            "enum": ["ICMP"]
        },
        "required_reachability": {"type": "boolean"},
        "max_avg_rtt_ms": {"type": "number"},
        "max_packet_loss_pct": {"type": "number"}
    },
    "required": [
        "source", "destination", "protocol",
        "required_reachability",
        "max_avg_rtt_ms", "max_packet_loss_pct"
    ],
    "additionalProperties": False
}

payload = {
    "model": "llama3:8b-instruct-q4_0",
    "prompt": '\nYou are a network intent extraction engine.\n\nRULES:\n1. The FIRST client mentioned is the source.\n2. The SECOND client mentioned is the destination.\n3. Never assume client1 is always the source.\n4. Preserve all SLA numbers exactly.\n5. Return only valid JSON.\n6. Protocol is ICMP.\n7. Required reachability is true.\n\nEXAMPLE 1:\nPing dari client2 ke client1 dengan latency\nmaksimal 12 ms dan packet loss maksimal 3%.\n\nOUTPUT:\n{\n  "source": "client2",\n  "destination": "client1",\n  "protocol": "ICMP",\n  "required_reachability": true,\n  "max_avg_rtt_ms": 12,\n  "max_packet_loss_pct": 3\n}\n\nEXAMPLE 2:\nPing dari client1 ke client2 dengan latency\nmaksimal 18 ms dan packet loss maksimal 4%.\n\nOUTPUT:\n{\n  "source": "client1",\n  "destination": "client2",\n  "protocol": "ICMP",\n  "required_reachability": true,\n  "max_avg_rtt_ms": 18,\n  "max_packet_loss_pct": 4\n}\n\nNow extract the following instruction.\nDo not copy values from the examples.\n' + "\nSchema:\n" + json.dumps(schema) + "\nInstruction:\n" + instruksi,
    "format": schema,
    "stream": False,
    "options": {"temperature": 0}
}

print("\nMengirim instruksi ke Llama 3.2...")

try:
    request = Request(
        "http://localhost:11434/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}
    )

    with urlopen(request, timeout=180) as response:
        result = json.load(response)

    intent = json.loads(result["response"])

except Exception as error:
    sys.exit(f"ERROR saat memanggil Llama: {error}")

# Periksa hasil Llama sebelum dipakai sistem
try:
    valid = (
        isinstance(intent, dict)
        and set(intent) == set(schema["required"])
        and intent["source"] == source_expected
        and intent["destination"] == dest_expected
        and intent["protocol"] == "ICMP"
        and intent["required_reachability"] is True
        and type(intent["max_avg_rtt_ms"]) in (int, float)
        and type(intent["max_packet_loss_pct"]) in (int, float)
        and math.isfinite(intent["max_avg_rtt_ms"])
        and math.isfinite(intent["max_packet_loss_pct"])
        and abs(intent["max_avg_rtt_ms"] - rtt_expected) < 0.000001
        and abs(intent["max_packet_loss_pct"] - loss_expected) < 0.000001
    )
except (KeyError, TypeError, ValueError):
    valid = False

if not valid:
    print("Output Llama:", json.dumps(intent, indent=2))
    sys.exit("ERROR: Intent AI tidak sesuai instruksi")

# Backup intent lama sebelum menggantinya
target = ROOT / "llm_sla_intent.json"

if target.exists():
    shutil.copy2(
        target,
        ROOT / "llm_sla_intent.backup.json"
    )

tmp = ROOT / "llm_sla_intent.tmp"
tmp.write_text(json.dumps(intent, indent=2) + "\n")
os.replace(tmp, target)

print("\n=== INTENT HASIL LLAMA ===")
print(json.dumps(intent, indent=2))
print("STATUS: VALID")
print("Tersimpan: llm_sla_intent.json")


t_translation = time.monotonic()

addresses = {
    "client1": "192.168.10.10",
    "client2": "192.168.20.10"
}

command = [
    "docker", "exec",
    "clab-ojan-fabric-" + intent["source"],
    "ping", "-c", "3", "-W", "2",
    addresses[intent["destination"]]
]

t_execution = time.monotonic()

ping = subprocess.run(
    command,
    capture_output=True,
    text=True,
    timeout=20
)

t_end = time.monotonic()

translation = t_translation - t_start
execution = t_execution - t_start
total = t_end - t_start

input_tokens = result.get("prompt_eval_count")
output_tokens = result.get("eval_count")

print(ping.stdout)
print(ping.stderr)

print("Translation latency:", round(translation, 3), "s")
print("Intent-to-execution:", round(execution, 3), "s")
print("Intent-to-result:", round(total, 3), "s")
print("Input tokens:", input_tokens)
print("Output tokens:", output_tokens)

file = ROOT / "hasil_latency_token.csv"

with file.open("a", newline="") as f:
    writer = csv.writer(f)

    if f.tell() == 0:
        writer.writerow([
            "instruction", "model",
            "translation_s",
            "intent_to_execution_s",
            "intent_to_result_s",
            "input_tokens", "output_tokens",
            "ping_status", "ping_output"
        ])

    writer.writerow([
        instruksi, payload["model"],
        round(translation, 3),
        round(execution, 3),
        round(total, 3),
        input_tokens, output_tokens,
        "PASS" if ping.returncode == 0 else "FAIL",
        ping.stdout + ping.stderr
    ])

print("DATA SAVED:", file)
