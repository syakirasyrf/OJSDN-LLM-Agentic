import re
import subprocess
from pathlib import Path

root = Path("referensi_yang/openconfig-public")
model = root / "release/models"
target = Path("openconfig_output/yang_ready/spine1.json")

files = {p.stem: p for p in root.rglob("*.yang")}
dirs = sorted({p.parent for p in files.values()})

modules = [
    "openconfig-network-instance-types",
    "openconfig-policy-types",
    "openconfig-bgp-types",
    "openconfig-ospf-types",
    "openconfig-policy-forwarding",
    "openconfig-mpls-types",
    "openconfig-network-instance",
    "openconfig-bgp",
]

for attempt in range(20):
    cmd = ["yanglint", "-t", "config"]

    for directory in dirs:
        cmd += ["-p", str(directory)]

    cmd += [str(files[m]) for m in modules]
    cmd.append(str(target))

    result = subprocess.run(
        cmd, capture_output=True, text=True, timeout=90
    )

    output = result.stdout + result.stderr

    if result.returncode == 0:
        print("VALIDASI YANG SPINE1: PASS")
        break

    if result.returncode != 1:
        print("VALIDATOR ERROR:", result.returncode)
        break

    missing = re.findall(
        r'non-implemented module "([^"]+)"', output
    )

    new = [
        m for m in dict.fromkeys(missing)
        if m in files and m not in modules
    ]

    if not new:
        print("VALIDASI BELUM PASS")
        errors = [
            line for line in output.splitlines()
            if "libyang err" in line
        ]
        print("\n".join(errors[-5:]))
        break

    modules.extend(new)
    print("Modul ditambahkan:", ", ".join(new))

else:
    print("BATAS PERCOBAAN TERCAPAI")
