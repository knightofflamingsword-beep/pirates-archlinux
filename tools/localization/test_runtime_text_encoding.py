#!/usr/bin/env python3
"""Check that checked-in Russian runtime text uses CP1251 and shipped font glyphs."""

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
    "localization/ru/text.ini",
)
PEDIA_UTF8 = "localization/ru/opedia_ENU.txt"

RUSSIAN_FONTS = (
    "localization/ru/capt kidd 30pt.fnt",
    "localization/ru/capt kidd 48pt.fnt",
    "localization/ru/newfontwithbuttons_150.fnt",
    "localization/ru/pirateshand.fnt",
    "localization/ru/signupfont_48pt.fnt",
)


class RuntimeTextEncodingTests(unittest.TestCase):
    def test_pirateopedia_is_utf8_without_bom(self):
        data = (ROOT / PEDIA_UTF8).read_bytes()
        self.assertFalse(data.startswith(bytes.fromhex("efbbbf")),
                         "the explicit UTF-8 Pedia loader strips a BOM")
        text = data.decode("utf-8", errors="strict")
        self.assertIn("Порт", text)
        self.assertNotIn("\\x00", text)

    def test_runtime_text_files_are_cp1251_not_utf8(self):
        for relative_path in RUNTIME_TEXT_FILES:
            with self.subTest(path=relative_path):
                data = (ROOT / relative_path).read_bytes()
                self.assertFalse(data.startswith(bytes.fromhex("efbbbf")),
                                 "runtime files must not have a UTF-8 BOM")
                with self.assertRaises(UnicodeDecodeError,
                                       msg=f"{relative_path} appears to be UTF-8"):
                    data.decode("utf-8")
                decoded = data.decode("cp1251")
                self.assertRegex(decoded, r"[А-Яа-я]",
                                 "expected Russian text in the CP1251 resource")

    def test_runtime_text_files_use_glyphs_shared_by_all_russian_fonts(self):
        glyph_tables = [
            read_bitmap_font_glyphs(ROOT / relative_path)
            for relative_path in RUSSIAN_FONTS
        ]
        supported = set.intersection(*glyph_tables)
        ignored = set(b" \t\r\n")
        for relative_path in RUNTIME_TEXT_FILES:
            data = (ROOT / relative_path).read_bytes()
            # Vertical bars in Credits_ENU.txt delimit formatting directives; they are not drawn glyphs.
            if relative_path.endswith("Credits_ENU.txt"):
                ignored.add(ord("|"))
            missing = sorted(set(data) - supported - ignored)
            with self.subTest(path=relative_path):
                self.assertFalse(
                    missing,
                    f"{relative_path} contains bytes without shared Russian font glyphs: "
                    + ", ".join(f"0x{value:02X}" for value in missing),
                )


if __name__ == "__main__":
    unittest.main()
