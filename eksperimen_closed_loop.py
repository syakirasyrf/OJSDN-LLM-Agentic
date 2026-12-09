import csv
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CSV = ROOT / "hasil_closed_loop.csv"

with CSV.open("a", newline="") as f:
    writer = csv.writer(f)
    if CSV.stat().st_size == 0:
        writer.writerow(
            ["waktu", "percobaan", "durasi_total_s", "status"]
        )

    for i in range(1, 4):
        print(f"\n=== PERCOBAAN {i}/3 ===", flush=True)
        awal = time.monotonic()

        hasil = subprocess.run(
            [sys.executable, str(ROOT / "closed_loop.py")],
            cwd=ROOT,
            capture_output=True,
            text=True
        )

        durasi = round(time.monotonic() - awal, 3)
        berhasil = (
            hasil.returncode == 0
            and "HASIL CLOSED-LOOP DEMO: PASS" in hasil.stdout
        )
        status = "PASS" if berhasil else "FAIL"

        (ROOT / f"log_percobaan_{i}.txt").write_text(
            hasil.stdout + "\n" + hasil.stderr
        )

        writer.writerow([
            datetime.now().isoformat(timespec="seconds"),
            i,
            durasi,
            status
        ])
        f.flush()

        print(f"Status: {status}", flush=True)
        print(f"Durasi total: {durasi} detik", flush=True)

        if not berhasil:
            print("Pengujian dihentikan. Periksa log.")
            break

print("\nHasil tersimpan: hasil_closed_loop.csv")
