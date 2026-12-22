"""Inspect a regular Galileo IoT DevKit 3.5 image without mounting or writing it."""

import argparse
import gzip
import hashlib
import struct
from pathlib import Path

SECTOR = 512
START = 106496
OLD = 3446784
CARD = 62357504
END = CARD - 2048
# The reference .direct image contains two more sectors after partition 2.
FACTORY_SIZE = (START + OLD + 2) * SECTOR
FACTORY_SHA = "333aa6d205be2f80736e02eff3525b6bf8fa65b354983e4175be46524eebde15"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def regular(path):
    require(not path.is_symlink() and path.is_file(), "Select a regular image file, no links or devices")


def check_mbr(mbr):
    require(len(mbr) == SECTOR and mbr[510:512] == b"\x55\xaa", "Invalid MBR signature")
    require(mbr[478:510] == bytes(32), "Unexpected extra partitions")
    require(struct.unpack_from("<II", mbr, 454) == (2048, 104448), "Unexpected boot partition")
    start, count = struct.unpack_from("<II", mbr, 470)
    require(start == START and count in (OLD, END - START) and mbr[466] == 0x83,
            "Unexpected root layout")
    return count


def check_prefix(prefix):
    require(len(prefix) == START * SECTOR, "Truncated boot partition")
    count = check_mbr(prefix[:SECTOR])
    offset = 2048 * SECTOR + 82
    require(prefix[offset:offset + 5] == b"FAT32", "Expected a FAT32 boot sector")
    require(prefix.find(b"root=/dev/mmcblk0p2", 2048 * SECTOR) >= 0, "Missing Galileo root argument")
    return count


def check_ext(sb, count):
    require(len(sb) == 1024 and sb[56:58] == b"\x53\xef", "No ext superblock")
    require(struct.unpack_from("<I", sb, 24)[0] == 2, "Expected 4096-byte blocks")
    require(struct.unpack_from("<I", sb, 92)[0] & 4, "Journal missing")
    require(struct.unpack_from("<I", sb, 96)[0] == 2, "Unknown features or journal recovery needed")
    blocks = struct.unpack_from("<I", sb, 4)[0]
    require(0 < blocks * 4096 <= count * SECTOR, "Filesystem exceeds partition")
    if count != OLD:
        require(blocks * 4096 == count * SECTOR, "Expanded filesystem does not fill partition")
    return blocks


def inspect(path, full=False, original=None):
    regular(path)
    compressed = path.suffix.lower() == ".gz"
    with (gzip.open(path, "rb") if compressed else path.open("rb")) as stream:
        prefix = stream.read(START * SECTOR)
        count = check_prefix(prefix)
        head = stream.read(2048)
        blocks = check_ext(head[1024:], count)
        sizes = (FACTORY_SIZE, CARD * SECTOR) if count == OLD else (END * SECTOR,)
        if not compressed:
            require(path.stat().st_size in sizes, "Wrong image length")
        if original:
            regular(original)
            require(count != OLD, "Use --original with an expanded image")
            with original.open("rb") as source:
                before = source.read(START * SECTOR)
                require(check_prefix(before) == OLD, "Expected an unexpanded original")
                require(before[:467] == prefix[:467] and before[470:474] == prefix[470:474]
                        and before[478:] == prefix[478:], "Boot area or root start changed")
                sb = source.read(2048)[1024:]
                check_ext(sb, OLD)
                require(sb[104:120] == head[1128:1144], "Root UUID changed")
        result = {"root_sectors": count, "ext_blocks": blocks}
        if full:
            digest = hashlib.sha256(prefix)
            digest.update(head)
            for chunk in iter(lambda: stream.read(4 << 20), b""):
                require(stream.tell() <= max(sizes), "Oversized image")
                digest.update(chunk)
            require(stream.tell() in sizes, "Incomplete image")
            result.update(bytes=stream.tell(), sha256=digest.hexdigest())
            if stream.tell() == FACTORY_SIZE:
                require(digest.hexdigest() == FACTORY_SHA, "Factory digest differs from the reference")
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="Whole-disk .img or .img.gz file")
    parser.add_argument("--full", action="store_true", help="Read full stream and compute raw SHA-256")
    parser.add_argument("--original", type=Path, help="Compare to an uncompressed pre-expansion image")
    args = parser.parse_args()
    result = inspect(args.image, args.full, args.original)
    print("PASS layout", " ".join(f"{key}={value}" for key, value in result.items()))
    if not args.full:
        print("Header checks only. Use --full for stream length, gzip CRC and raw SHA-256.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, ValueError) as error:
        raise SystemExit(f"Image check failed: {error}") from error
