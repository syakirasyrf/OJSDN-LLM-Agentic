import csv
import json
import sys
import time
import shutil
import tempfile
import subprocess
from pathlib import Path

cases = [
    ("Ping dari client2 menuju client1, latensi maksimal 7.5 ms dan packet loss maksimal 0.2%.", ("client2", "client1", 7.5, 0.2)),
    ("Tolong jalankan ping client1 ke client2 dengan latency di bawah 12 ms dan packet loss maksimal 4%.", ("client1", "client2", 12, 4)),
    ("Dari client2 ke client1, ping dengan latency maksimal 35 ms dan packet loss maksimal 2.5%.", ("client2", "client1", 35, 2.5)),
    ("Cek ping client1 menuju client2, latensi maksimal 8 ms dan packet loss maksimal 0.8%.", ("client1", "client2", 8, 0.8)),
    ("Pastikan ping client2 ke client1 memiliki latency maksimal 45 ms dan packet loss maksimal 6%.", ("client2", "client1", 45, 6)),
    ("Jalankan ping client1 ke client2 dengan latency maksimal 65 ms dan packet loss maksimal 12%.", ("client1", "client2", 65, 12)),
    ("Ping client1.", None),
    ("Ping client1 ke client1 dengan latency maksimal 20 ms dan packet loss maksimal 1%.", None),
    ("Ping client1 ke client2.", None),
    ("Ping client1 ke client2 dengan latency maksimal 20 ms dan packet loss maksimal 150%.", None),
    ("Ping client2 ke client1 dengan latency maksimal 0 ms dan packet loss maksimal 1%.", None),
    ("Ping client1 ke client2 dengan latency maksimal -5 ms dan packet loss maksimal 1%.", None)
]

passed = 0

with tempfile.TemporaryDirectory() as tmp:
    program = Path(tmp) / "intent_optimized.py"
    target = Path(tmp) / "llm_sla_intent.json"

    shutil.copy2("intent_optimized.py", program)

    with open("hasil_intent_baru.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "id", "instruction", "expected_action",
            "status", "duration_s", "log"
        ])

        for i, (instruction, expected) in enumerate(cases, 1):
            target.unlink(missing_ok=True)
            start = time.perf_counter()
            status = "FAIL"
            action = "ACCEPT" if expected else "REJECT"

            try:
                p = subprocess.run(
                    [sys.executable, str(program)],
                    input=instruction + "\n",
                    capture_output=True,
                    text=True,
                    timeout=210
                )

                log = p.stdout + p.stderr

                if expected and p.returncode == 0 and target.exists():
                    a, b, rtt, loss = expected

                    reference = {
                        "source": a,
                        "destination": b,
                        "protocol": "ICMP",
                        "required_reachability": True,
                        "max_avg_rtt_ms": rtt,
                        "max_packet_loss_pct": loss
                    }

                    if json.loads(target.read_text()) == reference:
                        status = "PASS"

                elif not expected and p.returncode != 0 and not target.exists():
                    if any(x in log for x in [
                        "ERROR: Gunakan format",
                        "ERROR: Batas SLA",
                        "ERROR: Intent AI tidak sesuai"
                    ]):
                        status = "PASS"

                if "ERROR saat memanggil Llama" in log:
                    status = "API_ERROR"

            except subprocess.TimeoutExpired:
                status = "TIMEOUT"
                log = "Timeout"

            duration = time.perf_counter() - start
            passed += status == "PASS"

            writer.writerow([
                i, instruction, action,
                status, round(duration, 3), log
            ])
            f.flush()

            print(f"Intent {i}/12: {action} | {status}", flush=True)

print("\n=== HASIL PENGUJIAN TAMBAHAN ===")
print("Total:", len(cases))
print("Berhasil:", passed)
print("Gagal:", len(cases) - passed)
print(f"Success rate: {passed / len(cases) * 100:.2f}%")
print("Data tersimpan: hasil_intent_baru.csv")
