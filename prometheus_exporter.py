import subprocess
import sys
import time
import re
from prometheus_client import Gauge, start_http_server

paths = Gauge("fabric_active_paths", "Jumlah jalur independen")
route = Gauge("fabric_bgp_route", "Status rute BGP")
ping = Gauge("fabric_reachability", "Status konektivitas")
health = Gauge("fabric_health", "0=Violation 1=Degraded 2=Healthy")
monitor = Gauge("fabric_monitor_ok", "Status pengambilan data")

start_http_server(9108, addr="127.0.0.1")
print("Exporter running on port 9108", flush=True)

while True:
    try:
        p = subprocess.run(
            [sys.executable, "agent_networkx.py"],
            capture_output=True, text=True, timeout=90
        )

        text = p.stdout
        state = re.search(r"STATE: (HEALTHY|DEGRADED|VIOLATION)", text)

        if not state:
            raise RuntimeError(p.stderr or "Monitoring gagal")

        paths.set(int(re.search(r"Jalur independen: (\d+)", text).group(1)))
        route.set(int("Rute BGP: PASS" in text))
        ping.set(int("Reachability: PASS" in text))
        health.set({"VIOLATION": 0, "DEGRADED": 1, "HEALTHY": 2}[state.group(1)])
        monitor.set(1)

        print("STATE:", state.group(1), flush=True)

    except Exception as e:
        monitor.set(0)
        for metric in [paths, route, ping, health]:
            metric.set(float("nan"))
        print("ERROR:", e, flush=True)

    time.sleep(5)
