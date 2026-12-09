import subprocess
from datetime import datetime

ROUTER = "clab-ojan-fabric-leaf1"

pid = subprocess.check_output(
    ["docker", "inspect", "-f", "{{.State.Pid}}", ROUTER],
    text=True
).strip()

print("=== EVENT TELEMETRY LEAF1 ===", flush=True)
print("Memantau perubahan link router...", flush=True)
print("Tekan Ctrl+C untuk berhenti", flush=True)

process = subprocess.Popen(
    ["nsenter", "-t", pid, "-n", "ip", "-ts", "monitor", "link"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    bufsize=1
)

try:
    for line in process.stdout:
        if line.strip():
            print(
                datetime.now().isoformat(timespec="milliseconds"),
                line.strip(),
                flush=True
            )
except KeyboardInterrupt:
    print("\nMonitoring dihentikan")
finally:
    process.terminate()
    process.wait()
