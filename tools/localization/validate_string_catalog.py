#!/usr/bin/env python3
"""Validate a UTF-8 Russian translation catalogue and its source hashes."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path


PLACEHOLDER_RE = re.compile(r"@[A-Z_][A-Z0-9_]*\d*", re.IGNORECASE)


def utf8_hash_bytes(data: bytes) -> int:
    """Hash UTF-8 bytes as unsigned octets, matching Utf8::Hash in the runtime."""
    value = 0
    for byte in data:
        value = (value * 33 + byte) & 0xFFFFFFFF
    return value


def placeholders(text: str) -> Counter[str]:
    """Return runtime placeholders, case-insensitively and including repetitions."""
    return Counter(match.upper() for match in PLACEHOLDER_RE.findall(text))


def parse_hash(value: str, line: int) -> int:
    value = value.strip()
    if value.lower().startswith("0x"):
        value = value[2:]
    if not re.fullmatch(r"[0-9A-Fa-f]{1,8}", value):
        raise ValueError(f"line {line}: invalid hash {value!r}")
    return int(value, 16)


def _describe_placeholders(values: Counter[str]) -> str:
    return ", ".join(
        f"{name} (x{count})" if count > 1 else name
        for name, count in sorted(values.items())
    )


def validate_catalogue(path: Path) -> int:
    paths = [path]
    dynamic = path.with_name("strings-dynamic.tsv")
    if path.name == "strings.tsv" and dynamic.is_file():
        paths.append(dynamic)

    seen: set[tuple[str, int]] = set()
    count = 0
    for catalogue in paths:
        with catalogue.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, delimiter="\t")
            required = {"hash", "hash_algorithm", "source", "translation", "hash_offset"}
            if reader.fieldnames is None or not required.issubset(reader.fieldnames):
                raise ValueError(
                    f"{catalogue}: catalogue header must contain hash, hash_algorithm, source, translation and hash_offset columns"
                )
            hash_data_path = catalogue.with_name(f"{catalogue.stem}.hashes.bin")
            hash_data = hash_data_path.read_bytes()
            expected_offset = 0
            for row in reader:
                source = row.get("source") or ""
                translation = row.get("translation") or ""
                hash_text = row.get("hash") or ""
                if not source and not translation and not hash_text:
                    continue
                line = reader.line_num
                key_hash = parse_hash(hash_text, line)
                algorithm = (row.get("hash_algorithm") or "").strip()
                if algorithm not in {"utf8-unsigned", "legacy-signed"}:
                    raise ValueError(f"{catalogue}:{line}: unsupported hash_algorithm {algorithm!r}")
                identity = (algorithm, key_hash)
                if identity in seen:
                    raise ValueError(f"{catalogue}:{line}: duplicate hash 0x{key_hash:08X} in {algorithm} namespace")
                seen.add(identity)

                offset_text = (row.get("hash_offset") or "").strip()
                if source:
                    if algorithm != "utf8-unsigned":
                        raise ValueError(f"{catalogue}:{line}: source text must use utf8-unsigned")
                    if not offset_text.isdecimal():
                        raise ValueError(f"{catalogue}:{line}: source text has no valid hash_offset")
                    offset = int(offset_text)
                    if offset != expected_offset:
                        raise ValueError(f"{catalogue}:{line}: hash_offset is not contiguous")
                    source_bytes = source.encode("utf-8")
                    end_offset = offset + len(source_bytes)
                    if end_offset > len(hash_data):
                        raise ValueError(f"{catalogue}:{line}: source hash bytes are truncated")
                    if hash_data[offset:end_offset] != source_bytes:
                        raise ValueError(f"{catalogue}:{line}: sidecar bytes do not match UTF-8 source text")
                    expected = utf8_hash_bytes(source_bytes)
                    if expected != key_hash:
                        raise ValueError(
                            f"{catalogue}:{line}: UTF-8 source hashes to 0x{expected:08X}, "
                            f"not 0x{key_hash:08X}"
                        )
                    expected_offset = end_offset
                else:
                    if algorithm != "legacy-signed":
                        raise ValueError(
                            f"{catalogue}:{line}: source-less rows must be explicitly marked legacy-signed"
                        )
                    if offset_text:
                        raise ValueError(f"{catalogue}:{line}: hash_offset cannot be present without source text")

                if source:
                    source_placeholders = placeholders(source)
                    translated_placeholders = placeholders(translation)
                    if source_placeholders != translated_placeholders:
                        missing = source_placeholders - translated_placeholders
                        unexpected = translated_placeholders - source_placeholders
                        details = []
                        if missing:
                            details.append(f"missing: {_describe_placeholders(missing)}")
                        if unexpected:
                            details.append(f"unexpected: {_describe_placeholders(unexpected)}")
                        raise ValueError(
                            f"{catalogue}:{line}: placeholder mismatch ({'; '.join(details)})"
                        )

                for character, replacement in (("—", "-"), ("–", "-"), ("Ё", "Е"), ("ё", "е")):
                    if character in translation:
                        raise ValueError(
                            f"{catalogue}:{line}: {character!r} is missing from the Russian bitmap font; use {replacement!r} instead"
                        )
                count += 1
            if expected_offset != len(hash_data):
                raise ValueError(f"{catalogue}: unreferenced bytes remain in {hash_data_path.name}")
    return count


def validate_runtime_text_ini(catalogue_path: Path, runtime_path: Path) -> int:
    """Ensure the checked-in runtime text.ini matches every text.ini catalogue translation."""
    expected: dict[str, str] = {}
    with catalogue_path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        required = {"resource", "key", "translation"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError(f"{catalogue_path}: missing resource, key or translation column")
        for row in reader:
            if row.get("resource") == "text.ini":
                key = (row.get("key") or "").strip()
                if not key or key in expected:
                    raise ValueError(f"{catalogue_path}: empty or duplicate text.ini key {key!r}")
                expected[key] = (row.get("translation") or "").replace("Ё", "Е").replace("ё", "е")

    raw = runtime_path.read_bytes()
    text = raw.decode("utf-8-sig")

    group = ""
    indices: dict[str, int] = {}
    found: set[str] = set()
    for line_number, line in enumerate(text.splitlines(), start=1):
        group_match = re.match(r"^\s*\[([^\]]+)\]\s*$", line)
        if group_match:
            group = group_match.group(1)
            continue
        value_match = re.match(r"^\s*Value\s*=\s*(.*?)\s*$", line)
        if not value_match or not group:
            continue
        index = indices.get(group, 0)
        indices[group] = index + 1
        key = f"{group}:{index}"
        if key not in expected:
            continue
        actual = value_match.group(1)
        if actual != expected[key]:
            raise ValueError(
                f"{runtime_path}:{line_number}: {key} differs from catalogue; "
                f"expected {expected[key]!r}, found {actual!r}"
            )
        found.add(key)

    missing = set(expected) - found
    if missing:
        raise ValueError(f"{runtime_path}: catalogue keys missing from runtime file: {', '.join(sorted(missing))}")
    return len(found)


def read_bitmap_font_glyphs(path: Path) -> set[int]:
    """Read the Unicode code points supported by a 1C bitmap font."""
    data = path.read_bytes()
    if len(data) < 4:
        raise ValueError(f"{path}: bitmap font is shorter than its glyph-count header")
    count = int.from_bytes(data[:4], "little")
    end = 4 + count * 2
    if count <= 0 or count > 0x10000 or end > len(data):
        raise ValueError(f"{path}: invalid or truncated bitmap-font glyph table")
    return {
        int.from_bytes(data[offset:offset + 2], "little")
        for offset in range(4, end, 2)
    }


def validate_font_coverage(catalogue_paths: list[Path], font_paths: list[Path]) -> int:
    """Check translations against glyphs shared by every supplied runtime font."""
    if not font_paths:
        return 0
    glyph_tables = [read_bitmap_font_glyphs(path) for path in font_paths]
    supported = set.intersection(*glyph_tables)
    paths = list(catalogue_paths)
    for path in catalogue_paths:
        dynamic = path.with_name("strings-dynamic.tsv")
        if path.name == "strings.tsv" and dynamic.is_file() and dynamic not in paths:
            paths.append(dynamic)

    count = 0
    for catalogue in paths:
        with catalogue.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, delimiter="\t")
            if reader.fieldnames is None or "translation" not in reader.fieldnames:
                raise ValueError(f"{catalogue}: missing translation column")
            for row in reader:
                translation = (row.get("translation") or "").replace("Ё", "Е").replace("ё", "е")
                for index, character in enumerate(translation):
                    if character in " \r\n\t":
                        continue
                    # Legacy catalogue rows use a final pipe as a runtime marker, not a glyph.
                    if character == "|" and index == len(translation) - 1:
                        continue
                    code = ord(character)
                    if code not in supported:
                        raise ValueError(
                            f"{catalogue}:{reader.line_num}: {character!r} "
                            f"(Unicode U+{code:04X}) is missing from one or more Russian bitmap fonts"
                        )
                count += 1
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path, help="UTF-8 TSV catalogue")
    parser.add_argument("--runtime-text-ini", type=Path, help="check the generated runtime text.ini against catalogue translations")
    parser.add_argument("--font", type=Path, action="append", default=[], help="1C bitmap font to include in translation glyph coverage checks; may be repeated")
    args = parser.parse_args()
    try:
        count = validate_catalogue(args.catalogue)
        if args.runtime_text_ini:
            runtime_count = validate_runtime_text_ini(args.catalogue.with_name("catalogue.tsv"), args.runtime_text_ini)
            print(f"Validated {runtime_count} runtime text.ini translations")
        if args.font:
            coverage_count = validate_font_coverage(
                [args.catalogue, args.catalogue.with_name("catalogue.tsv")], args.font
            )
            print(f"Validated bitmap-font glyph coverage for {coverage_count} translation entries")
    except (OSError, UnicodeError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(f"Validated {count} translation entries across the catalogue files beside {args.catalogue}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
