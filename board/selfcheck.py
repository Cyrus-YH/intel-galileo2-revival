"""Short CPU, memory, RTC and optional 4 MiB filesystem checks on the board."""

import argparse
import hashlib
import math
import os
import tempfile
import time
from pathlib import Path

TEMP = Path("/sys/class/thermal/thermal_zone0/temp")
RTC = Path("/sys/class/rtc/rtc0/time")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def temperature():
    value = int(TEMP.read_text()) / 1000
    check(0 < value < 65, "Unexpected temperature or thermal stop")
    return value


def test_memory():
    data = bytearray(16 * 1024 * 1024)
    for value in (0x55, 0xAA):
        chunk = bytes([value]) * 65536
        for pos in range(0, len(data), len(chunk)):
            data[pos:pos + len(chunk)] = chunk
        for pos in range(0, len(data), len(chunk)):
            check(data[pos:pos + len(chunk)] == chunk, "RAM mismatch")
    print("PASS RAM 16 MiB 55/AA")


def test_storage(directory):
    digest = hashlib.sha256()
    with tempfile.TemporaryFile(dir=directory) as stream:
        for k in range(32):
            block = hashlib.sha256(bytes([k])).digest() * 4096
            digest.update(block)
            check(stream.write(block) == len(block), "Short write")
        stream.flush()
        os.fsync(stream.fileno())
        if hasattr(os, "posix_fadvise"):
            os.posix_fadvise(stream.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        stream.seek(0)
        result = hashlib.file_digest(stream, "sha256")
        check(result.digest() == digest.digest(), "Readback mismatch")
        print("PASS SD 4MiB fsync SHA256", result.hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--storage-dir", type=Path, help="Write a temporary file in this directory")
    args = parser.parse_args()
    print("TEMP before", temperature())
    check(math.factorial(20) == 2432902008176640000, "Integer mismatch")
    check(abs(math.sqrt(2.0) ** 2 - 2) < 1e-12, "Float mismatch")
    check(hashlib.sha256(b"abc").hexdigest() ==
          "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
          "SHA-256 mismatch")
    print("PASS integer float SHA256")
    test_memory()
    temperature()
    if args.storage_dir:
        test_storage(args.storage_dir)
    print("RTC", RTC.read_text().strip())
    start = time.monotonic()
    time.sleep(2)
    print("RTC", RTC.read_text().strip(), "monotonic", time.monotonic() - start)
    print("TEMP after", temperature())


if __name__ == "__main__":
    main()
