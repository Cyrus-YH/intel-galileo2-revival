"""Galileo Python throughput tests. Storage I/O requires an explicit directory."""

import argparse
import hashlib
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

TEMP = Path("/sys/class/thermal/thermal_zone0/temp")
SECTORS = Path("/sys/block/mmcblk0/stat")
MIB = 1024 * 1024


def temperature():
    value = int(TEMP.read_text()) / 1000
    if not 0 < value < 65:
        raise RuntimeError("Unexpected sensor reading or thermal stop")
    return value


def benchmark(label, function):
    rates = []
    for _ in range(3):
        start = time.monotonic()
        count = 0
        while time.monotonic() - start < 1:
            count += function()
        rates.append(round(count / (time.monotonic() - start), 3))
        temperature()
    print(label, rates, "median", statistics.median(rates), "C", temperature())


def integer_loop():
    total = 0
    for i in range(50000):
        total += i
    if total != 1249975000:
        raise ArithmeticError("Unexpected loop sum")
    return 50000


def storage(directory, block):
    """Use a private temporary file, never a raw disk or a caller-provided filename."""
    if not directory.is_dir():
        raise ValueError("The storage target must be a writable directory")
    with tempfile.TemporaryFile(dir=directory, buffering=0) as stream:
        start = time.monotonic()
        for _ in range(4):
            if stream.write(block) != len(block):
                raise OSError("Short write")
        os.fsync(stream.fileno())
        rate = 32 / (time.monotonic() - start)
        print("SD write fsync MiB/s", rate, "C", temperature())
        os.posix_fadvise(stream.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        stream.seek(0)
        sectors = int(SECTORS.read_text().split()[2])
        start = time.monotonic()
        for _ in range(4):
            if stream.readinto(block) != len(block):
                raise OSError("Short read")
        elapsed = time.monotonic() - start
        difference = int(SECTORS.read_text().split()[2]) - sectors
        print("SD read MiB/s", 32 / elapsed, "device read MiB", difference / 2048,
              "C", temperature())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--storage-dir", type=Path, help="Enable the 32 MiB write/read test here")
    args = parser.parse_args()
    print(sys.version, "start C", temperature())
    benchmark("Python sum iterations/s", integer_loop)
    block = bytearray(b"x") * (8 * MIB)
    other = bytearray(len(block))

    def copy():
        other[:] = block
        return 8

    def sha():
        hashlib.sha256(block).digest()
        return 8

    benchmark("copy MiB/s", copy)
    if block != other:
        raise RuntimeError("Copy mismatch")
    del other
    benchmark("SHA256 MiB/s", sha)
    if args.storage_dir:
        storage(args.storage_dir, block)
    print("done")


if __name__ == "__main__":
    main()
