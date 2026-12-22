#!/usr/bin/env python3
"""Unpack Sid Meier's Pirates! FPK archives (no third-party packages required).

Examples:
  python tools/fpk/unfpk.py /path/to/game/Assets
  python tools/fpk/unfpk.py /path/to/game/Assets/Pak0.FPK
  python tools/fpk/unfpk.py --list /path/to/game/Assets
"""

import argparse
import csv
import struct
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
MAX_VERSION = 2
CHUNK_SIZE = 1024 * 1024


def default_output():
    config = ROOT / "config.toml"
    relative = "unpacked"
    if config.is_file():
        with config.open("rb") as stream:
            relative = tomllib.load(stream).get("paths", {}).get("unpacked", relative)
    path = Path(relative)
    return path if path.is_absolute() else ROOT / path


@dataclass(frozen=True)
class Entry:
    name: str
    filetime: int
    size: int
    offset: int


def read_exact(stream, size, what):
    data = stream.read(size)
    if len(data) != size:
        raise ValueError(f"truncated FPK reading {what}: expected {size} bytes, got {len(data)}")
    return data


def safe_name(name):
    name = name.replace("\\", "/")
    if not name or name.startswith("/") or "\0" in name:
        raise ValueError(f"unsafe archive path: {name!r}")
    if len(name) > 1 and name[1] == ":":
        raise ValueError(f"absolute Windows path in archive: {name!r}")
    parts = tuple(p for p in name.split("/") if p not in ("", "."))
    if not parts or ".." in parts or any(any(c in p for c in "\t\r\n") for p in parts):
        raise ValueError(f"unsafe archive path: {name!r}")
    return PurePosixPath(*parts)


def read_entries(stream, archive_size):
    version, count = struct.unpack("<II", read_exact(stream, 8, "header"))
    if version > MAX_VERSION:
        raise ValueError(f"unsupported FPK version {version}; game supports up to {MAX_VERSION}")
    if count > archive_size // 24:
        raise ValueError(f"implausible FPK entry count: {count}")

    entries = []
    for i in range(count):
        name_len, = struct.unpack("<I", read_exact(stream, 4, f"entry {i} name length"))
        if not 1 <= name_len <= 1024 * 1024:
            raise ValueError(f"invalid filename length {name_len} in entry {i}")
        padded_len = (name_len + 3) & ~3
        encrypted = read_exact(stream, padded_len, f"entry {i} filename")[:name_len]
        # Match String::Decrypt: byte 1 wraps to 0xff; every other byte is decremented.
        raw_name = bytes(0xFF if b == 1 else (b - 1) & 0xFF for b in encrypted)
        try:
            name = raw_name.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"filename is not valid UTF-8: {raw_name!r}") from exc
        safe_name(name)

        # The game's AssetIndex reads FILETIME (8 bytes), size (4), and absolute offset (4).
        filetime, size, offset = struct.unpack("<QII", read_exact(stream, 16, f"entry {i} metadata"))
        if offset > archive_size or size > archive_size - offset:
            raise ValueError(f"{name!r} points outside archive (offset={offset}, size={size})")
        entries.append(Entry(name, filetime, size, offset))

    directory_end = stream.tell()
    for entry in entries:
        if entry.offset < directory_end:
            raise ValueError(f"{entry.name!r} overlaps the FPK directory")
    return entries


def extract(source, entries, output_root, archive_dir, overwrite):
    root = output_root.resolve()
    folder = archive_dir.resolve()
    if not folder.is_relative_to(root):
        raise ValueError(f"output directory escapes destination: {archive_dir}")

    for entry in entries:
        destination = archive_dir.joinpath(*safe_name(entry.name).parts)
        if not destination.resolve().is_relative_to(folder):
            raise ValueError(f"archive path escapes output directory: {entry.name!r}")
        if destination.exists() and not overwrite:
            raise FileExistsError(f"already exists: {destination} (remove it or omit --no-overwrite)")
        destination.parent.mkdir(parents=True, exist_ok=True)
        source.seek(entry.offset)
        remaining = entry.size
        with destination.open("wb") as target:
            while remaining:
                chunk = source.read(min(CHUNK_SIZE, remaining))
                if not chunk:
                    raise ValueError(f"unexpected end of archive extracting {entry.name!r}")
                target.write(chunk)
                remaining -= len(chunk)


def input_archives(inputs):
    archives = []
    for item in inputs:
        if item.is_dir():
            archives.extend(sorted((p for p in item.iterdir() if p.is_file() and p.suffix.lower() == ".fpk"),
                                   key=lambda p: p.name.casefold()))
        else:
            archives.append(item)
    if not archives:
        raise FileNotFoundError("no .FPK archives found")
    for archive in archives:
        if not archive.is_file():
            raise FileNotFoundError(f"archive not found: {archive}")
    return archives


def main(argv=None):
    parser = argparse.ArgumentParser(description="Unpack Sid Meier's Pirates! .FPK archives")
    parser.add_argument("paths", nargs="*", type=Path, help="FPK files or an Assets directory")
    parser.add_argument("-o", "--output", type=Path, default=default_output(), help="output directory")
    parser.add_argument("--list", action="store_true", help="list entries without extracting")
    parser.add_argument("--no-overwrite", action="store_true", help="do not replace existing extracted files")
    args = parser.parse_args(argv)

    try:
        archives = input_archives(args.paths or [ROOT / "Assets"])
        if not args.list:
            args.output.mkdir(parents=True, exist_ok=True)

        used_dirs = set()
        index_rows = []
        total_bytes = 0
        for archive in archives:
            print(f"{archive}:")
            with archive.open("rb") as source:
                entries = read_entries(source, archive.stat().st_size)
                if args.list:
                    for entry in entries:
                        print(f"  {entry.size:>10}  {entry.name}")
                else:
                    stem = archive.stem or "archive"
                    name = stem
                    suffix = 2
                    while name.casefold() in used_dirs:
                        name = f"{stem}_{suffix}"
                        suffix += 1
                    used_dirs.add(name.casefold())
                    archive_dir = args.output / name
                    archive_dir.mkdir(parents=True, exist_ok=True)
                    extract(source, entries, args.output, archive_dir, not args.no_overwrite)
            size = sum(entry.size for entry in entries)
            total_bytes += size
            index_rows.extend((archive.name, e.name, e.size, e.offset, e.filetime) for e in entries)
            print(f"  {len(entries):,} files, {size:,} bytes")

        if not args.list:
            with (args.output / "index.tsv").open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
                writer.writerow(("archive", "name", "size", "offset", "filetime"))
                writer.writerows(index_rows)
            print(f"\n{len(index_rows):,} files, {total_bytes:,} bytes total")
            print(f"Extracted to: {args.output}")
        return 0
    except (OSError, ValueError, struct.error) as exc:
        print(f"unfpk: error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
