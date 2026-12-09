import csv
import math
import statistics as st
from pathlib import Path

OUT = Path("hasil_statistik_final")
OUT.mkdir(exist_ok=True)
summary = []

def read(file):
    with open(file, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def percentile(values, p):
    values = sorted(values)
    k = (len(values) - 1) * p
    low = math.floor(k)
    high = math.ceil(k)
    return values[low] + (
        values[high] - values[low]
    ) * (k - low)

def analyze(name, rows, columns, status="status"):
    if not rows:
        return

    total = len(rows)
    passed = sum(
        r.get(status, "").strip().upper() == "PASS"
        for r in rows
    )

    rate = passed / total * 100

    print(f"\n=== {name} ===")
    print(f"Success: {passed}/{total} ({rate:.1f}%)")

    for col in columns:
        values = []

        for row in rows:
            try:
                value = float(row[col])
                if math.isfinite(value):
                    values.append(value)
            except (ValueError, TypeError, KeyError):
                continue

        if not values:
            print(f"{col}: DATA TIDAK TERSEDIA")
            continue

        result = {
            "metode": name,
            "parameter": col,
            "total": total,
            "sampel_valid": len(values),
            "berhasil": passed,
            "success_rate_pct": round(rate, 3),
            "mean": round(st.mean(values), 3),
            "median": round(st.median(values), 3),
            "p95": round(percentile(values, 0.95), 3),
            "p99": round(percentile(values, 0.99), 3),
            "min": round(min(values), 3),
            "max": round(max(values), 3),
            "std_dev": round(st.stdev(values), 3)
                if len(values) > 1 else ""
        }

        summary.append(result)

        print(
            f"{col}: "
            f"N={len(values)} | "
            f"Mean={result['mean']} | "
            f"Median={result['median']} | "
            f"P95={result['p95']} | "
            f"P99={result['p99']}"
        )

# 1. Perbandingan metode intent
for name, file in [
    ("LLM Baseline", "hasil_intent_100.csv"),
    ("LLM Optimized", "hasil_intent_optimized_100.csv"),
    ("Rule-based", "hasil_intent_rule_based_100.csv")
]:
    analyze(name, read(file), ["duration_s"])

# 2. Dynamic Rollback timing
analyze(
    "Dynamic Rollback Timing",
    read("hasil_timing.csv"),
    ["detection_s", "recovery_s"]
)

# 3. Ansible dan Agent Recovery
columns = [
    "detection_s", "rollback_s",
    "verification_s", "total_s"
]

for name, file in [
    ("Ansible",
     "eksperimen_ansible/20261118_165827/hasil_recovery.csv"),
    ("Agent",
     "eksperimen_recovery/20261118_164130/hasil_recovery.csv")
]:
    rows = read(file)

    for fault in sorted({r["fault"] for r in rows}):
        analyze(
            f"{name} - {fault}",
            [r for r in rows if r["fault"] == fault],
            columns
        )

# 4. Kompleksitas dan konvergensi
rows = read("statistik_lanjutan/hasil_complexity.csv")

for level in sorted({r["complexity"] for r in rows}):
    analyze(
        f"Complexity {level}",
        [r for r in rows if r["complexity"] == level],
        ["actions", "execution_s", "convergence_s", "total_s"]
    )

# 5. Downtime
rows = read("statistik_lanjutan/hasil_downtime.csv")

groups = sorted({(r["method"], r["fault"]) for r in rows})

for method, fault in groups:
    analyze(
        f"Downtime {method} - {fault}",
        [r for r in rows
         if r["method"] == method and r["fault"] == fault],
        ["downtime_estimated_s", "received", "lost"]
    )

# 6. Latency dan token LLM
rows = read("statistik_lanjutan/hasil_latency_token.csv")

for model in sorted({r["model"] for r in rows}):
    analyze(
        f"Latency Token {model}",
        [r for r in rows if r["model"] == model],
        [
            "translation_s",
            "intent_to_execution_s",
            "intent_to_result_s",
            "input_tokens",
            "output_tokens"
        ],
        status="ping_status"
    )

# 7. Simpan hasil
output = OUT / "ringkasan_statistik.csv"

with open(output, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=summary[0].keys())
    writer.writeheader()
    writer.writerows(summary)

print("\nPENGOLAHAN STATISTIK: SELESAI")
print("File:", output)
