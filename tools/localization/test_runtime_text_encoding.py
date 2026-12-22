#!/usr/bin/env python3
"""Check that every Russian runtime text resource is UTF-8 and font-compatible."""

from pathlib import Path
import unittest

from validate_string_catalog import read_bitmap_font_glyphs


ROOT = Path(__file__).resolve().parents[2]
RUNTIME_TEXT_FILES = (
    "localization/ru/CityNames_ENU.txt",
    "localization/ru/Credits_ENU.txt",
    "localization/ru/Location_Names_ENU.txt",
    "localization/ru/PirateNames_ENU.txt",
    "localization/ru/ShipNames_ENU.txt",
    "localization/ru/lang0/piratesopening1_enu.txt",
    "localization/ru/lang0/piratesopening2_enu.txt",
    "localization/ru/opedia_ENU.txt",
    "localization/ru/text.ini",
)
RUSSIAN_FONTS = (
    "localization/ru/capt kidd 30pt.fnt",
    "localization/ru/capt kidd 48pt.fnt",
    "localization/ru/newfontwithbuttons_150.fnt",
    "localization/ru/pirateshand.fnt",
    "localization/ru/signupfont_48pt.fnt",
)


class RuntimeTextEncodingTests(unittest.TestCase):
    def test_runtime_text_files_are_utf8_without_bom(self):
        for relative_path in RUNTIME_TEXT_FILES:
            with self.subTest(path=relative_path):
                data = (ROOT / relative_path).read_bytes()
                self.assertFalse(
                    data.startswith(b"\xef\xbb\xbf"),
                    "runtime files must not have a UTF-8 BOM",
                )
                decoded = data.decode("utf-8")
                self.assertNotIn("\ufffd", decoded)
                self.assertRegex(decoded, r"[А-Яа-яЁё]", "expected Russian Unicode text")

    def test_runtime_text_files_use_glyphs_shared_by_all_russian_fonts(self):
        glyph_tables = [
            read_bitmap_font_glyphs(ROOT / relative_path)
            for relative_path in RUSSIAN_FONTS
        ]
        supported = set.intersection(*glyph_tables)
        for relative_path in RUNTIME_TEXT_FILES:
            text = (ROOT / relative_path).read_bytes().decode("utf-8")
            missing = set()
            for character in text:
                if character in " \t\r\n":
                    continue
                # Credits use pipes to delimit formatting directives, not visible glyphs.
                if relative_path.endswith("Credits_ENU.txt") and character == "|":
                    continue
                glyph_character = {"Ё": "Е", "ё": "е"}.get(character, character)
                if ord(glyph_character) not in supported:
                    missing.add(character)
            with self.subTest(path=relative_path):
                self.assertFalse(
                    missing,
                    f"{relative_path} contains characters without shared Russian glyphs: "
                    + ", ".join(sorted(missing)),
                )


if __name__ == "__main__":
    unittest.main()
