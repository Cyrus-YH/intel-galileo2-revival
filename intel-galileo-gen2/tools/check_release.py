"""Check the Git index or a source ZIP for files that should stay on the workstation."""

import argparse
import io
import ipaddress
import re
import stat
import subprocess
import zipfile
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 5 * 1024 * 1024
PRIVATE_DIRS = {
    ".local", ".git", ".ssh", ".arduino-data", ".venv", "ziglang", "build", "dist",
    "__pycache__", "results", ".zig-cache",
}
BANNED = re.compile(
    r"(?i)(^\.env(?:\.|$)|known[-_]hosts|^id_(rsa|ed25519)|^card-backup|^expanded-used|"
    r"\.(img|iso|raw|direct|ext[234]|vhdx?|vmdk|zip|7z|whl|gz|tgz|tar|xz|bz2|sha256|log|part|partial|"
    r"bak|fcbak|fcstd\d+|pyc|bin|o|elf|exe|hex|dll|so|a|key|pem|ppk|pfx|p12)(\.|$))"
)
PATTERNS = {
    "local Windows path": r"(?i)(?<!\w)[a-z]:[\\/](?:users|program files|documents|windows)[\\/]",
    "private network address": (
        r"(?<![\d.])(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])|169\.254)"
        r"\.\d{1,3}\.\d{1,3}(?!\d|\.\d|/\d)"
    ),
    "hardware address": r"(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b",
    "key block": r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----",
    "SSH identity": r"\b(?:ssh-rsa|ssh-ed25519|ecdsa-sha2-\S+)\s+AAAA[A-Za-z0-9+/]{20,}",
    "token": r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[A-Z0-9]{16})\b",
    "literal credential": (
        r"""(?im)^\s*\$?(?:password|passwd|token|secret|api_key)\s*[:=]\s*['"][^'"\n]+['"]"""
    ),
    "authenticated URL": r"(?i)https?://[^/\s:]+:[^/\s]+@",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_text(name, text):
    for issue, pattern in PATTERNS.items():
        for match in re.finditer(pattern, text):
            if issue == "private network address":
                # FreeCAD face identifiers can look like dotted decimal addresses.
                try:
                    ipaddress.IPv4Address(match.group())
                except ipaddress.AddressValueError:
                    continue
            # Do not copy a possible secret to the console or test logs.
            raise ValueError(f"{name}: possible {issue}")


def check_member(name, data):
    path = PurePosixPath(name)
    require(not path.is_absolute() and ".." not in path.parts and "\\" not in name,
            f"Unsafe archive path: {name}")
    require(not (set(part.lower() for part in path.parts) & PRIVATE_DIRS),
            f"Local output directory: {name}")
    require(not BANNED.search(path.name), f"Private or generated file: {name}")
    require(len(data) <= LIMIT, f"Review unusually large file: {name}")
    suffix = path.suffix.lower()
    if suffix == ".fcstd":
        require(name.startswith("enclosure/cad/"), f"Unexpected FreeCAD location: {name}")
        with zipfile.ZipFile(io.BytesIO(data)) as model:
            require(sum(entry.file_size for entry in model.infolist()) <= 32 * LIMIT,
                    f"Unexpected model size: {name}")
            doc = model.read("Document.xml").decode("utf-8")
            element = ElementTree.fromstring(doc)
            for prop in element.findall("./Properties/Property"):
                if prop.get("name") in {"Company", "CreatedBy", "LastModifiedBy"}:
                    field = prop.find("String")
                    require(field is None or not field.get("value"), f"{name}: personal metadata")
            for entry in model.infolist():
                if entry.filename.endswith((".xml", ".txt")):
                    check_text(name, model.read(entry).decode("utf-8"))
    elif suffix == ".stl":
        require(name.startswith("enclosure/print/") and len(data) >= 84 and
                len(data) == 84 + 50 * int.from_bytes(data[80:84], "little"),
                f"Unexpected mesh: {name}")
        check_text(name, data[:80].decode("latin1"))
    elif suffix == ".png":
        require(data.startswith(b"\x89PNG\r\n\x1a\n"), f"Invalid PNG: {name}")
        offset = 8
        while offset < len(data):
            length = int.from_bytes(data[offset:offset + 4], "big")
            kind = data[offset + 4:offset + 8]
            require(kind not in {b"eXIf", b"zTXt", b"iTXt"}, f"Review PNG metadata: {name}")
            if kind == b"tEXt":
                check_text(name, data[offset + 8:offset + 8 + length].decode("latin1"))
            offset += length + 12
        require(offset == len(data), f"Invalid PNG chunks: {name}")
    else:
        if suffix in {".csv", ".txt"}:
            require(name.startswith("samples/"), f"Review raw capture: {name}")
        require(b"\x00" not in data, f"Unrecognized binary file: {name}")
        check_text(name, data.decode("utf-8-sig"))


def git_bytes(*args, data=None):
    return subprocess.run(["git", *args], cwd=ROOT, input=data, stdout=subprocess.PIPE,
                          check=True).stdout


def scan_index():
    entries = []
    for record in git_bytes("ls-files", "--stage", "-z").split(b"\0"):
        if not record:
            continue
        meta, path = record.split(b"\t", 1)
        mode, oid, stage = meta.split()
        require(mode in (b"100644", b"100755") and stage == b"0", f"Not a regular file: {path!r}")
        entries.append((path.decode("utf-8"), oid))
    require(entries, "No indexed files. Stage the release files before checking.")
    batch = b"".join(oid + b"\n" for _, oid in entries)
    sizes = git_bytes("cat-file", "--batch-check=%(objectsize)", data=batch).splitlines()
    require(len(sizes) == len(entries), "Incomplete Git index")
    for (name, _), size in zip(entries, sizes):
        require(int(size) <= LIMIT, f"Review unusually large file: {name}")
    stream = io.BytesIO(git_bytes("cat-file", "--batch", data=batch))
    for name, oid in entries:
        actual, kind, size = stream.readline().split()
        require(actual == oid and kind == b"blob", "Unexpected index object")
        check_member(name, stream.read(int(size)))
        require(stream.read(1) == b"\n", "Incomplete Git response")
    return len(entries)


def scan_zip(path):
    with zipfile.ZipFile(path) as archive:
        entries = [info for info in archive.infolist() if not info.is_dir()]
        require(entries, "Empty archive")
        roots = {info.filename.partition("/")[0] for info in entries}
        prefix = len(roots) == 1 and "/" in entries[0].filename
        names = set()
        for info in entries:
            require(not stat.S_ISLNK(info.external_attr >> 16), "Archive contains a symlink")
            require(info.file_size <= LIMIT, f"Review unusually large file: {info.filename}")
            full = PurePosixPath(info.filename)
            require(not full.is_absolute() and ".." not in full.parts and ":" not in info.filename
                    and "\\" not in info.filename, f"Unsafe archive path: {info.filename}")
            name = info.filename.partition("/")[2] if prefix else info.filename
            require(name.casefold() not in names, f"Duplicate archive path: {name}")
            names.add(name.casefold())
            check_member(name, archive.read(info))
        require("readme.md" in names, "README.md missing")
        return len(entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, help="Check a source ZIP instead of the Git index")
    args = parser.parse_args()
    count = scan_zip(args.zip) if args.zip else scan_index()
    print(f"PASS {count} files checked for local paths, credentials and generated artifacts.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Release check failed: {error}") from error
