#!/usr/bin/env python3
"""Validate a UTF-8 Russian translation catalogue and its source hashes."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path


PLACEHOLDER_RE = re.compile(r"@[A-Z_][A-Z0-9_]*\\d*", re.IGNORECASE)


def source_hash(source: str, encoding: str = "cp1252") -> int:
    value = 0
    for byte in source.encode(encoding):
        value = (value * 33 + (byte if byte < 0x80 else byte - 0x100)) & 0xFFFFFFFF
    return value


def placeholders(text: str) -> Counter[str]:
    """Return runtime placeholders, case-insensitively and including repetitions."""
    return Counter(match.upper() for match in PLACEHOLDER_RE.findall(text))


def parse_hash(value: str, line: int) -> int:
    value = value.strip()
    if value.lower().startswith("0x"):
        value = value[2:]
    if not value or len(value) > 8:
        raise ValueError(f"line {line}: invalid hash {value!r}")
    try:
        return int(value, 16)
    except ValueError as error:
        raise ValueError(f"line {line}: invalid hash {value!r}") from error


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

    seen: set[int] = set()
    count = 0
    for catalogue in paths:
        with catalogue.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, delimiter="\\t")
            required = {"hash", "source", "translation"}
            if reader.fieldnames is None or not required.issubset(reader.fieldnames):
                raise ValueError(f"{catalogue}: catalogue header must contain hash, source and translation columns")
            for row in reader:
                source = row.get("source") or ""
                translation = row.get("translation") or ""
                if not source and not translation and not (row.get("hash") or ""):
                    continue
                line = reader.line_num
                key_hash = parse_hash(row.get("hash") or "", line)
                if key_hash in seen:
                    raise ValueError(f"{catalogue}:{line}: duplicate hash 0x{key_hash:08X}")
                seen.add(key_hash)
                if source:
                    encoding = (row.get("source_encoding") or "").strip() or "cp1252"
                    expected = source_hash(source, encoding)
                    if expected != key_hash:
                        raise ValueError(f"{catalogue}:{line}: source hashes to 0x{expected:08X}, not 0x{key_hash:08X}")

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
                        raise ValueError(f"{catalogue}:{line}: {character!r} is missing from the Russian bitmap font; use {replacement!r} instead")
                try:
                    translation.encode("cp1251")
                except UnicodeEncodeError as error:
                    character = translation[error.start:error.end]
                    raise ValueError(f"{catalogue}:{line}: {character!r} is not supported by CP1251") from error
                count += 1
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path, help="UTF-8 TSV catalogue")
    args = parser.parse_args()
    try:
        count = validate_catalogue(args.catalogue)
    except (OSError, UnicodeError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(f"Validated {count} translation entries across the catalogue files beside {args.catalogue}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
