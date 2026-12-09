"""Demo rollback non-permanen pada leaf2; jalankan hanya di lab OJAN."""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROUTER = "clab-ojan-fabric-leaf2"
PREFIX = "192.168.20.0/24"


def cmd(*args):
    out = subprocess.run(args, capture_output=True, text=True, timeout=20)
    if out.returncode != 0 or "% Unknown command" in out.stdout:
        raise RuntimeError(f"command failed: {args}\n{out.stdout}\n{out.stderr}")
    return out.stdout


def set_network(enable):
    directive = f"network {PREFIX}" if enable else f"no network {PREFIX}"
    cmd("docker", "exec", ROUTER, "vtysh",
        "-c", "configure terminal", "-c", "router bgp 65102",
        "-c", "address-family ipv4 unicast", "-c", directive)


def verify():
    out = subprocess.run([sys.executable, str(ROOT / "verify.py")],
                         cwd=ROOT, capture_output=True, text=True, timeout=30)
    if out.returncode not in (0, 1):
        raise RuntimeError(out.stdout + out.stderr)
    return out.returncode == 0


def wait_for(expected, timeout=35):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if verify() == expected:
            return True
        time.sleep(0.5)
    return False


def main():
    if not verify():
        raise SystemExit("DIBATALKAN: fabric awal belum PASS")
    config = cmd("docker", "exec", ROUTER, "vtysh", "-c", "show running-config")
    if not any(line.strip() == f"network {PREFIX}" for line in config.splitlines()):
        raise SystemExit("DIBATALKAN: leaf2 tidak mengiklankan prefix yang diharapkan")

    print("Kondisi awal: PASS")
    detected = recovered = False
    try:
        print("Simulasi: hentikan iklan rute client2 di leaf2")
        set_network(False)
        detected = wait_for(False)
        print("FAIL terdeteksi:", detected)
    finally:
        print("Rollback: kembalikan iklan rute client2 di leaf2")
        set_network(True)
        recovered = wait_for(True)
        print("PASS setelah rollback:", recovered)

    print("HASIL:", "BERHASIL" if detected and recovered else "PERLU DIPERIKSA")
    return 0 if detected and recovered else 1


if __name__ == "__main__":
    raise SystemExit(main())
