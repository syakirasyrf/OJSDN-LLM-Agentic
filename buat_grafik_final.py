import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

OUT = Path("hasil_statistik_final")

with open(OUT / "ringkasan_statistik.csv") as f:
    rows = list(csv.DictReader(f))

def get(method, parameter, metric="mean"):
    return float(next(
        r[metric] for r in rows
        if r["metode"] == method
        and r["parameter"] == parameter
    ))

plt.rcParams.update({
    "font.size": 11,
    "figure.dpi": 150
})

def bar_chart(labels, values, title, ylabel, filename,
              colors=None, log=False):
    fig, ax = plt.subplots(figsize=(9, 5))

    bars = ax.bar(labels, values, color=colors)

    if log:
        ax.set_yscale("log")

    ax.bar_label(
        bars,
        labels=[f"{v:.3f}" for v in values],
        padding=5
    )

    ax.set_title(title, fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)
    ax.margins(y=0.2)

    fig.tight_layout()
    fig.savefig(OUT / filename, dpi=300)
    plt.close(fig)

    print("SAVED:", filename)

methods = ["LLM Baseline", "LLM Optimized", "Rule-based"]
colors = ["#64748b", "#2563eb", "#16a34a"]

# 1. Tingkat keberhasilan intent
bar_chart(
    methods,
    [get(m, "duration_s", "success_rate_pct") for m in methods],
    "Perbandingan Keberhasilan Intent Translation",
    "Success Rate (%)",
    "01_success_rate.png",
    colors
)

# 2. Latency intent
bar_chart(
    methods,
    [get(m, "duration_s") for m in methods],
    "Perbandingan Waktu Pemrosesan Intent",
    "Waktu (detik, skala logaritmik)",
    "02_intent_latency.png",
    colors,
    log=True
)

# 3. Mean, Median, P95, P99
metrics = ["mean", "median", "p95", "p99"]
fig, ax = plt.subplots(figsize=(10, 5))

for i, method in enumerate(methods):
    positions = [j + (i-1)*0.25 for j in range(4)]

    ax.bar(
        positions,
        [get(method, "duration_s", k) for k in metrics],
        width=0.23,
        label=method,
        color=colors[i]
    )

ax.set_xticks(range(4), ["Mean", "Median", "P95", "P99"])
ax.set_yscale("log")
ax.set_ylabel("Waktu (detik, skala logaritmik)")
ax.set_title("Distribusi Latency Intent")
ax.legend()
ax.grid(axis="y", alpha=0.2)
fig.tight_layout()
fig.savefig(OUT / "03_intent_percentile.png", dpi=300)
plt.close(fig)
print("SAVED: 03_intent_percentile.png")

# 4. Agent vs Ansible
parameters = [
    "detection_s", "rollback_s",
    "verification_s", "total_s"
]

fig, ax = plt.subplots(figsize=(10, 5))

for i, method in enumerate(["Agent - prefix", "Ansible - prefix"]):
    positions = [j + (i-0.5)*0.35 for j in range(4)]

    bars = ax.bar(
        positions,
        [get(method, p) for p in parameters],
        width=0.32,
        label=method,
        color=["#16a34a", "#64748b"][i]
    )

    ax.bar_label(bars, fmt="%.3f", padding=3)

ax.set_xticks(
    range(4),
    ["Detection", "Rollback", "Verification", "Total"]
)
ax.set_ylabel("Waktu (detik)")
ax.set_title("Perbandingan Agent dan Ansible - Prefix Fault")
ax.legend()
ax.margins(y=0.2)
ax.grid(axis="y", alpha=0.2)
fig.tight_layout()
fig.savefig(OUT / "04_agent_vs_ansible.png", dpi=300)
plt.close(fig)
print("SAVED: 04_agent_vs_ansible.png")

# 5. Kompleksitas dan konvergensi
levels = ["Low", "Medium", "High"]

fig, ax = plt.subplots(figsize=(9, 5))

for parameter, label in [
    ("convergence_s", "Convergence"),
    ("total_s", "Total")
]:
    ax.plot(
        [1, 2, 3],
        [get("Complexity " + x, parameter) for x in levels],
        marker="o",
        linewidth=2,
        label=label
    )

ax.set_xticks([1, 2, 3], ["Low (1)", "Medium (2)", "High (3)"])
ax.set_ylim(bottom=0)
ax.set_xlabel("Kompleksitas tindakan")
ax.set_ylabel("Waktu (detik)")
ax.set_title("Kompleksitas terhadap Waktu Konvergensi")
ax.legend()
ax.grid(alpha=0.2)
fig.tight_layout()
fig.savefig(OUT / "05_complexity_convergence.png", dpi=300)
plt.close(fig)
print("SAVED: 05_complexity_convergence.png")

# 6. Downtime
downtime = [
    "Downtime Agent - link",
    "Downtime Agent - prefix",
    "Downtime Ansible - prefix"
]

bar_chart(
    ["Agent Link", "Agent Prefix", "Ansible Prefix"],
    [get(m, "downtime_estimated_s") for m in downtime],
    "Perbandingan Estimasi Downtime",
    "Downtime (detik)",
    "06_downtime.png",
    colors
)

print("\nPEMBUATAN GRAFIK: SELESAI")
