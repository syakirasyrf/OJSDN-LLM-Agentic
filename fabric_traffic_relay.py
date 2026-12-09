import os
import socket
import asyncio
import subprocess

pid = subprocess.check_output(
    ["docker", "inspect", "-f", "{{.State.Pid}}",
     "clab-ojan-fabric-client1"],
    text=True
).strip()

host_ns = os.open("/proc/self/ns/net", os.O_RDONLY)
client_ns = os.open(f"/proc/{pid}/ns/net", os.O_RDONLY)

async def forward(reader, writer):
    while True:
        data = await reader.read(262144)
        if not data:
            writer.write_eof()
            return
        writer.write(data)
        await writer.drain()

async def relay(reader, writer):
    upstream = None
    sock = None
    try:
        os.setns(client_ns, 0)
        try:
            sock = socket.socket()
            sock.setblocking(False)
            sock.bind(("192.168.10.10", 0))
        finally:
            os.setns(host_ns, 0)

        await asyncio.get_running_loop().sock_connect(
            sock, ("192.168.20.10", 5201)
        )

        remote, upstream = await asyncio.open_connection(sock=sock)

        print("TRAFFIC VIA FABRIC: CONNECTED", flush=True)

        await asyncio.gather(
            forward(reader, upstream),
            forward(remote, writer)
        )
    finally:
        writer.close()
        if upstream:
            upstream.close()
        elif sock:
            sock.close()

async def main():
    server = await asyncio.start_server(
        relay, "172.28.79.181", 5201
    )
    print("FABRIC TCP RELAY: ACTIVE", flush=True)
    print("Client1 -> BGP Fabric -> Client2", flush=True)

    async with server:
        await server.serve_forever()

asyncio.run(main())
