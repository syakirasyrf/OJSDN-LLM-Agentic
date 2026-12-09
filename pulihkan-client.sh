#!/bin/bash
set -e

for n in 1 2; do
    if [ "$n" = 1 ]; then
        ip="192.168.10.10/24"
        tujuan="192.168.20.0/24"
        gateway="192.168.10.1"
    else
        ip="192.168.20.10/24"
        tujuan="192.168.10.0/24"
        gateway="192.168.20.1"
    fi

    client="clab-ojan-fabric-client$n"

    sudo docker exec "$client" ip link set eth1 up
    sudo docker exec "$client" sh -c \
      "ip addr show dev eth1 | grep -Fq 'inet $ip' || ip addr add $ip dev eth1"
    sudo docker exec "$client" ip route replace "$tujuan" via "$gateway" dev eth1
done

sudo python3 verify.py
