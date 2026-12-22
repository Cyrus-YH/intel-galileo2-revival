"""Connect to one trusted Galileo using OpenSSH. The default action never runs a benchmark."""

import argparse
import ipaddress
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "board/performance"
RESULTS = ROOT / ".local/results"
KEYS = ROOT / ".local/known_hosts"
NETWORKS = tuple(map(ipaddress.IPv4Network, ("10.0.0.0/8", "172.16.0.0/12",
                                            "192.168.0.0/16", "169.254.0.0/16")))
COMPILE = """set -eu
d=$(mktemp -d)
trap 'rm -f "$d/bench"; rmdir "$d"' EXIT
gcc -std=gnu99 -O2 -march=i586 -x c - -o "$d/bench" -lrt
"$d/bench"
"""
PYTHON = """if [ -x "$HOME/py312/bin/python3" ]; then
  exec "$HOME/py312/bin/python3" -u -
else
  exec python3 -u -
fi"""


def ssh_command(address, user, interactive=False):
    ip = ipaddress.IPv4Address(address)
    if not any(ip in net for net in NETWORKS):
        raise ValueError("Enter the private IPv4 address shown on the board")
    if not re.fullmatch("[a-z_][a-z0-9_-]{0,30}", user):
        raise ValueError("Invalid board account name")
    return [
        "ssh", "-F", "none", "-o", "HostKeyAlias=galileo-gen2",
        "-o", "UserKnownHostsFile=.local/known_hosts", "-o", "GlobalKnownHostsFile=none",
        "-o", "StrictHostKeyChecking=yes", "-o", "HostKeyAlgorithms=ssh-ed25519",
        "-o", "UpdateHostKeys=no", "-o", "ForwardAgent=no", "-o", "ConnectTimeout=8",
        "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3",
        "-t" if interactive else "-T", f"{user}@{ip}",
    ]


def c_source(name):
    if name not in ("cpu", "fan"):
        raise ValueError("Unknown benchmark")
    header = (SOURCES / "common.h").read_text(encoding="ascii")
    source = (SOURCES / f"{name}.c").read_text(encoding="ascii")
    if source.count('#include "common.h"') != 1:
        raise ValueError("Missing common benchmark include")
    return source.replace('#include "common.h"', header).encode("ascii")


def transfer(connection, count=32 << 20):
    """Report throughput from the PC perspective. Send only synthetic bytes."""
    data = b"x" * 65536
    remaining = count
    start = time.perf_counter()
    while remaining:
        size = min(remaining, len(data))
        connection.sendall(data[:size])
        remaining -= size
    if connection.recv(1) != b"K":
        raise ConnectionError("Missing receive-test acknowledgement")
    upload = count * 8e-6 / (time.perf_counter() - start)
    remaining = count
    start = time.perf_counter()
    connection.sendall(b"K")
    while remaining:
        chunk = connection.recv(min(remaining, len(data)))
        if not chunk:
            raise ConnectionError("Early EOF during send test")
        remaining -= len(chunk)
    download = count * 8e-6 / (time.perf_counter() - start)
    return upload, download


def run_tcp(ssh, address):
    with subprocess.Popen(ssh + [PYTHON], cwd=ROOT, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        try:
            proc.stdin.write((SOURCES / "tcp.py").read_bytes())
            proc.stdin.close()
            response = proc.stdout.readline(32).strip()
            if not response.isdigit() or not 1024 <= int(response) <= 65535:
                raise ConnectionError("No valid TCP port from board. Check SSH and board Python.")
            with socket.create_connection((address, int(response)), timeout=12) as stream:
                upload, download = transfer(stream)
            if proc.wait(timeout=20):
                raise RuntimeError("Board TCP test failed")
            print("PC to board Mbps", upload)
            print("board to PC Mbps", download)
            print(proc.stdout.read().decode("ascii").strip())
        finally:
            if proc.poll() is None:
                proc.kill()


def run_c(ssh, name):
    if name == "cpu":
        subprocess.run(ssh + [COMPILE], cwd=ROOT, input=c_source(name), timeout=120, check=True)
        return
    RESULTS.mkdir(parents=True, exist_ok=True)
    target = RESULTS / time.strftime("fan-%Y%m%d-%H%M%S.csv")
    partial = target.with_suffix(".csv.partial")
    print("Collecting 15 s idle, 900 s load and 60 s recovery in", partial, flush=True)
    if target.exists():
        raise FileExistsError(target)
    with partial.open("xb") as stream:
        subprocess.run(ssh + [COMPILE], cwd=ROOT, input=c_source(name), stdout=stream,
                       timeout=1100, check=True)
    # An interrupted capture keeps its .partial suffix.
    if __package__:
        from .results import fan_summary
    else:
        from results import fan_summary
    summary = fan_summary(partial)
    partial.rename(target)
    print(target, summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("shell", "cpu", "tcp", "fan"))
    parser.add_argument("--address", required=True, help="Board IPv4 address from the local console")
    parser.add_argument("--user", default="xuser", help="Board login, default xuser")
    args = parser.parse_args()
    ssh = ssh_command(args.address, args.user, args.action == "shell")
    if not KEYS.is_file():
        raise FileNotFoundError("Verify the board key first. See docs/linux.md for .local/known_hosts.")
    if args.action == "shell":
        return subprocess.call(ssh, cwd=ROOT)
    if args.action == "tcp":
        run_tcp(ssh, args.address)
    else:
        run_c(ssh, args.action)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        raise SystemExit(f"Galileo connection or test failed: {error}") from error
