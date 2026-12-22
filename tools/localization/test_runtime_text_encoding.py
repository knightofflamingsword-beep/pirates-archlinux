#!/usr/bin/env python3
"""Check that checked-in Russian runtime text uses UTF-8 and shipped Unicode glyphs."""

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
    def test_runtime_text_files_are_utf8(self):
        for relative_path in RUNTIME_TEXT_FILES:
            with self.subTest(path=relative_path):
                data = (ROOT / relative_path).read_bytes()
                self.assertFalse(data.startswith(bytes.fromhex("efbbbf")),
                                 "runtime files should not need a UTF-8 BOM")
                decoded = data.decode("utf-8")
                self.assertRegex(decoded, r"[А-Яа-я]",
                                 "expected Russian text in the UTF-8 resource")

    def test_runtime_text_files_use_glyphs_shared_by_all_russian_fonts(self):
        glyph_tables = [
            read_bitmap_font_glyphs(ROOT / relative_path)
            for relative_path in RUSSIAN_FONTS
        ]
        supported = set.intersection(*glyph_tables)
        ignored = set(b" \t\r\n")
        for relative_path in RUNTIME_TEXT_FILES:
            text = (ROOT / relative_path).read_text(encoding="utf-8")
            # Vertical bars in Credits_ENU.txt delimit formatting directives; they are not drawn glyphs.
            if relative_path.endswith("Credits_ENU.txt"):
                ignored.add(ord("|"))
            missing = sorted({ord(character) for character in text} - supported - ignored)
            with self.subTest(path=relative_path):
                self.assertFalse(
                    missing,
                    f"{relative_path} contains Unicode characters without shared Russian font glyphs: "
                    + ", ".join(f"U+{value:04X}" for value in missing),
                )


if __name__ == "__main__":
    unittest.main()
