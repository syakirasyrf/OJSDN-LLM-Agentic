import csv
import time
from datetime import datetime
from pathlib import Path

from rollback_demo import (
    ROUTER, PREFIX, cmd,
    set_network, verify, wait_for
)

ROOT = Path(__file__).resolve().parent
CSV = ROOT / "hasil_timing.csv"

print("=== EKSPERIMEN WAKTU DETEKSI & ROLLBACK ===", flush=True)

# Pastikan jaringan normal sebelum eksperimen
if not verify():
    raise SystemExit("STOP: Kondisi awal jaringan FAIL")

# Pastikan konfigurasi awal yang akan diuji tersedia
config = cmd(
    "docker", "exec", ROUTER,
    "vtysh", "-c", "show running-config"
)

if not any(
    line.strip() == f"network {PREFIX}"
    for line in config.splitlines()
):
    raise SystemExit("STOP: Konfigurasi BGP awal tidak sesuai")

detected = False
recovered = False
detection_s = None
recovery_s = None

print("Kondisi awal: PASS", flush=True)

try:
    print("Membuat gangguan BGP...", flush=True)
    set_network(False)

    awal_deteksi = time.monotonic()
    detected = wait_for(False, timeout=35)

    if detected:
        detection_s = time.monotonic() - awal_deteksi

finally:
    print("Menjalankan rollback...", flush=True)

    awal_recovery = time.monotonic()
    set_network(True)
    recovered = wait_for(True, timeout=35)

    if recovered:
        recovery_s = time.monotonic() - awal_recovery

status = "PASS" if detected and recovered else "FAIL"

with CSV.open("a", newline="") as f:
    writer = csv.writer(f)

    if f.tell() == 0:
        writer.writerow([
            "timestamp",
            "detection_s",
            "recovery_s",
            "status"
        ])

    writer.writerow([
        datetime.now().isoformat(timespec="seconds"),
        round(detection_s, 3) if detection_s is not None else "",
        round(recovery_s, 3) if recovery_s is not None else "",
        status
    ])

print("\n=== HASIL PENGUKURAN ===")
print("Detection Time:", detection_s, "detik")
print("Recovery Time:", recovery_s, "detik")
print("STATUS:", status)
print("Data tersimpan di hasil_timing.csv")

raise SystemExit(0 if status == "PASS" else 1)
