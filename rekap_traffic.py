import json
import csv
import re
from pathlib import Path

folder = Path("eksperimen_traffic/20261118_150419")
rows = []

# Data jaringan normal
for rate in [100, 200, 300, 400, 500]:
    text = Path(f"iperf_normal_{rate}mbps.txt").read_text()

    m = re.search(
        r"([\d.]+)\s+Mbits/sec\s+([\d.]+)\s+ms\s+\d+/\d+\s+\(([\d.]+)%\)\s+receiver",
        text
    )

    if not m:
        raise ValueError(f"Data normal {rate} Mbps tidak valid")

    throughput, jitter, loss = map(float, m.groups())

    rows.append([
        "Normal", rate, 0, 0,
        throughput, jitter, loss
    ])

# Data jaringan saat gangguan
for rate in [100, 500]:
    for delay, loss in [(50, 5), (75, 10), (100, 20)]:

        name = f"{rate}mbps_{delay}ms_{loss}loss"

        if (rate, delay, loss) == (500, 75, 10):
            name += "_retry"

        data = json.loads((folder / f"{name}.json").read_text())

        if data.get("error"):
            raise ValueError(f"Eksperimen gagal: {name}")

        hasil = data["end"]["sum_received"]

        rows.append([
            "Gangguan", rate, delay, loss,
            round(hasil["bits_per_second"] / 1e6, 3),
            round(hasil["jitter_ms"], 4),
            round(hasil["lost_percent"], 3)
        ])

header = [
    "kondisi", "target_mbps", "delay_buatan_ms",
    "loss_buatan_pct", "throughput_mbps",
    "jitter_ms", "loss_aktual_pct"
]

with open("rekap_traffic.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(header)
    writer.writerows(rows)

print("=== REKAP HASIL EKSPERIMEN ===")
print(",".join(header))

for row in rows:
    print(",".join(map(str, row)))

print("\nTotal eksperimen valid:", len(rows))
print("Data tersimpan: rekap_traffic.csv")
print("STATUS: PASS")
