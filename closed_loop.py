import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def jalankan(nama, file, batas=180):
    print(f"\n=== {nama} ===", flush=True)
    try:
        hasil = subprocess.run(
            [sys.executable, str(ROOT / file)],
            cwd=ROOT,
            timeout=batas
        )
        return hasil.returncode == 0
    except Exception as e:
        print("ERROR:", e)
        return False

mulai = time.monotonic()

print("=== OJAN CLOSED-LOOP DEMO ===")

if not jalankan("1. LLAMA MEMBUAT INTENT", "llm_intent.py"):
    sys.exit("STOP: Llama gagal membuat intent")

if not jalankan("2. VERIFIKASI AWAL", "verify_llm.py"):
    sys.exit("STOP: Jaringan belum normal. Gangguan tidak dijalankan.")

rollback = jalankan(
    "3. SIMULASI GANGGUAN DAN ROLLBACK",
    "rollback_demo.py"
)

verifikasi = jalankan(
    "4. VERIFIKASI AKHIR",
    "verify_llm.py"
)

print("\nWaktu total:", round(time.monotonic() - mulai, 3), "detik")
print("Catatan: waktu total program, bukan downtime jaringan.")

if rollback and verifikasi:
    print("HASIL CLOSED-LOOP DEMO: PASS")
else:
    print("HASIL CLOSED-LOOP DEMO: FAIL")
    sys.exit(1)
