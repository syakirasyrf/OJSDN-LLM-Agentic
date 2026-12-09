import csv
import re
import sys
import subprocess
from pathlib import Path
from datetime import datetime

out = Path("eksperimen_recovery") / datetime.now().strftime("%Y%m%d_%H%M%S")
out.mkdir(parents=True)

with (out / "hasil_recovery.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["trial", "fault", "detection_s", "rollback_s", "verification_s", "total_s", "status"])

    for i in range(1, 31):
        for fault in ["link", "prefix"]:
            p = subprocess.run(
                [sys.executable, "recovery_timing.py", fault],
                capture_output=True, text=True
            )

            log = p.stdout + p.stderr
            (out / f"{fault}_{i:02d}.txt").write_text(log)

            values = re.findall(r"^(?:Detection|Rollback|Verification|Total recovery) time: ([\d.]+) s", log, re.M)

            ok = p.returncode == 0 and len(values) == 4 and "DYNAMIC ROLLBACK: PASS" in log
            status = "PASS" if ok else "FAIL"

            w.writerow([i, fault, *(values if ok else [""] * 4), status])
            f.flush()
            print(f"{fault} {i}/30: {status}", flush=True)

            if not ok:
                sys.exit(f"STOP: Periksa log di {out}")

print("Total eksperimen: 60")
print("Data tersimpan:", out)
print("STATUS: PASS")
