"""Pin the explicit UTF-8 resources and the original CP1251 fallback files."""

from __future__ import annotations

import hashlib
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
RU = ROOT / "localization" / "ru"

SPECS = {
    "CityNames": {
        "lines": 48, "records": 47, "headers": ["#CITY_NAMES"],
        "utf8_sha256": "18d2b99b949fabafa1643d59e96420bbc37f7541da3da8bd057720aa439287bb",
        "cp1251_sha256": "6947760db9e30e65a25fc93bec0cde9190beb8ea4c15371914f4232e0427f9b9",
    },
    "Location_Names": {
        "lines": 148, "records": 140,
        "headers": [
            "#SPANISH VILLAGE NAMES", "#ENGLISH VILLAGE NAMES", "#FRENCH VILLAGE NAMES",
            "#DUTCH VILLAGE NAMES", "#PIRATE HAVEN NAMES", "#INDIAN VILLAGE NAMES",
            "#MISSION NAMES", "#END INDIAN VILLAGE NAMES",
        ],
        "utf8_sha256": "596f0b667a76901cd1bc0548c01dd23f46180bdc1bdcd336c84a900d774ef703",
        "cp1251_sha256": "af1bff82562e1f1415e3e8590843e565561e9f076ea8fc7c1be2bd7066584410",
    },
    "ShipNames": {
        "lines": 634, "records": 618,
        "headers": [
            "#SPANISH MERCHANT SHIPS", "#SPANISH WARSHIPS", "#SPANISH PIRATES",
            "#ENGLISH MERCHANT SHIPS", "#ENGLISH WARSHIPS", "#ENGLISH PIRATES",
            "#FRENCH MERCHANT SHIPS", "#FRENCH WARSHIPS", "#FRENCH PIRATES",
            "#DUTCH MERCHANT SHIPS", "#DUTCH WARSHIPS", "#DUTCH PIRATES",
            "#PIRATE MERCHANT SHIPS", "#PIRATE WARSHIPS", "#PIRATE PIRATES",
            "#END ENGLISH SHIP NAMES",
        ],
        "utf8_sha256": "d3d001515396a15e67d4d8fa54567c3f3d3585529eb589d6956a2d7d150736c2",
        "cp1251_sha256": "1b58c7f3151766e033d4a4e35d382ef3d0fbbc897d75d1c414999f9f6e3778bf",
    },
    "PirateNames": {
        "lines": 91, "records": 82,
        "headers": [
            "#TOP10", "#SPANISH_PIRATES", "#ENGLISH_PIRATES", "#FRENCH_PIRATES",
            "#DUTCH_PIRATES", "#EVILNAME", "#NPCNAME",
        ],
        "utf8_sha256": "0081199ce6709b16bc9e6be21a1e566034aa0180c5def7cd3dc8c48dc988055e",
        "cp1251_sha256": "f7d4bd50181b6aea39ce065e72261f748727fec69ec9117eb151f549edc36af7",
    },
}


class NameTableResourceTests(unittest.TestCase):
    def test_primary_and_fallback_names_and_bytes_match_the_approved_package(self):
        for stem, spec in SPECS.items():
            with self.subTest(table=stem):
                utf8_path = RU / f"{stem}_UTF8_ENU.txt"
                legacy_path = RU / f"{stem}_ENU.txt"
                utf8_raw = utf8_path.read_bytes()
                legacy_raw = legacy_path.read_bytes()
                self.assertFalse(utf8_raw.startswith(b"\xef\xbb\xbf"))
                self.assertFalse(legacy_raw.startswith(b"\xef\xbb\xbf"))
                self.assertNotIn(b"\x00", utf8_raw)
                self.assertNotIn(b"\x00", legacy_raw)
                self.assertEqual(hashlib.sha256(utf8_raw).hexdigest(), spec["utf8_sha256"])
                # This hash pins the original CP1251 file: the generator must not rename or rewrite it.
                self.assertEqual(hashlib.sha256(legacy_raw).hexdigest(), spec["cp1251_sha256"])
                utf8_text = utf8_raw.decode("utf-8", errors="strict")
                cp1251_text = legacy_raw.decode("cp1251", errors="strict")
                self.assertEqual(utf8_text, cp1251_text)
                lines = utf8_text.splitlines()
                self.assertEqual(len(lines), spec["lines"])
                self.assertEqual([line for line in lines if line.startswith("#")], spec["headers"])
                self.assertEqual(
                    sum(bool(line.strip()) and not line.startswith((";", "#")) for line in lines),
                    spec["records"],
                )

    def test_no_renamed_cp1251_companion_files_are_shipped(self):
        for stem in SPECS:
            self.assertFalse((RU / f"{stem}_CP1251_ENU.txt").exists())


if __name__ == "__main__":
    unittest.main()
