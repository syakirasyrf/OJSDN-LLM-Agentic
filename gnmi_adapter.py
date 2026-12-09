import json
import time
import subprocess
import grpc

from concurrent import futures
from pathlib import Path
from pygnmi.spec.v080 import gnmi_pb2 as pb
from pygnmi.spec.v080 import gnmi_pb2_grpc as rpc

ROUTERS = ["spine1", "spine2", "leaf1", "leaf2"]

def run(router, *args):
    return subprocess.check_output(
        ["docker", "exec",
         "clab-ojan-fabric-" + router, *args],
        text=True,
        timeout=10
    ).strip()

def collect():
    result = {}

    for router in ROUTERS:
        data = json.loads(
            run(router, "vtysh", "-c",
                "show bgp summary json")
        )

        peers = data["ipv4Unicast"]["peers"]

        result[router] = {
            "total_peers": len(peers),
            "established_peers": sum(
                p.get("state") == "Established"
                for p in peers.values()
            ),
            "eth1": run(
                router, "cat",
                "/sys/class/net/eth1/operstate"
            ),
            "eth2": run(
                router, "cat",
                "/sys/class/net/eth2/operstate"
            )
        }

    return result

class TelemetryAdapter(rpc.gNMIServicer):

    def Capabilities(self, request, context):
        return pb.CapabilityResponse(
            gNMI_version="0.8.0",
            supported_encodings=[pb.JSON]
        )

    def Get(self, request, context):

        expected = ["telemetry", "bgp"]

        if (
            len(request.path) != 1
            or [e.name for e in request.prefix.elem]
            + [e.name for e in request.path[0].elem]
            != expected
        ):
            context.abort(
                grpc.StatusCode.NOT_FOUND,
                "Unsupported path"
            )

        if request.encoding != pb.JSON:
            context.abort(
                grpc.StatusCode.UNIMPLEMENTED,
                "Only JSON encoding supported"
            )

        try:
            data = collect()
        except Exception as error:
            context.abort(
                grpc.StatusCode.UNAVAILABLE,
                str(error)
            )

        return pb.GetResponse(
            notification=[
                pb.Notification(
                    timestamp=time.time_ns(),
                    prefix=request.prefix,
                    update=[
                        pb.Update(
                            path=request.path[0],
                            val=pb.TypedValue(
                                json_val=json.dumps(data).encode()
                            )
                        )
                    ]
                )
            ]
        )

def main():
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=4)
    )

    rpc.add_gNMIServicer_to_server(
        TelemetryAdapter(), server
    )

    port = server.add_insecure_port("127.0.0.1:0")

    if not port:
        raise RuntimeError("Server gagal membuka port")

    server.start()

    print("=== gNMI TELEMETRY ADAPTER ===", flush=True)
    print("SERVER: AKTIF", flush=True)

    try:
        with grpc.insecure_channel(
            f"127.0.0.1:{port}"
        ) as channel:

            grpc.channel_ready_future(
                channel
            ).result(timeout=10)

            client = rpc.gNMIStub(channel)

            client.Capabilities(
                pb.CapabilityRequest(), timeout=10
            )

            path = pb.Path(elem=[
                pb.PathElem(name="telemetry"),
                pb.PathElem(name="bgp")
            ])

            response = client.Get(
                pb.GetRequest(
                    path=[path],
                    encoding=pb.JSON,
                    type=pb.GetRequest.STATE
                ),
                timeout=150
            )

            data = json.loads(
                response.notification[0]
                .update[0].val.json_val
            )

            if set(data) != set(ROUTERS):
                raise ValueError("Data router tidak lengkap")

            print("gNMI GET: PASS")

            for router, state in data.items():
                print(
                    f"{router}: BGP "
                    f"{state['established_peers']}/"
                    f"{state['total_peers']}, "
                    f"eth1={state['eth1']}, "
                    f"eth2={state['eth2']}"
                )

            Path("telemetry_gnmi.json").write_text(
                json.dumps(data, indent=2)
            )

            print("\nLIVE TELEMETRY: PASS")
            print("Data tersimpan: telemetry_gnmi.json")

    finally:
        server.stop(0).wait()

if __name__ == "__main__":
    main()
