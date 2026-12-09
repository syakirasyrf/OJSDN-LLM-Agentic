import csv
from itertools import product

# FORMAL STATE MODEL
def classify(paths, route_ok, ping_ok):
    if paths >= 2 and route_ok and ping_ok:
        return "HEALTHY"
    if paths >= 1 and route_ok and ping_ok:
        return "DEGRADED"
    return "VIOLATION"

# INVARIANT VERIFICATION
def test_invariants():
    total = 0

    for paths, route, ping in product(
        range(4), [False, True], [False, True]
    ):
        state = classify(paths, route, ping)

        if state == "HEALTHY":
            assert paths >= 2 and route and ping

        if state == "DEGRADED":
            assert paths >= 1 and route and ping

        if state == "VIOLATION":
            assert paths == 0 or not route or not ping

        total += 1

    print("INVARIANTS: PASS", total, "kombinasi")

# TEMPORAL PROPERTIES
# G(ROLLBACK -> previously ROOT_CAUSE_CONFIRMED)
# G(ROLLBACK -> F(RECOVERED or SAFETY_CLEANUP))
def verify_trace(events):
    for i, event in enumerate(events):
        if event == "ROLLBACK":
            assert "ROOT_CAUSE_CONFIRMED" in events[:i]
            assert any(
                e in ("RECOVERED", "SAFETY_CLEANUP")
                for e in events[i+1:]
            )

test_invariants()

verify_trace([
    "HEALTHY",
    "ROOT_CAUSE_CONFIRMED",
    "ROLLBACK",
    "RECOVERED"
])

verify_trace([
    "HEALTHY",
    "ROOT_CAUSE_CONFIRMED",
    "ROLLBACK",
    "SAFETY_CLEANUP"
])

print("TEMPORAL TRACE TESTS: PASS")

# VALIDASI RIWAYAT NETWORKX ASLI
with open("hasil_agent_networkx.csv") as f:
    rows = list(csv.DictReader(f))

for row in rows:
    expected = classify(
        int(row["paths"]),
        row["route_ok"].lower() == "true",
        row["ping_ok"].lower() == "true"
    )
    assert expected == row["state"], (
        f"Mismatch pada {row['timestamp']}: "
        f"expected={expected}, actual={row['state']}"
    )

print(f"NETWORKX HISTORICAL INVARIANTS: PASS ({len(rows)} data)")
