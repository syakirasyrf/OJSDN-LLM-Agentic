import csv
import statistics as st

rows = []

files = {
    "Baseline": "hasil_intent_100.csv",
    "Optimasi": "hasil_intent_optimized_100.csv"
}

for metode, filename in files.items():
    with open(filename) as f:
        data = list(csv.DictReader(f))

    total = len(data)
    berhasil = sum(r["status"] == "PASS" for r in data)
    waktu = [float(r["duration_s"]) for r in data]

    hasil = {
        "metode": metode,
        "total": total,
        "berhasil": berhasil,
        "gagal": total - berhasil,
        "success_rate_pct": round(berhasil / total * 100, 2),
        "mean_s": round(st.mean(waktu), 3),
        "median_s": round(st.median(waktu), 3),
        "min_s": round(min(waktu), 3),
        "max_s": round(max(waktu), 3),
        "std_dev_s": round(st.stdev(waktu), 3)
    }

    rows.append(hasil)

    print("\n===", metode.upper(), "===")
    for key, value in hasil.items():
        print(f"{key}: {value}")

with open("statistik_intent.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

print("\nData tersimpan: statistik_intent.csv")
print("STATUS: PASS")
