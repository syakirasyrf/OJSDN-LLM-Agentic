import csv
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

out = Path("grafik_hasil")
out.mkdir(exist_ok=True)

def read(filename):
    with open(filename) as f:
        return list(csv.DictReader(f))

def save(name):
    plt.tight_layout()
    plt.savefig(out / name, dpi=300)
    plt.close()

stats = read("statistik_intent.csv")
traffic = read("rekap_traffic.csv")

# Grafik akurasi AI
plt.figure(figsize=(8, 5))
bars = plt.bar(
    [r["metode"] for r in stats],
    [float(r["success_rate_pct"]) for r in stats],
    color=["#ef4444", "#22c55e"]
)
plt.bar_label(bars, fmt="%.1f%%")
plt.ylim(0, 115)
plt.ylabel("Success Rate (%)")
plt.title("Akurasi Intent Sebelum dan Setelah Optimasi")
save("01_akurasi_intent.png")

# Grafik waktu respons AI
plt.figure(figsize=(8, 5))
bars = plt.bar(
    [r["metode"] for r in stats],
    [float(r["mean_s"]) for r in stats],
    color=["#64748b", "#2563eb"]
)
plt.bar_label(bars, fmt="%.2f s")
plt.ylabel("Waktu Respons (s)")
plt.title("Perbandingan Waktu Respons AI")
save("02_waktu_respons.png")

# Grafik performa jaringan
for field, ylabel, filename in [
    ("throughput_mbps", "Throughput (Mbps)", "03_throughput.png"),
    ("loss_aktual_pct", "Packet Loss (%)", "04_packet_loss.png")
]:
    plt.figure(figsize=(8, 5))

    for rate in [100, 500]:
        data = sorted(
            [r for r in traffic if int(r["target_mbps"]) == rate],
            key=lambda r: float(r["loss_buatan_pct"])
        )

        plt.plot(
            ["Normal", "Ringan", "Sedang", "Berat"],
            [float(r[field]) for r in data],
            marker="o",
            label=f"{rate} Mbps"
        )

    plt.xlabel("Kondisi Jaringan")
    plt.ylabel(ylabel)
    plt.title("Pengaruh Gangguan terhadap " + ylabel)
    plt.legend()
    plt.grid(alpha=0.3)
    save(filename)

print("STATUS: PASS")
print("Empat grafik berhasil dibuat")
