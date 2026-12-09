import csv
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent

with (ROOT / "hasil_timing.csv").open(newline="") as f:
    data = list(csv.DictReader(f))

# Ambil 30 percobaan terakhir
data = data[-30:]

hasil = []
for i, row in enumerate(data, 1):
    if row["status"].strip() != "PASS":
        continue
    try:
        d = float(row["detection_s"])
        r = float(row["recovery_s"])
        if math.isfinite(d) and math.isfinite(r):
            hasil.append((i, d, r))
    except (ValueError, TypeError):
        pass

if not hasil:
    raise SystemExit("ERROR: Tidak ada data PASS yang valid.")

deteksi = [r[1] for r in hasil]
recovery = [r[2] for r in hasil]

def p95(values):
    values = sorted(values)
    return values[math.ceil(len(values) * 0.95) - 1]

print("=== ANALISIS 30 EKSPERIMEN OJAN ===")
print("Total percobaan:", len(data))
print("Berhasil:", len(hasil))
print("Gagal / tidak valid:", len(data) - len(hasil))
print("Success Rate:", round(len(hasil) / len(data) * 100, 2), "%")
print("Rata-rata Deteksi:", round(statistics.mean(deteksi), 3), "detik")
print("Rata-rata Recovery:", round(statistics.mean(recovery), 3), "detik")
print("Median Deteksi:", round(statistics.median(deteksi), 3), "detik")
print("Median Recovery:", round(statistics.median(recovery), 3), "detik")
print("P95 Deteksi:", round(p95(deteksi), 3), "detik")
print("P95 Recovery:", round(p95(recovery), 3), "detik")

# Buat grafik SVG tanpa library tambahan
W, H = 900, 480
left, right, top, bottom = 85, 35, 75, 80
pw = W - left - right
ph = H - top - bottom
ymax = max(1, math.ceil(max(deteksi + recovery) + 0.5))

def x(i):
    return left + (i - 1) * pw / max(1, len(data) - 1)

def y(value):
    return top + ph * (1 - value / ymax)

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
    '<rect width="100%" height="100%" fill="white"/>',
    '<text x="450" y="35" text-anchor="middle" font-size="22" font-weight="bold">OJAN - Detection vs Recovery Time</text>',
    '<text x="450" y="60" text-anchor="middle" font-size="13" fill="#555">30 Percobaan Terakhir</text>'
]

for tick in range(6):
    value = ymax * tick / 5
    yy = y(value)
    svg.append(f'<line x1="{left}" y1="{yy}" x2="{W-right}" y2="{yy}" stroke="#ddd"/>')
    svg.append(f'<text x="{left-12}" y="{yy+5}" text-anchor="end" font-size="12">{value:.1f}</text>')

for i in range(1, len(data) + 1):
    if i == 1 or i % 5 == 0 or i == len(data):
        svg.append(f'<text x="{x(i)}" y="{H-bottom+22}" text-anchor="middle" font-size="12">{i}</text>')

svg.append(f'<text x="450" y="{H-27}" text-anchor="middle" font-size="14">Percobaan ke-</text>')
svg.append('<text x="22" y="240" transform="rotate(-90 22 240)" text-anchor="middle" font-size="14">Waktu (detik)</text>')

for color, index in [("#2563eb", 1), ("#e11d48", 2)]:
    points = " ".join(f"{x(i):.1f},{y(row[index]):.1f}" for i, *values in [] for row in [])
    points = " ".join(f"{x(row[0]):.1f},{y(row[index]):.1f}" for row in hasil)
    svg.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5"/>')
    for row in hasil:
        svg.append(f'<circle cx="{x(row[0]):.1f}" cy="{y(row[index]):.1f}" r="3.5" fill="{color}"/>')

svg.append('<line x1="255" y1="426" x2="285" y2="426" stroke="#2563eb" stroke-width="3"/>')
svg.append('<text x="294" y="431" font-size="13">Detection Time</text>')
svg.append('<line x1="495" y1="426" x2="525" y2="426" stroke="#e11d48" stroke-width="3"/>')
svg.append('<text x="534" y="431" font-size="13">Recovery Time</text>')
svg.append('</svg>')

(ROOT / "grafik_timing.svg").write_text("\n".join(svg))

print("\nGrafik berhasil dibuat: grafik_timing.svg")
