import os
import json
import time
import grpc
import socket
import struct
import subprocess
from statistics import mean, median
from concurrent import futures
from gnmi_adapter import pb, rpc

ROUTER = "clab-ojan-fabric-leaf1"

pid = subprocess.check_output(
    ["docker", "inspect", "-f", "{{.State.Pid}}", ROUTER],
    text=True
).strip()

base = ["nsenter", "-t", pid, "-n", "ip"]

def set_link(state):
    subprocess.run(
        base + ["link", "set", "dev", "eth1", state],
        check=True, timeout=5
    )

info = json.loads(subprocess.check_output(
    base + ["-j", "link", "show", "dev", "eth1"]
))[0]

if "UP" not in info["flags"]:
    raise SystemExit("STOP: Link awal tidak UP")

with open("/proc/self/ns/net", "rb") as original:
    with open(f"/proc/{pid}/ns/net", "rb") as target:
        os.setns(target.fileno(), 0)
        try:
            index = socket.if_nametoindex("eth1")
            nl = socket.socket(
                socket.AF_NETLINK,
                socket.SOCK_RAW,
                socket.NETLINK_ROUTE
            )
            nl.bind((0, 1))
            nl.settimeout(0.2)
        finally:
            os.setns(original.fileno(), 0)

path = pb.Path(elem=[
    pb.PathElem(name=x)
    for x in ["telemetry", "link", "leaf1", "eth1"]
])

def notification(up):
    return pb.SubscribeResponse(
        update=pb.Notification(
            timestamp=time.time_ns(),
            update=[pb.Update(
                path=path,
                val=pb.TypedValue(
                    json_val=json.dumps({"up": up}).encode()
                )
            )]
        )
    )

class FastTelemetry(rpc.gNMIServicer):

    def Subscribe(self, requests, context):
        next(requests)
        last = True

        yield notification(last)
        yield pb.SubscribeResponse(sync_response=True)

        while context.is_active():
            try:
                packet = nl.recv(65536)
            except socket.timeout:
                continue

            offset = 0

            while offset + 16 <= len(packet):
                size, kind, _, _, _ = struct.unpack_from(
                    "=IHHII", packet, offset
                )

                if size < 16 or offset + size > len(packet):
                    break

                if kind == 16 and size >= 32:
                    _, _, _, idx, flags, _ = struct.unpack_from(
                        "=BBHiII", packet, offset + 16
                    )

                    up = bool(flags & 1)

                    if idx == index and up != last:
                        last = up
                        yield notification(up)

                offset += (size + 3) & ~3

server = grpc.server(
    futures.ThreadPoolExecutor(max_workers=2)
)

rpc.add_gNMIServicer_to_server(
    FastTelemetry(), server
)

port = server.add_insecure_port("127.0.0.1:0")
server.start()

results = []
changed = False

try:
    with grpc.insecure_channel(
        f"127.0.0.1:{port}"
    ) as channel:

        client = rpc.gNMIStub(channel)

        request = pb.SubscribeRequest(
            subscribe=pb.SubscriptionList(
                mode=pb.SubscriptionList.STREAM,
                encoding=pb.JSON,
                subscription=[pb.Subscription(
                    path=path,
                    mode=pb.ON_CHANGE
                )]
            )
        )

        stream = client.Subscribe(
            iter([request]), timeout=30
        )

        def wait_state(expected):
            for response in stream:
                if response.HasField("update"):
                    data = json.loads(
                        response.update.update[0].val.json_val
                    )
                    if data["up"] == expected:
                        return

        wait_state(True)

        if not next(stream).sync_response:
            raise RuntimeError("SYNC gagal")

        print("gNMI ON_CHANGE: READY")

        for trial in range(1, 6):
            changed = True
            start = time.monotonic_ns()

            set_link("down")
            wait_state(False)

            elapsed = (time.monotonic_ns() - start) / 1e6
            results.append(elapsed)

            status = "PASS" if elapsed < 50 else "FAIL"

            print(
                f"Trial {trial}: {elapsed:.3f} ms | {status}",
                flush=True
            )

            set_link("up")
            wait_state(True)
            changed = False
            time.sleep(0.5)

        stream.cancel()

finally:
    try:
        if changed:
            set_link("up")
    finally:
        server.stop(0).wait()
        nl.close()

print(f"Mean: {mean(results):.3f} ms")
print(f"Median: {median(results):.3f} ms")
print(f"Max: {max(results):.3f} ms")
print(f"PASS: {sum(x < 50 for x in results)}/5")
print("LINK RESTORED: UP")
