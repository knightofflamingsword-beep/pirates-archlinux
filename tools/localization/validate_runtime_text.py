#!/usr/bin/env python3
"""Verify that Russian loose text resources are stored in the game's CP1251 encoding."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# These files are read directly by the legacy narrow-character text renderer.
# Unlike strings.tsv, they are not decoded from UTF-8 by the runtime.
RUNTIME_TEXT_MARKERS = {
    "CityNames_ENU.txt": "Антигуа",
    "Credits_ENU.txt": "Дизайнер/Программист",
    "Location_Names_ENU.txt": "Альбукерке-Нуэво",
    "PirateNames_ENU.txt": "Кэп Инкогнито",
    "ShipNames_ENU.txt": "Антонио",
    "opedia_ENU.txt": "Ужасный пират Крис",
    "lang0/piratesopening1_enu.txt": "Все началось с праздника.",
    "lang0/piratesopening2_enu.txt": "Плавание через океан",
    "text.ini": "Мастерство фехтования",
}


def validate_runtime_texts(root: Path) -> int:
    """Check that every loose Russian text file is CP1251 and has the expected content."""
    checked = 0
    for relative, marker in RUNTIME_TEXT_MARKERS.items():
        path = root / relative
        if not path.is_file():
            raise ValueError(f"{path}: required Russian runtime text resource is missing")

        data = path.read_bytes()
        if data.startswith(b"\xef\xbb\xbf"):
            raise ValueError(f"{path}: UTF-8 BOM is not valid for a CP1251 runtime resource")
        try:
            text = data.decode("cp1251")
        except UnicodeDecodeError as error:
            raise ValueError(f"{path}: resource is not valid CP1251") from error

        if marker not in text:
            raise ValueError(
                f"{path}: expected Russian text {marker!r} is missing; "
                "the file may have been saved as UTF-8 instead of CP1251"
            )
        checked += 1
    return checked


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT / "localization" / "ru",
        help="Russian runtime locale directory",
    )
    args = parser.parse_args()
    try:
        count = validate_runtime_texts(args.root)
    except (OSError, UnicodeError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"Validated CP1251 encoding for {count} Russian runtime text resources")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
