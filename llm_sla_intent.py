import json
import math
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent

instruksi = (
    "Pastikan client1 bisa ping ke client2 "
    "dengan rata-rata latency maksimal 20 ms "
    "dan packet loss maksimal 1%."
)

prompt = f"""
Ubah instruksi jaringan berikut menjadi JSON.

Field wajib:
- source
- destination
- protocol
- required_reachability
- max_avg_rtt_ms
- max_packet_loss_pct

Gunakan ICMP untuk ping.
required_reachability harus boolean true.
Nilai latency dan packet loss harus angka.
Jangan menambahkan teks selain JSON.

Instruksi: {instruksi}
"""

payload = {
    "model": "llama3.2:3b",
    "prompt": prompt,
    "format": "json",
    "stream": False,
    "options": {"temperature": 0}
}

request = Request(
    "http://localhost:11434/api/generate",
    data=json.dumps(payload).encode(),
    headers={"Content-Type": "application/json"}
)

try:
    with urlopen(request, timeout=120) as response:
        result = json.load(response)

    intent = json.loads(result["response"])

    def angka(value):
        if type(value) in (int, float):
            number = float(value)
        elif isinstance(value, str):
            match = re.fullmatch(
                r"\s*(\d+(?:\.\d+)?)\s*(?:ms|%)?\s*",
                value
            )
            if not match:
                raise ValueError("Format angka tidak valid")
            number = float(match.group(1))
        else:
            raise ValueError("Nilai bukan angka")
        if not math.isfinite(number):
            raise ValueError("Angka tidak valid")
        return number

    intent["max_avg_rtt_ms"] = angka(
        intent["max_avg_rtt_ms"]
    )

    intent["max_packet_loss_pct"] = angka(
        intent["max_packet_loss_pct"]
    )

    if intent.get("required_reachability") == "yes":
        intent["required_reachability"] = True

    valid = (
        intent.get("source") == "client1"
        and intent.get("destination") == "client2"
        and intent.get("protocol") == "ICMP"
        and intent.get("required_reachability") is True
        and intent["max_avg_rtt_ms"] == 20
        and intent["max_packet_loss_pct"] == 1
    )

    if not valid:
        raise ValueError("Output AI tidak sesuai instruksi")

except Exception as error:
    sys.exit(f"ERROR: {error}")

(ROOT / "llm_sla_intent.json").write_text(
    json.dumps(intent, indent=2) + "\n"
)

print("=== OJAN LLM SLA INTENT ===")
print(json.dumps(intent, indent=2))
print("STATUS: VALID")
print("Tersimpan: llm_sla_intent.json")
