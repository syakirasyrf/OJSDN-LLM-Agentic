import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLIENT = "clab-ojan-fabric-client1"
TARGET = "192.168.20.10"

def run(*args, timeout=45):
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        timeout=timeout
    )

def monitor(tahap):
    print(f"\n=== {tahap} ===", flush=True)

    hasil = run(
        sys.executable,
        str(ROOT / "monitor_sla_llm.py")
    )

    print(hasil.stdout, flush=True)

    if hasil.stderr:
        print(hasil.stderr, flush=True)

    return hasil

def is_status(hasil, status):
    return (
        f"SLA STATUS: {status}" in hasil.stdout
        and hasil.returncode == (
            0 if status == "PASS" else 1
        )
    )

print("=== OJAN SLA HEALING AGENT ===", flush=True)

# Periksa jaringan awal
awal = monitor("1. KONDISI AWAL")

if not is_status(awal, "PASS"):
    sys.exit("STOP: Jaringan awal belum normal")

# Identifikasi interface Client 1
pid = run(
    "docker", "inspect", "-f",
    "{{.State.Pid}}", CLIENT
).stdout.strip()

route = run(
    "docker", "exec", CLIENT,
    "ip", "route", "get", TARGET
)

if route.returncode != 0:
    sys.exit("ERROR: Gagal membaca route")

tokens = route.stdout.split()

if "dev" not in tokens:
    sys.exit("ERROR: Interface tidak ditemukan")

dev = tokens[tokens.index("dev") + 1]

print("Interface:", dev)

# Periksa agar tidak mengganggu netem yang sudah ada
existing = run(
    "nsenter", "-t", pid, "-n",
    "tc", "qdisc", "show", "dev", dev
)

if existing.returncode != 0:
    sys.exit("ERROR: Gagal memeriksa qdisc")

if "netem" in existing.stdout:
    sys.exit("STOP: Sudah ada netem pada interface")

cleanup = [
    "nsenter", "-t", pid, "-n",
    "tc", "qdisc", "del",
    "dev", dev, "root"
]

applied = False

try:
    print("\n=== 2. SIMULASI GANGGUAN ===")

    subprocess.run(
        [
            "nsenter", "-t", pid, "-n",
            "tc", "qdisc", "add",
            "dev", dev, "root",
            "netem", "delay", "50ms",
            "loss", "10%"
        ],
        check=True,
        timeout=10
    )

    applied = True

    gangguan = monitor("3. DETEKSI GANGGUAN")

    if not is_status(gangguan, "VIOLATION"):
        raise RuntimeError(
            "Pelanggaran SLA belum terdeteksi"
        )

    print("\nAGENT: VIOLATION terdeteksi")
    print("AGENT: Menjalankan pemulihan otomatis")

    subprocess.run(
        cleanup,
        check=True,
        timeout=10
    )
    applied = False

    akhir = monitor("4. VERIFIKASI PEMULIHAN")

    if not is_status(akhir, "PASS"):
        raise RuntimeError(
            "Jaringan belum kembali PASS"
        )

    print("\nHASIL SLA HEALING AGENT: PASS")

finally:
    # Pemulihan darurat jika pengujian gagal
    if applied:
        print("CLEANUP: Menghapus gangguan netem")
        subprocess.run(cleanup, check=False)
