import json
import difflib
import sys
from pathlib import Path
from ipaddress import ip_address, ip_network
from urllib.request import Request, urlopen
from jinja2 import Environment, FileSystemLoader, StrictUndefined

ROOT = Path(__file__).resolve().parent
NAME = "leaf1"

print("=== OJAN LLM BGP TRANSLATOR ===", flush=True)

# 1. Baca data BGP hasil tahap OpenConfig
try:
    oc = json.loads(
        (ROOT / "openconfig_output/leaf1.json").read_text()
    )["openconfig-bgp:bgp"]

    prefixes = json.loads(
        (ROOT / "openconfig_output/frr_prefixes_metadata.json").read_text()
    )[NAME]

    expected = {
        "router": NAME,
        "asn": oc["global"]["config"]["as"],
        "router_id": oc["global"]["config"]["router-id"],
        "neighbors": [
            {
                "ip": n["neighbor-address"],
                "remote_as": n["config"]["peer-as"]
            }
            for n in oc["neighbors"]["neighbor"]
        ],
        "prefix": prefixes[0]
    }

    if len(expected["neighbors"]) != 2 or len(prefixes) != 1:
        raise ValueError("Data topologi tidak sesuai")

    # Validasi data referensi
    ip_address(expected["router_id"])
    ip_network(expected["prefix"], strict=True)

    for n in expected["neighbors"]:
        ip_address(n["ip"])

except (OSError, KeyError, IndexError, ValueError, TypeError) as e:
    sys.exit(f"STOP: Data OpenConfig belum siap: {e}")

# 2. Tentukan format JSON yang harus dihasilkan Llama
schema = {
    "type": "object",
    "properties": {
        "router": {"type": "string"},
        "asn": {"type": "integer"},
        "router_id": {"type": "string"},
        "neighbors": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "ip": {"type": "string"},
                    "remote_as": {"type": "integer"}
                },
                "required": ["ip", "remote_as"],
                "additionalProperties": False
            }
        },
        "prefix": {"type": "string"}
    },
    "required": [
        "router", "asn", "router_id",
        "neighbors", "prefix"
    ],
    "additionalProperties": False
}

prompt = (
    "Buat kandidat data konfigurasi BGP berdasarkan "
    "instruksi berikut:\n"
    "Pertahankan sesi BGP leaf1 ke spine1 dan spine2 "
    "serta pengumuman jaringan client1.\n\n"
    "Gunakan hanya data topologi berikut. "
    "Jangan menambah, menghapus, atau mengubah ASN, "
    "router ID, neighbor, maupun prefix.\n"
    + json.dumps(expected, indent=2)
    + "\nJawab hanya JSON."
)

payload = {
    "model": "llama3.2:3b",
    "prompt": prompt,
    "format": schema,
    "stream": False,
    "options": {"temperature": 0}
}

print("Meminta kandidat konfigurasi dari Llama...", flush=True)

try:
    request = Request(
        "http://127.0.0.1:11434/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}
    )
    with urlopen(request, timeout=180) as response:
        result = json.load(response)
    candidate = json.loads(result["response"])
except Exception as e:
    sys.exit(f"ERROR komunikasi Ollama: {e}")

# 3. Linter: pastikan output AI sesuai topologi
def peer_set(data):
    peers = data["neighbors"]
    if not isinstance(peers, list) or len(peers) != 2:
        raise ValueError("Jumlah neighbor tidak sesuai")
    result = []
    for n in peers:
        if set(n) != {"ip", "remote_as"}:
            raise ValueError("Format neighbor tidak sesuai")
        ip_address(n["ip"])
        if type(n["remote_as"]) is not int:
            raise ValueError("Remote AS harus angka")
        result.append((n["ip"], n["remote_as"]))
    if len(set(result)) != 2:
        raise ValueError("Neighbor duplikat")
    return set(result)

try:
    valid = (
        isinstance(candidate, dict)
        and set(candidate) == set(schema["required"])
        and candidate["router"] == expected["router"]
        and type(candidate["asn"]) is int
        and candidate["asn"] == expected["asn"]
        and candidate["router_id"] == expected["router_id"]
        and candidate["prefix"] == expected["prefix"]
        and peer_set(candidate) == peer_set(expected)
    )
except (KeyError, TypeError, ValueError):
    valid = False

if not valid:
    print(json.dumps(candidate, indent=2))
    sys.exit("LINTER: REJECT - Kandidat tidak sesuai topologi")

print("LINTER: PASS")

# 4. Jinja2 menghasilkan file konfigurasi
env = Environment(
    loader=FileSystemLoader(str(ROOT / "templates")),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True
)

template = env.get_template("bgp.j2")

generated = template.render(
    asn=candidate["asn"],
    router_id=candidate["router_id"],
    neighbors=sorted(
        [(n["ip"], n["remote_as"])
         for n in candidate["neighbors"]]
    ),
    prefix=candidate["prefix"]
)

# 5. Bandingkan dengan konfigurasi referensi
original = (ROOT / "configs/leaf1.conf").read_text()

def normalize(text):
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

matches = normalize(generated) == normalize(original)

out = ROOT / "candidate_configs"
out.mkdir(exist_ok=True)

(out / "leaf1_llm.json").write_text(
    json.dumps(candidate, indent=2) + "\n"
)
(out / "leaf1_llm.conf").write_text(generated)

if matches:
    print("JINJA2: PASS")
    print("CONFIG COMPARISON: MATCH")
    print("DRY-RUN: PASS")
else:
    diff = difflib.unified_diff(
        original.splitlines(),
        generated.splitlines(),
        fromfile="konfigurasi_asli",
        tofile="kandidat_llm",
        lineterm=""
    )
    print("\n".join(diff))
    print("DRY-RUN: REVIEW REQUIRED")
    sys.exit(1)

print("Hasil tersimpan: candidate_configs/")
print("Router aktif tidak diubah.")
