"""Guard the formatter -> UTF-8 read -> staged validation -> publication source path."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
FORMATTER = (ROOT / "src/core/TextFormat.cpp").read_text(encoding="utf-8")
NAME_TABLES = (ROOT / "src/game/NameTables.cpp").read_text(encoding="utf-8")
GAME_STATE = (ROOT / "src/game/GameState.cpp").read_text(encoding="utf-8")
WORLD = (ROOT / "src/sailing/WorldLocations.cpp").read_text(encoding="utf-8")


def extract_function(source: str, signature: str) -> str:
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 0
    for index in range(opening, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[start:index + 1]
    raise AssertionError(f"unterminated function: {signature}")


class NameTablesFormatterContractTests(unittest.TestCase):
    def test_real_russian_formatter_value_selects_explicit_resource_names(self):
        base = extract_function(FORMATTER, "String TextFormatter::GetLanguageCode()")
        pirates = extract_function(FORMATTER, "String PiratesTextFormatter::GetLanguageCode()")
        russian = base.index("case LANGUAGE_RUSSIAN:")
        self.assertIn('code = "enu";', base[russian:])
        self.assertIn('code = "_" + TextFormatter::GetLanguageCode();', pirates)
        self.assertIn("_strupr(code.m_chars);", pirates)
        self.assertEqual(("_" + "enu").upper(), "_ENU")

        selector = (ROOT / "src/game/NameTablesResource.h").read_text(encoding="utf-8")
        self.assertIn('strcmp(languageCode, "_ENU") == 0', selector)
        self.assertIn('return "CityNames_UTF8_ENU.txt";', selector)
        self.assertIn('return "CityNames_ENU.txt";', selector)
        self.assertNotIn("_CP1251_ENU", selector)

    def test_primary_and_fallback_both_use_production_reader_and_validator(self):
        primary = extract_function(NAME_TABLES, "static bool ReadUtf8NameTable(")
        fallback = extract_function(NAME_TABLES, "static bool ReadCp1251NameTable(")
        validate = extract_function(NAME_TABLES, "static bool LoadValidatedRussianNameTable(")
        self.assertIn("ReadUtf8TextAssetWithDiagnostics(path, document, &failureStage)", primary)
        self.assertIn("NameTableText::DecodeUtf8Lines", primary)
        self.assertIn("OpenNameTextFile(file, resourcePath)", fallback)
        self.assertIn("ReadNameLine(file, line)", fallback)
        self.assertIn("NameTableText::DecodeCp1251Lines", fallback)
        self.assertIn("NameTableStructure::Parse(kind, lines, parsed, reason)", validate)
        self.assertIn("primary='%s'", validate)
        self.assertIn("fallback='%s'", validate)
        self.assertIn("stage='%s' cause='%s'", validate)

    def test_each_loader_validates_before_publishing_global_records(self):
        for loader, kind, publisher in (
            ("LoadCityNames", "Kind::City", "PublishCityNames"),
            ("LoadShipNames", "Kind::Ship", "PublishShipNames"),
            ("LoadLocationNames", "Kind::Location", "PublishLocationNames"),
            ("LoadPirateNames", "Kind::Pirate", "PublishPirateNames"),
        ):
            with self.subTest(loader=loader):
                function = extract_function(NAME_TABLES, f"bool {loader}()")
                self.assertIn("LoadValidatedRussianNameTable", function)
                self.assertIn(kind, function)
                self.assertLess(function.index("LoadValidatedRussianNameTable"),
                                function.index(publisher))
                self.assertIn("g_bQuitting = 1;", function)

    def test_failure_stops_game_data_and_world_initialization(self):
        initialize = extract_function(GAME_STATE, "bool InitializeGameData()")
        self.assertIn("if (!LoadShipNames() || !LoadCityNames() || !LoadPirateNames())", initialize)
        self.assertIn("g_bQuitting = 1;", initialize)
        self.assertIn("return false;", initialize)
        world = extract_function(WORLD, "void InitializeWorld(bool loaded)")
        self.assertIn("if (!LoadLocationNames())", world)
        self.assertIn("g_bQuitting = 1;", world)
        self.assertIn("if (g_bQuitting) return;", world)

    def test_matching_file_path_is_unchanged(self):
        path_builder = extract_function(NAME_TABLES, "static __forceinline void MakeNameFilePath(")
        self.assertIn('path = baseName + suffix + ".txt";', path_builder)
        self.assertNotIn("_CP1251_ENU", path_builder)
        self.assertNotIn("GetRussianNameTableResourcePath", path_builder)


if __name__ == "__main__":
    unittest.main()
