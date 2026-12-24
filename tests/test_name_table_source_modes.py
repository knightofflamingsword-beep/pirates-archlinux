"""Guard the Modern import and unchanged Matching name-table routes."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "src/game/NameTables.cpp").read_text(encoding="utf-8")
RESOURCE = (ROOT / "src/game/NameTablesResource.h").read_text(encoding="utf-8")


def function_source(name: str) -> str:
    start = SOURCE.index(f"bool {name}()")
    end = SOURCE.find(chr(10) + "bool ", start + 1)
    return SOURCE[start:] if end < 0 else SOURCE[start:end]


class NameTableSourceModeTests(unittest.TestCase):
    def test_modern_reader_uses_utf8_primary_and_original_cp1251_fallback(self):
        self.assertIn('#include "core/Utf8TextFile.h"', SOURCE)
        self.assertIn("ReadUtf8TextAssetWithDiagnostics(path, document, &failureStage)", SOURCE)
        self.assertIn("stage = failureStage;", SOURCE)
        self.assertIn("NameTableText::DecodeUtf8Lines", SOURCE)
        self.assertIn("GetRussianNameTableResourcePath", SOURCE)
        self.assertIn("GetRussianNameTableCp1251FallbackResourcePath", SOURCE)
        self.assertIn("CityNames_UTF8_ENU.txt", RESOURCE)
        self.assertIn('return "CityNames_ENU.txt";', RESOURCE)
        self.assertNotIn("_CP1251_ENU", SOURCE + RESOURCE)

    def test_matching_keeps_original_textfilestream_path_and_language_suffix(self):
        self.assertIn('path = baseName + suffix + ".txt";', SOURCE)
        self.assertNotIn('suffix = "_CP1251_ENU";', SOURCE)
        for name in ("LoadCityNames", "LoadShipNames", "LoadLocationNames", "LoadPirateNames"):
            with self.subTest(loader=name):
                source = function_source(name)
                self.assertIn("TextFileStream file;", source)
                self.assertIn("MakeNameFilePath", source)
                self.assertIn("OpenNameTextFile", source)

    def test_modern_import_is_excluded_from_matching_compilation_and_bugfix_open_guard_remains(self):
        start = SOURCE.index("#ifdef PIRATES_MODERN")
        end = SOURCE.index("#endif", start)
        self.assertIn("LoadValidatedRussianNameTable", SOURCE[start:])
        self.assertIn("#ifdef PIRATES_BUGFIX", SOURCE)
        self.assertIn("Failed to open name table", SOURCE)


if __name__ == "__main__":
    unittest.main()
