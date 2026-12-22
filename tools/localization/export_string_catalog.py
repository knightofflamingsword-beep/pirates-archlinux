#!/usr/bin/env python3
"""One-time importer for moving legacy STBL translations into the editable UTF-8 catalogue; hashes and UTF-8 translations are preserved."""

from __future__ import annotations

import argparse
import csv
import struct
import sys
from pathlib import Path

HEADER = struct.Struct("<4s6I")
INDEX_ENTRY = struct.Struct("<II")
ENTRY_LENGTH = struct.Struct("<I")
UINT32_MAX = 0xFFFFFFFF


def source_hash(source: str) -> int:
    """Match the runtime's hash over signed UTF-8 bytes."""
    value = 0
    for byte in source.encode("utf-8"):
        value = (value * 33 + (byte if byte < 0x80 else byte - 0x100)) & UINT32_MAX
    return value


def read_string_table(data: bytes) -> dict[int, bytes]:
    if len(data) < HEADER.size:
        raise ValueError("string table is shorter than its header")
    magic, version, _language, wide, count, entry_size, index_size = HEADER.unpack_from(data)
    if magic != b"STBL" or version != 1 or wide != 0:
        raise ValueError("unsupported STBL header")
    if index_size != count * INDEX_ENTRY.size:
        raise ValueError("STBL index size does not match its entry count")

    data_offset = HEADER.size + index_size
    stride = entry_size + ENTRY_LENGTH.size
    data_bytes = len(data) - data_offset
    if data_offset > len(data) or stride == 0 or data_bytes % stride:
        raise ValueError("invalid STBL data section")
    data_count = data_bytes // stride
    if data_count > count:
        raise ValueError("STBL has more data rows than index entries")

    translations: dict[int, bytes] = {}
    seen_indexes: set[int] = set()
    for position in range(count):
        key_hash, index = INDEX_ENTRY.unpack_from(data, HEADER.size + position * INDEX_ENTRY.size)
        if index >= count:
            raise ValueError(f"STBL index {index} is outside its declared entry count")
        if index >= data_count:
            continue
        if key_hash in translations or index in seen_indexes:
            raise ValueError("STBL contains duplicate hashes or data indexes")
        seen_indexes.add(index)

        offset = data_offset + index * stride
        length, = ENTRY_LENGTH.unpack_from(data, offset)
        if length > entry_size:
            raise ValueError(f"STBL entry {index} exceeds its fixed entry width")
        translations[key_hash] = data[offset + ENTRY_LENGTH.size:offset + ENTRY_LENGTH.size + length]

    if len(seen_indexes) != data_count:
        raise ValueError("some STBL data rows are not referenced by the index")
    return translations


def read_catalogue(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        required = {"source", "translation"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError("catalogue must contain source and translation columns")

        rows = []
        seen: dict[int, str] = {}
        for row in reader:
            source = row.get("source") or ""
            translation = row.get("translation") or ""
            if not source and not translation:
                continue
            if not source:
                raise ValueError(f"line {reader.line_num}: translation has no source text")
            if "source_encoding" in row:
                raise ValueError(f"line {reader.line_num}: source_encoding is obsolete; use UTF-8")
            key_hash = source_hash(source)
            if key_hash in seen:
                raise ValueError(
                    f"duplicate catalogue hash 0x{key_hash:08X}: {seen[key_hash]!r} and {source!r}"
                )
            seen[key_hash] = source
            rows.append({
                "hash": f"{key_hash:08X}",
                "source": source,
                "translation": translation,
            })
        return rows


def export_catalogue(table_path: Path, catalogue_path: Path, expected_count: int | None = None) -> int:
    legacy = read_string_table(table_path.read_bytes())
    curated = read_catalogue(catalogue_path)
    curated_hashes = {int(row["hash"], 16) for row in curated}

    rows = list(curated)
    for key_hash, translated_bytes in legacy.items():
        if key_hash in curated_hashes:
            continue
        rows.append({
            "hash": f"{key_hash:08X}",
            "source": "",
            "translation": translated_bytes.decode("utf-8"),
        })

    if expected_count is not None and len(rows) != expected_count:
        raise ValueError(f"expected {expected_count} unique translations, found {len(rows)}")
    if len(rows) != len({int(row["hash"], 16) for row in rows}):
        raise ValueError("merged catalogue contains duplicate hashes")

    with catalogue_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=("hash", "source", "translation"),
            delimiter="\t",
            lineterminator="\n",
            quoting=csv.QUOTE_MINIMAL,
        )
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--string-table", required=True, type=Path, help="legacy STBL file to import")
    parser.add_argument("--catalogue", required=True, type=Path, help="UTF-8 TSV catalogue to update")
    parser.add_argument("--expected-count", type=int, help="fail unless the merged row count matches this value")
    args = parser.parse_args()
    try:
        count = export_catalogue(args.string_table, args.catalogue, args.expected_count)
    except (OSError, UnicodeError, ValueError, struct.error, csv.Error) as error:
        parser.error(str(error))
    print(f"Wrote {count} UTF-8 translations to {args.catalogue}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
