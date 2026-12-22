"""Expand a matching IoT DevKit 3.5 image into a new compressed copy on Linux."""

import argparse
import gzip
import hashlib
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

if __package__:
    from . import check_image as layout
else:
    import check_image as layout

START, OLD, END = layout.START, layout.OLD, layout.END
SIZE = (END - START) * layout.SECTOR
require = layout.require


def digest(file):
    h = hashlib.sha256()
    for chunk in iter(lambda: file.read(4 << 20), b""):
        h.update(chunk)
    return h.hexdigest()


def run(tool, *args):
    print(tool, *args, flush=True)
    r = subprocess.run(
        ["/sbin/" + tool, *map(str, args)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    print(r.stdout.decode(errors="replace")[-1800:], flush=True)
    require(
        r.returncode == 0 or (tool == "e2fsck" and "-p" in args and r.returncode == 1),
        "Check failed: " + tool,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="Uncompressed factory image or full original backup")
    parser.add_argument("--output-dir", type=Path, help="Existing directory, defaults to the input folder")
    parser.add_argument("--backup-sha256", help="Previously verified digest, required for a full card backup")
    args = parser.parse_args()
    os.environ["LC_ALL"] = "C"
    src = args.image
    layout.regular(src)
    factory = src.stat().st_size == layout.FACTORY_SIZE
    require(
        factory or src.stat().st_size == layout.CARD * 512, "Wrong input size"
    )
    require(factory or args.backup_sha256, "Provide --backup-sha256 for a full card backup")
    expected = layout.FACTORY_SHA if factory else args.backup_sha256.lower()
    require(os.name == "posix" and Path("/sbin/resize2fs").is_file()
            and Path("/sbin/e2fsck").is_file(), "Use Linux with e2fsprogs installed")
    name = ("Factory" if factory else "FromBackup") + "-Galileo-G2-30447MiB.img.gz"
    folder = args.output_dir or src.parent
    require(folder.is_dir(), "The output directory must exist")
    out = folder / name
    partial = folder / (name + ".partial")
    checksum = folder / (name + ".sha256")
    require(
        not any(p.exists() or p.is_symlink() for p in (out, partial, checksum)),
        "Output exists. Keep it or choose a new work directory.",
    )
    with src.open("rb") as f, tempfile.TemporaryDirectory(prefix="galileo-") as tmp:
        original = digest(f)
        require(original == expected, "Source SHA256 mismatch")
        print("Source SHA256", original, flush=True)
        f.seek(0)
        prefix = bytearray(f.read(START * 512))
        require(layout.check_prefix(prefix) == OLD, "Image was already expanded")
        fs = Path(tmp) / "root.ext3"
        with fs.open("xb") as dst:
            for i in range(OLD // 2048):
                chunk = f.read(1048576)
                require(len(chunk) == 1048576, "Short input")
                dst.write(chunk)
        with fs.open("rb") as r:
            r.seek(1024)
            sb = r.read(1024)
        layout.check_ext(sb, OLD)
        run("e2fsck", "-f", "-p", fs)
        run("resize2fs", fs, SIZE // 4096)
        run("e2fsck", "-f", "-n", fs)
        require(fs.stat().st_size == SIZE, "Incorrect expanded size")
        with fs.open("rb") as r:
            r.seek(1024)
            sb2 = r.read(1024)
        require(
            sb[104:120] == sb2[104:120]
            and struct.unpack_from("<I", sb2, 4)[0] * 4096 == SIZE,
            "UUID/length changed unexpectedly",
        )
        struct.pack_into("<I", prefix, 474, END - START)
        prefix[467:470] = b"\xfe\xff\xff"
        print(
            "Root size MiB", SIZE // 1048576, "total image MiB", END // 2048, flush=True
        )
        h = hashlib.sha256()
        stage = Path(tmp) / name
        with (
            stage.open("xb") as target,
            gzip.GzipFile(
                filename=name[:-3], fileobj=target, mode="wb", compresslevel=1, mtime=0
            ) as gz,
            fs.open("rb") as r,
        ):
            gz.write(prefix)
            h.update(prefix)
            for data in iter(lambda: r.read(4 << 20), b""):
                gz.write(data)
                h.update(data)
        print("Verifying compressed stream", flush=True)
        with gzip.open(stage, "rb") as stream:
            require(
                digest(stream) == h.hexdigest() and stream.tell() == END * 512,
                "Full image verification failed",
            )
        with stage.open("rb") as file:
            compressed = digest(file)
        with stage.open("rb") as inp, partial.open("xb") as dest:
            shutil.copyfileobj(inp, dest, 4 << 20)
        with partial.open("rb") as file:
            require(digest(file) == compressed, "Copy verification failed")
        # Hard link publishes the verified copy without replacing another file.
        os.link(partial, out)
        partial.unlink()
        with checksum.open("x", encoding="ascii") as record:
            record.write(compressed + "  " + name + "\n")
        print(
            "Expanded SHA256",
            h.hexdigest(),
            "\nCompressed SHA256",
            compressed,
            "\nPASS",
            out,
            flush=True,
        )


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(f"Expansion failed: {error}") from error
