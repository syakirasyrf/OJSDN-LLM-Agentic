import csv
import json
import time
import shutil
import sys
import subprocess
import tempfile
from pathlib import Path

templates = [
    "Dari {a} ke {b}, lakukan ping dengan latency maksimal {r} ms dan packet loss maksimal {l}%.",
    "Lakukan ping dari {a} menuju {b}, latency tidak lebih dari {r} ms dan packet loss maksimal {l}%.",
    "Pastikan {a} bisa ping {b} dengan latency maksimal {r} ms dan packet loss hingga {l}%.",
    "Uji ping {a} ke {b} dengan latensi maksimal {r} ms dan packet loss maksimal {l}%.",
    "Jaga koneksi ping dari {a} ke {b}, latency maksimal {r} ms dan packet loss maksimal {l}%.",
    "Periksa ping antara {a} dan {b}, latency maksimal {r} ms dan packet loss maksimal {l}%.",
    "Koneksi ping dari {a} ke {b} harus memiliki latency maksimal {r} ms dan packet loss maksimal {l}%.",
    "Verifikasi ping {a} menuju {b} dengan latency maksimal {r} ms dan packet loss maksimal {l}%.",
    "Pastikan ping dari {a} ke {b} memenuhi latensi maksimal {r} ms dan packet loss maksimal {l}%.",
    "Monitor ping dari {a} menuju {b}, latency maksimal {r} ms dan packet loss maksimal {l}%."
]

profiles = [
    (5, 0), (10, 1), (15, 2), (20, 3),
    (25, 5), (30, 0.5), (40, 1.5),
    (50, 10), (75, 15), (100, 20)
]

dataset = []

for i, (rtt, loss) in enumerate(profiles):
    for j, template in enumerate(templates):
        a, b = (
            ("client1", "client2")
            if (i + j) % 2 == 0
            else ("client2", "client1")
        )

        dataset.append({
            "instruction": template.format(
                a=a, b=b, r=rtt, l=loss
            ),
            "expected": {
                "source": a,
                "destination": b,
                "protocol": "ICMP",
                "required_reachability": True,
                "max_avg_rtt_ms": rtt,
                "max_packet_loss_pct": loss
            }
        })

Path("dataset_intent.json").write_text(
    json.dumps(dataset, indent=2)
)

limit = int(sys.argv[1]) if len(sys.argv) > 1 else 5

if not 1 <= limit <= 100:
    sys.exit("Jumlah pengujian harus 1-100")

passed = 0
output = f"hasil_intent_rule_based_{limit}.csv"

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    program = folder / "intent_rule_based.py"
    shutil.copy2("intent_rule_based.py", program)

    with open(output, "w", newline="") as f:
        writer = csv.writer(f)

        writer.writerow([
            "id", "instruction", "expected",
            "actual", "status", "duration_s",
            "log"
        ])

        for i, case in enumerate(dataset[:limit], 1):
            target = folder / "llm_sla_intent.json"
            target.unlink(missing_ok=True)

            start = time.perf_counter()
            actual = {}
            status = "FAIL"

            try:
                p = subprocess.run(
                    [sys.executable, str(program)],
                    input=case["instruction"] + "\n",
                    capture_output=True,
                    text=True,
                    timeout=210
                )

                log = p.stdout + p.stderr

                if target.exists():
                    actual = json.loads(target.read_text())

                if (
                    p.returncode == 0
                    and actual == case["expected"]
                ):
                    status = "PASS"

                elif "ERROR saat memanggil Llama" in log:
                    status = "API_ERROR"

            except subprocess.TimeoutExpired:
                status = "TIMEOUT"
                log = "Batas waktu terlampaui"

            duration = time.perf_counter() - start

            if status == "PASS":
                passed += 1

            writer.writerow([
                i, case["instruction"],
                json.dumps(case["expected"]),
                json.dumps(actual),
                status, round(duration, 3), log
            ])
            f.flush()

            print(
                f"Intent {i}/{limit}: "
                f"{status} ({duration:.2f} s)",
                flush=True
            )

print("\n=== HASIL EKSPERIMEN INTENT ===")
print("Total:", limit)
print("Berhasil:", passed)
print("Tidak berhasil:", limit - passed)
print(f"Success rate: {passed / limit * 100:.2f}%")
print("Data tersimpan:", output)
