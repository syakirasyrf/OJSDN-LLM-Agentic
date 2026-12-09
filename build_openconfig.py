import json
import re
from ipaddress import ip_address, ip_network
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "openconfig_output"
ROUTERS = ("spine1", "spine2", "leaf1", "leaf2")

def one(pattern, text, label):
    values = re.findall(pattern, text, re.MULTILINE)
    if len(values) != 1:
        raise ValueError(f"{label}: tidak ditemukan tepat sekali")
    return values[0]

def parse_router(name):
    original = (ROOT / "configs" / f"{name}.conf").read_text()
    generated = (
        ROOT / "generated_configs" / f"{name}.conf"
    ).read_text()

    def normalize(text):
        return [
            line.strip() for line in text.splitlines()
            if line.strip()
        ]

    if normalize(original) != normalize(generated):
        raise ValueError(
            f"{name}: hasil Jinja2 belum cocok dengan konfigurasi asli"
        )

    asn = int(one(
        r"^router bgp (\d+)\s*$",
        original, "ASN"
    ))

    router_id = one(
        r"^\s*bgp router-id (\S+)\s*$",
        original, "router-id"
    )

    ip_address(router_id)

    if not 1 <= asn <= 4294967295:
        raise ValueError("ASN tidak valid")

    peers = re.findall(
        r"^\s*neighbor (\S+) remote-as (\d+)\s*$",
        original, re.MULTILINE
    )

    if len(peers) != 2:
        raise ValueError(f"{name}: neighbor harus 2")

    neighbors = []

    for address, peer_as in peers:
        ip_address(address)
        peer_as = int(peer_as)

        if not 1 <= peer_as <= 4294967295:
            raise ValueError("Peer AS tidak valid")

        neighbors.append({
            "neighbor-address": address,
            "config": {
                "neighbor-address": address,
                "peer-as": peer_as
            },
            "afi-safis": {
                "afi-safi": [{
                    "afi-safi-name": "openconfig-bgp-types:IPV4_UNICAST",
                    "config": {
                        "afi-safi-name": "openconfig-bgp-types:IPV4_UNICAST",
                        "enabled": True
                    }
                }]
            }
        })

    prefixes = re.findall(
        r"^\s*network (\S+)\s*$",
        original, re.MULTILINE
    )

    for prefix in prefixes:
        ip_network(prefix, strict=True)

    bgp = {
        "openconfig-bgp:bgp": {
            "global": {
                "config": {
                    "as": asn,
                    "router-id": router_id
                }
            },
            "afi-safis": {
                "afi-safi": [{
                    "afi-safi-name": "openconfig-bgp-types:IPV4_UNICAST",
                    "config": {
                        "afi-safi-name": "openconfig-bgp-types:IPV4_UNICAST",
                        "enabled": True
                    }
                }]
            },
            "neighbors": {
                "neighbor": neighbors
            }
        }
    }

    bgp_data = bgp["openconfig-bgp:bgp"]
    bgp_data["global"]["afi-safis"] = bgp_data.pop("afi-safis")
    return bgp, prefixes

print("=== OJAN OPENCONFIG GENERATOR ===")

# Validasi semua router dahulu
data = {
    name: parse_router(name)
    for name in ROUTERS
}

OUT.mkdir(exist_ok=True)

for name, (bgp, _) in data.items():
    path = OUT / f"{name}.json"
    path.write_text(
        json.dumps(bgp, indent=2) + "\n"
    )
    print(f"{name}: OK")

# Prefix FRR dicatat terpisah sebagai metadata non-OpenConfig
prefixes = {
    name: value[1]
    for name, value in data.items()
}

(OUT / "frr_prefixes_metadata.json").write_text(
    json.dumps(prefixes, indent=2) + "\n"
)

print("\nHASIL: 4/4 BGP JSON dibuat")
print("Folder: openconfig_output/")
print("STATUS: SELESAI")

# OJAN_YANG_READY_V1
YANG_OUT = OUT / "yang_ready"
YANG_OUT.mkdir(exist_ok=True)

for name, (bgp, _) in data.items():
    doc = {
        "openconfig-network-instance:network-instances": {
            "network-instance": [{
                "name": "DEFAULT",
                "config": {
                    "name": "DEFAULT",
                    "type": "openconfig-network-instance-types:DEFAULT_INSTANCE"
                },
                "protocols": {
                    "protocol": [{
                        "identifier": "openconfig-policy-types:BGP",
                        "name": "DEFAULT",
                        "config": {
                            "identifier": "openconfig-policy-types:BGP",
                            "name": "DEFAULT"
                        },
                        "bgp": bgp["openconfig-bgp:bgp"]
                    }]
                }
            }]
        }
    }
    (YANG_OUT / f"{name}.json").write_text(
        json.dumps(doc, indent=2) + "\n"
    )

print("YANG_READY: 4/4 dibuat")
