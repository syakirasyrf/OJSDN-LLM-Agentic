import sys
import time
from pathlib import Path

from rollback_demo import (
    ROUTER, PREFIX, cmd,
    set_network, verify, wait_for
)

ROOT = Path(__file__).resolve().parent

print("=== OJAN BACKUP-BASED ROLLBACK TEST ===", flush=True)

# Cari backup terbaru
files = sorted(
    (ROOT / "backups").glob("*/leaf2.running.conf")
)

if not files:
    sys.exit("STOP: Backup Leaf 2 tidak ditemukan")

backup_file = files[-1]
backup = backup_file.read_text()

print("Backup:", backup_file)

# Periksa bahwa backup memuat konfigurasi BGP yang benar
if not (
    "router bgp 65102" in backup
    and any(
        line.strip() == f"network {PREFIX}"
        for line in backup.splitlines()
    )
):
    sys.exit("STOP: Backup tidak sesuai konfigurasi BGP")

def bgp_lines(text):
    keys = (
        "router bgp ",
        "bgp router-id ",
        "neighbor ",
        "network "
    )
    return sorted(
        line.strip()
        for line in text.splitlines()
        if line.strip().startswith(keys)
    )

# Bandingkan backup dengan konfigurasi saat ini
before = cmd(
    "docker", "exec", ROUTER,
    "vtysh", "-c", "show running-config"
)

if bgp_lines(before) != bgp_lines(backup):
    sys.exit(
        "STOP: Konfigurasi aktif berbeda dari backup"
    )

if not verify():
    sys.exit("STOP: Jaringan awal belum PASS")

print("Kondisi awal: PASS")
print("Backup comparison: MATCH")

detected = False
restored = False

try:
    print("\n=== SIMULASI KESALAHAN BGP ===")
    set_network(False)

    detected = wait_for(False, timeout=35)

    print("Gangguan terdeteksi:", detected)

finally:
    print("\n=== MENJALANKAN ROLLBACK ===")

    # Backup sudah memastikan prefix ini ada
    # pada konfigurasi awal
    set_network(True)

    restored = wait_for(True, timeout=35)

    print("Jaringan kembali PASS:", restored)

# Periksa hasil konfigurasi setelah rollback
after = cmd(
    "docker", "exec", ROUTER,
    "vtysh", "-c", "show running-config"
)

same_config = bgp_lines(before) == bgp_lines(after)

print("\n=== HASIL AKHIR ===")
print("Deteksi gangguan:", "PASS" if detected else "FAIL")
print("Rollback:", "PASS" if restored else "FAIL")
print(
    "Konfigurasi BGP sesuai backup:",
    "PASS" if same_config else "FAIL"
)

success = detected and restored and same_config

print(
    "RESULT:",
    "ROLLBACK VERIFIED" if success else "FAIL"
)

sys.exit(0 if success else 1)
