from pathlib import Path
from ipaddress import ip_address, ip_network
from jinja2 import Environment, FileSystemLoader, StrictUndefined

ROOT = Path(__file__).resolve().parent

# Data konfigurasi keempat router
routers = {
    "spine1": {
        "asn": 65001,
        "router_id": "1.1.1.1",
        "neighbors": [
            ("10.0.11.1", 65101),
            ("10.0.21.1", 65102)
        ],
        "prefix": None
    },
    "spine2": {
        "asn": 65002,
        "router_id": "2.2.2.2",
        "neighbors": [
            ("10.0.12.1", 65101),
            ("10.0.22.1", 65102)
        ],
        "prefix": None
    },
    "leaf1": {
        "asn": 65101,
        "router_id": "3.3.3.3",
        "neighbors": [
            ("10.0.11.2", 65001),
            ("10.0.12.2", 65002)
        ],
        "prefix": "192.168.10.0/24"
    },
    "leaf2": {
        "asn": 65102,
        "router_id": "4.4.4.4",
        "neighbors": [
            ("10.0.21.2", 65001),
            ("10.0.22.2", 65002)
        ],
        "prefix": "192.168.20.0/24"
    }
}

env = Environment(
    loader=FileSystemLoader(str(ROOT / "templates")),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True
)

template = env.get_template("bgp.j2")
output = ROOT / "generated_configs"
output.mkdir(exist_ok=True)

def normalize(text):
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

print("=== OJAN JINJA2 CONFIG GENERATOR ===")

matched = 0

for name, data in routers.items():
    # Validasi alamat dan nomor AS
    assert 1 <= data["asn"] <= 4294967295
    ip_address(data["router_id"])

    for ip, remote_as in data["neighbors"]:
        ip_address(ip)
        assert 1 <= remote_as <= 4294967295

    if data["prefix"]:
        ip_network(data["prefix"], strict=True)

    # Hasilkan konfigurasi
    generated = template.render(**data)

    path = output / f"{name}.conf"
    path.write_text(generated)

    # Bandingkan dengan konfigurasi referensi
    original = ROOT / "configs" / f"{name}.conf"

    if original.exists() and (
        normalize(generated) == normalize(original.read_text())
    ):
        print(f"{name}: MATCH")
        matched += 1
    else:
        print(f"{name}: DIFFERENT - PERLU DIPERIKSA")

print(f"\nKonfigurasi cocok: {matched}/4")
print("Hasil tersimpan di: generated_configs/")

if matched == 4:
    print("DRY-RUN: PASS")
else:
    print("DRY-RUN: REVIEW REQUIRED")
    raise SystemExit(1)
