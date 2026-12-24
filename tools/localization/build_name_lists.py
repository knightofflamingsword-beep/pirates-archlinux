#!/usr/bin/env python3
"""Build UTF-8 Modern and CP1251 Matching name-list resources from the Russian 1C assets."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

NAME_FILES = {
    "citynames_enu.txt": "CityNames_UTF8_ENU.txt",
    "location_names_enu.txt": "Location_Names_UTF8_ENU.txt",
    "shipnames_enu.txt": "ShipNames_UTF8_ENU.txt",
    "piratenames_enu.txt": "PirateNames_UTF8_ENU.txt",
}
GENDERED_FILES = {"citynames_enu.txt", "location_names_enu.txt", "shipnames_enu.txt"}


def read_text(path: Path) -> str:
    """Read strict UTF-8 or UTF-16LE text, accepting and removing its BOM."""
    data = path.read_bytes()
    try:
        if data.startswith(b"\xff\xfe"):
            if len(data) % 2:
                raise ValueError(f"{path}: odd byte count in UTF-16LE file")
            text = data.decode("utf-16")
        elif data.startswith(b"\xfe\xff"):
            raise ValueError(f"{path}: UTF-16BE is not a supported source encoding")
        else:
            text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(f"{path}: expected strict UTF-8 or UTF-16LE text") from error
    if "\x00" in text:
        raise ValueError(f"{path}: embedded NUL is not allowed in a name table")
    return text


def structure(text: str, resource: str) -> list[tuple[str, str]]:
    """Describe line types and section labels, and validate localized gender markers."""
    result = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            result.append(("blank", ""))
        elif line.startswith("#"):
            result.append(("section", line))
        elif line.startswith(";"):
            result.append(("comment", line))
        else:
            if resource in GENDERED_FILES:
                parts = line.rsplit(",", 1)
                if len(parts) != 2 or parts[1].strip() not in {"M", "F", "N"}:
                    raise ValueError(
                        f"{resource}:{line_number}: expected a name followed by its M/F/N gender"
                    )
            result.append(("data", ""))
    return result


def clean_runtime_text(text: str) -> str:
    """Remove 1C-only case markup which the game's name-record parser does not understand."""
    return re.sub(r"\^U\[([^\]]+)\]", r"\1", text)



def apply_source_metadata_overrides(resource: str, text: str) -> str:
    """Apply reviewed Russian gender corrections to the external 1C source table.

    The 1C source is still the text source of truth, but its ship-name gender
    markers contain known regressions relative to the checked-in Russian
    table. The versioned override manifest is keyed by section and exact name,
    and accepts either the source value or the corrected value so an upstream
    correction does not become a hard failure.
    """
    manifest_path = Path(__file__).with_name("name_table_metadata_overrides.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rules = manifest.get(resource, [])
    if not rules:
        return text

    by_section: dict[str, list[dict[str, str]]] = {}
    seen: dict[tuple[str, str], int] = {}
    for rule in rules:
        key = (rule["section"], rule["name"])
        if key in seen:
            raise ValueError(f"{resource}: duplicate metadata override for {key!r}")
        seen[key] = 0
        by_section.setdefault(rule["section"], []).append(rule)

    result = []
    current_section = ""
    for raw_line in text.splitlines(keepends=True):
        line = raw_line.rstrip("\r\n")
        ending = raw_line[len(line):]
        if line.startswith("#"):
            current_section = line
        for rule in by_section.get(current_section, []):
            name, separator, gender = line.rpartition(",")
            if separator and name == rule["name"]:
                actual = gender.strip()
                allowed = {rule["source_gender"], rule["gender"]}
                if actual not in allowed:
                    raise ValueError(
                        f"{resource}: {current_section}: {name!r} has unexpected gender "
                        f"{actual!r}; expected {rule['source_gender']!r} or {rule['gender']!r}"
                    )
                seen[(rule["section"], rule["name"])] += 1
                if seen[(rule["section"], rule["name"])] > 1:
                    raise ValueError(
                        f"{resource}: {current_section}: {name!r} occurs more than once"
                    )
                if actual != rule["gender"]:
                    line = f"{name}, {rule['gender']}"
                break
        result.append(line + ending)

    missing = [key for key, count in seen.items() if count != 1]
    if missing:
        raise ValueError(f"{resource}: metadata override source rows were not found exactly once: {missing!r}")
    return "".join(result)

def encode_runtime_text(text: str, resource: str, legacy_codepage: int = 1251) -> bytes:
    """Validate an exact conversion to the build-selected legacy name encoding."""
    if legacy_codepage not in {1251, 1252}:
        raise ValueError("PIRATES_LEGACY_CODEPAGE must be 1251 or 1252")
    cleaned = clean_runtime_text(text)
    for character in cleaned:
        code_point = ord(character)
        if (code_point < 0x20 and character not in "\r\n") or 0x7F <= code_point <= 0x9F:
            raise ValueError(
                f"{resource}: control character U+{code_point:04X} is not allowed in a name table"
            )
    encoding = f"cp{legacy_codepage}"
    try:
        encoded = cleaned.encode(encoding, errors="strict")
        if encoded.decode(encoding, errors="strict") != cleaned:
            raise UnicodeError("encoding did not round-trip exactly")
        return encoded
    except UnicodeError as error:
        character = cleaned[getattr(error, "start", 0):getattr(error, "end", 1)]
        code_point = ord(character[0]) if character else 0
        raise ValueError(
            f"{resource}: character {character!r} (U+{code_point:04X}) "
            f"cannot be represented losslessly in CP{legacy_codepage}"
        ) from error



def build_name_lists(
    gog_unpacked: Path,
    one_c_source: Path,
    output: Path,
    legacy_codepage: int = 1251,
) -> list[Path]:
    """Validate all source lists, stage all UTF-8 files, then replace the output set."""
    pending: list[tuple[Path, bytes]] = []
    for source_name, utf8_name in NAME_FILES.items():
        original_path = gog_unpacked / "lang0" / source_name
        translated_path = one_c_source / source_name
        original = read_text(original_path)
        translated = read_text(translated_path)

        if structure(original, source_name) != structure(translated, source_name):
            raise ValueError(
                f"{source_name}: Russian 1C file does not match the GOG list structure "
                "(line types, section names or entry counts differ)"
            )

        translated = apply_source_metadata_overrides(source_name, translated)
        cleaned = clean_runtime_text(translated)
        # Validate that every scalar can cross the configured NameRecord boundary.
        # The checked-in CP1251 fallback files are deliberately never rewritten.
        encode_runtime_text(translated, source_name, legacy_codepage)
        pending.append((output / utf8_name, cleaned.encode("utf-8")))

    output.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    with tempfile.TemporaryDirectory(prefix=".name-tables-", dir=output) as temporary:
        staging = Path(temporary)
        staged: list[tuple[Path, Path]] = []
        for index, (destination, contents) in enumerate(pending):
            staged_path = staging / f"{index}.tmp"
            staged_path.write_bytes(contents)
            staged.append((staged_path, destination))

        backups: list[tuple[Path, bytes | None]] = [
            (destination, destination.read_bytes() if destination.exists() else None)
            for _, destination in staged
        ]
        try:
            for staged_path, destination in staged:
                os.replace(staged_path, destination)
                written.append(destination)
        except OSError:
            for destination, previous in backups:
                if previous is None:
                    destination.unlink(missing_ok=True)
                else:
                    restore = staging / (destination.name + ".restore")
                    restore.write_bytes(previous)
                    os.replace(restore, destination)
            raise
    return written



def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gog-unpacked",
        required=True,
        type=Path,
        help="root of extracted GOG resources (contains lang0/)",
    )
    parser.add_argument(
        "--one-c-source",
        required=True,
        type=Path,
        help="Assets/ALLFILES directory from pirates-archlinux-rus (UTF-8 or UTF-16LE)",
    )
    parser.add_argument(
        "--legacy-codepage",
        type=int,
        choices=(1251, 1252),
        default=int(os.environ.get("PIRATES_LEGACY_CODEPAGE", "1251")),
        help="legacy NameRecord code page selected by the build",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "localization" / "ru",
        help="runtime locale directory (default: localization/ru)",
    )
    args = parser.parse_args()

    try:
        written = build_name_lists(args.gog_unpacked, args.one_c_source, args.output, args.legacy_codepage)
    except (OSError, UnicodeError, ValueError) as error:
        parser.error(str(error))

    for path in written:
        print(path)
    print(f"Built {len(written)} Russian UTF-8 name tables; existing CP1251 fallback files were preserved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
