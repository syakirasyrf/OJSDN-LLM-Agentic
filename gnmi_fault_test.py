import json
import time
import grpc
import subprocess

from pathlib import Path
from concurrent import futures
from gnmi_stream import StreamingAdapter, pb, rpc

ROUTER = "clab-ojan-fabric-leaf1"

def set_link(state):
    subprocess.run(
        ["docker", "exec", ROUTER,
         "ip", "link", "set", "eth1", state],
        check=True,
        timeout=15
    )

def healthy(data):
    return all(
        data[r]["established_peers"] == 2
        and data[r]["total_peers"] == 2
        and data[r]["eth1"] == "up"
        and data[r]["eth2"] == "up"
        for r in ("spine1", "spine2", "leaf1", "leaf2")
    )

server = grpc.server(
    futures.ThreadPoolExecutor(max_workers=4)
)

rpc.add_gNMIServicer_to_server(
    StreamingAdapter(), server
)

port = server.add_insecure_port("127.0.0.1:0")
server.start()

print("=== gNMI FAULT DETECTION TEST ===", flush=True)

phase = "NORMAL"
changed = False
success = False
started = time.monotonic()

try:
    with grpc.insecure_channel(
        f"127.0.0.1:{port}"
    ) as channel:

        client = rpc.gNMIStub(channel)

        request = pb.SubscribeRequest(
            subscribe=pb.SubscriptionList(
                mode=pb.SubscriptionList.STREAM,
                encoding=pb.JSON,
                subscription=[
                    pb.Subscription(
                        path=pb.Path(elem=[
                            pb.PathElem(name="telemetry"),
                            pb.PathElem(name="bgp")
                        ]),
                        mode=pb.SAMPLE,
                        sample_interval=5000000000
                    )
                ]
            )
        )

        stream = client.Subscribe(
            iter([request]), timeout=180
        )

        try:
            for response in stream:

                if not response.HasField("update"):
                    continue

                data = json.loads(
                    response.update.update[0].val.json_val
                )

                print(f"\nFASE: {phase}", flush=True)

                for router, state in data.items():
                    print(
                        f"{router}: "
                        f"BGP {state['established_peers']}/"
                        f"{state['total_peers']}, "
                        f"eth1={state['eth1']}"
                    )

                with Path("telemetry_fault.jsonl").open("a") as f:
                    f.write(json.dumps({
                        "timestamp": time.time(),
                        "phase": phase,
                        "routers": data
                    }) + "\n")

                if phase == "NORMAL":
                    if not healthy(data):
                        raise RuntimeError(
                            "Kondisi awal tidak normal"
                        )

                    print("BASELINE: PASS")
                    print("Memutus link Leaf1 - Spine1")

                    changed = True
                    set_link("down")
                    phase = "GANGGUAN"
                    started = time.monotonic()

                elif phase == "GANGGUAN":
                    if (
                        data["leaf1"]["eth1"] == "down"
                        and data["leaf1"]["established_peers"] < 2
                        and data["spine1"]["established_peers"] < 2
                    ):
                        print("FAULT DETECTED: PASS")
                        print("Memulihkan link...")

                        set_link("up")
                        phase = "PEMULIHAN"
                        started = time.monotonic()

                elif phase == "PEMULIHAN":
                    if healthy(data):
                        print("RECOVERY: PASS")
                        success = True
                        break

                if time.monotonic() - started > 70:
                    raise RuntimeError(
                        "Batas waktu fase terlampaui"
                    )

        finally:
            stream.cancel()

finally:
    try:
        if changed:
            set_link("up")
    finally:
        server.stop(0).wait()

if not success:
    raise SystemExit("TEST: FAIL")

print("\n=== gNMI FAULT TEST: PASS ===")
print("Data tersimpan: telemetry_fault.jsonl")
