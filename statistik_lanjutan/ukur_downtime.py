import csv
import re
import sys
import time
import signal
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "statistik_lanjutan"
INTERVAL = 0.2
RUNS = 3

pid = subprocess.check_output([
    "docker", "inspect", "-f", "{{.State.Pid}}",
    "clab-ojan-fabric-client1"
], text=True).strip()

if int(pid) <= 0:
    sys.exit("STOP: Client1 tidak aktif")

tests = [
    ("Agent", "link", "recovery_timing.py"),
    ("Agent", "prefix", "recovery_timing.py")
]

if shutil.which("ansible-playbook"):
    tests.append(
        ("Ansible", "prefix", "recovery_ansible.py")
    )
else:
    print("Ansible tidak ditemukan, pengujian Ansible dilewati")

file = OUT / "hasil_downtime.csv"

with file.open("a", newline="") as f:
    writer = csv.writer(f)

    if f.tell() == 0:
        writer.writerow([
            "method", "fault", "trial",
            "received", "lost",
            "downtime_estimated_s", "status"
        ])

    for method, fault, script in tests:
        for trial in range(1, RUNS + 1):

            print(
                f"\n{method} - {fault} - {trial}/{RUNS}",
                flush=True
            )

            name = f"{method}_{fault}_{trial}"
            log = OUT / f"ping_{name}.txt"

            with log.open("w") as pf:
                ping = subprocess.Popen([
                    "nsenter", "-t", pid, "-n",
                    "ping", "-n", "-D",
                    "-i", str(INTERVAL),
                    "192.168.20.10"
                ], stdout=pf, stderr=pf)

                try:
                    time.sleep(2)

                    if "bytes from" not in log.read_text():
                        sys.exit("STOP: Ping awal belum berhasil")

                    result = subprocess.run(
                        [sys.executable, script, fault],
                        cwd=ROOT,
                        capture_output=True,
                        text=True
                    )

                    (OUT / f"recovery_{name}.txt").write_text(
                        result.stdout + result.stderr
                    )

                    time.sleep(2)

                finally:
                    if ping.poll() is None:
                        ping.send_signal(signal.SIGINT)
                    ping.wait()

            seq = sorted(set(
                int(x) for x in re.findall(
                    r"bytes from.*?icmp_seq=(\d+)",
                    log.read_text()
                )
            ))

            gaps = [
                max(0, b-a-1)
                for a, b in zip(seq, seq[1:])
            ]

            lost = sum(gaps)
            downtime = round(max(gaps, default=0)
                             * INTERVAL, 3)

            status = (
                "PASS"
                if result.returncode == 0 and len(seq) > 1
                else "FAIL"
            )

            writer.writerow([
                method, fault, trial,
                len(seq), lost, downtime, status
            ])
            f.flush()

            print("Lost packets:", lost)
            print("Estimated downtime:", downtime, "s")
            print("Recovery:", status, flush=True)

            if status != "PASS":
                sys.exit("STOP: Periksa log eksperimen")

print("\nDATA SAVED:", file)
