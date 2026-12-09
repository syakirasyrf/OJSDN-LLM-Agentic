import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError

instruksi = "Pastikan client1 bisa melakukan ping ke client2"

data = {
    "model": "llama3:8b-instruct-q4_0",
    "prompt": (
        "Ubah instruksi jaringan berikut menjadi JSON. "
        "Gunakan field source, destination, protocol, "
        "dan required_reachability. "
        "Gunakan protocol ICMP untuk ping. "
        "Jawab hanya JSON.\n"
        f"Instruksi: {instruksi}"
    ),
    "format": "json",
    "stream": False,
    "options": {"temperature": 0}
}

request = Request(
    "http://localhost:11434/api/generate",
    data=json.dumps(data).encode(),
    headers={"Content-Type": "application/json"}
)

try:
    with urlopen(request, timeout=120) as response:
        hasil = json.load(response)
    intent = json.loads(hasil["response"])
except (URLError, TimeoutError, ValueError, KeyError) as error:
    print("ERROR:", error)
    raise SystemExit(1)

if intent.get("required_reachability") == "yes":
    intent["required_reachability"] = True

valid = (
    isinstance(intent, dict)
    and intent.get("source") == "client1"
    and intent.get("destination") == "client2"
    and intent.get("protocol") == "ICMP"
    and intent.get("required_reachability") is True
)

if not valid:
    print("Output AI belum sesuai aturan:")
    print(json.dumps(intent, indent=2))
    raise SystemExit(1)

Path("llm_intent.json").write_text(
    json.dumps(intent, indent=2) + "\n"
)

print("=== HASIL AI OJAN ===")
print(json.dumps(intent, indent=2))
print("STATUS: VALID")
print("Tersimpan: llm_intent.json")
