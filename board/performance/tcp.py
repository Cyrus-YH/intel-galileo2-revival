"""One-shot, IPv4-only test. tools/remote.py sends this file over verified SSH."""

import os
import socket
from pathlib import Path

COUNT = 32 << 20
BLOCK = 65536


def exchange(connection, count=COUNT):
    """Consume and send exactly count bytes, tolerating short TCP reads."""
    connection.settimeout(10)
    chunk = bytearray(BLOCK)
    remaining = count
    while remaining:
        size = connection.recv_into(chunk, min(remaining, BLOCK))
        if not size:
            raise ConnectionError("Early EOF during receive test")
        remaining -= size
    connection.sendall(b"K")
    if connection.recv(1) != b"K":
        raise ConnectionError("Missing send-test acknowledgement")
    remaining = count
    while remaining:
        size = min(remaining, BLOCK)
        connection.sendall(memoryview(chunk)[:size])
        remaining -= size


def main():
    client, _, local, _ = os.environ["SSH_CONNECTION"].split()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.settimeout(15)
        server.bind((local, 0))
        server.listen(1)
        print(server.getsockname()[1], flush=True)
        connection, address = server.accept()
        with connection:
            if address[0] != client:
                raise PermissionError("TCP peer differs from SSH client")
            exchange(connection)
    sensor = Path("/sys/class/thermal/thermal_zone0/temp")
    print("end C", int(sensor.read_text()) / 1000)


if __name__ == "__main__":
    main()
