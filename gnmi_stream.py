import json
import time
import grpc

from pathlib import Path
from datetime import datetime
from concurrent import futures
from gnmi_adapter import (
    TelemetryAdapter, collect, ROUTERS, pb, rpc
)

class StreamingAdapter(TelemetryAdapter):

    def Subscribe(self, request_iterator, context):

        request = next(request_iterator, None)

        if request is None or not request.HasField("subscribe"):
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Subscription required"
            )

        sub = request.subscribe

        if (
            sub.mode != pb.SubscriptionList.STREAM
            or sub.encoding != pb.JSON
            or len(sub.subscription) != 1
        ):
            context.abort(
                grpc.StatusCode.UNIMPLEMENTED,
                "Only STREAM JSON supported"
            )

        item = sub.subscription[0]

        names = (
            [e.name for e in sub.prefix.elem]
            + [e.name for e in item.path.elem]
        )

        if (
            names != ["telemetry", "bgp"]
            or item.mode != pb.SAMPLE
            or item.sample_interval != 5000000000
            or sub.updates_only
        ):
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Unsupported subscription"
            )

        interval = item.sample_interval / 1e9
        first = True

        while context.is_active():

            started = time.monotonic()

            try:
                data = collect()
            except Exception as error:
                context.abort(
                    grpc.StatusCode.UNAVAILABLE,
                    str(error)
                )

            yield pb.SubscribeResponse(
                update=pb.Notification(
                    timestamp=time.time_ns(),
                    prefix=sub.prefix,
                    update=[
                        pb.Update(
                            path=item.path,
                            val=pb.TypedValue(
                                json_val=json.dumps(data).encode()
                            )
                        )
                    ]
                )
            )

            if first:
                yield pb.SubscribeResponse(
                    sync_response=True
                )
                first = False

            time.sleep(
                max(0, interval -
                    (time.monotonic() - started))
            )

def main():
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=4)
    )

    rpc.add_gNMIServicer_to_server(
        StreamingAdapter(), server
    )

    port = server.add_insecure_port("127.0.0.1:0")

    if not port:
        raise RuntimeError("Server gagal aktif")

    server.start()

    print("=== gNMI STREAMING TELEMETRY ===", flush=True)
    print("SERVER: AKTIF", flush=True)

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
                iter([request]), timeout=150
            )

            count = 0
            synced = False

            try:
                for response in stream:

                    if response.sync_response:
                        print("SYNC RESPONSE: PASS")
                        synced = True
                        continue

                    if not response.HasField("update"):
                        continue

                    data = json.loads(
                        response.update.update[0].val.json_val
                    )

                    if set(data) != set(ROUTERS):
                        raise ValueError("Data tidak lengkap")

                    count += 1

                    print(f"\nSAMPEL {count}/3")

                    for router, state in data.items():
                        print(
                            f"{router}: BGP "
                            f"{state['established_peers']}/"
                            f"{state['total_peers']}, "
                            f"eth1={state['eth1']}, "
                            f"eth2={state['eth2']}"
                        )

                    record = {
                        "timestamp": datetime.now().isoformat(),
                        "routers": data
                    }

                    with Path("telemetry_stream.jsonl").open("a") as f:
                        f.write(json.dumps(record) + "\n")

                    if count >= 3:
                        break

            finally:
                stream.cancel()

            if count != 3 or not synced:
                raise RuntimeError("Streaming belum berhasil")

            print("\ngNMI SUBSCRIBE: PASS")
            print("Data tersimpan: telemetry_stream.jsonl")

    finally:
        server.stop(0).wait()

if __name__ == "__main__":
    main()
