"""Production-linked regression tests for TreasureMaps UTF-8 label helpers."""

from __future__ import annotations

import csv
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = ROOT / "src/quest/TreasureMaps.cpp"
FORMAT_PATH = ROOT / "src/core/TextFormat.cpp"
NAME_BRIDGE_PATH = ROOT / "src/core/Utf8FormatName.cpp"
TEXT_INI = ROOT / "localization/ru/text.ini"
STRINGS_TSV = ROOT / "localization/ru/strings.tsv"


def extract_cpp_function(source: str, marker: str) -> str:
    start = source.find(marker)
    if start < 0:
        raise AssertionError(f"production function not found: {marker}")
    opening = source.find("{", start)
    if opening < 0:
        raise AssertionError(f"opening brace not found: {marker}")
    depth = 0
    state = "code"
    escaped = False
    raw_terminator = ""
    index = opening
    while index < len(source):
        char = source[index]
        following = source[index + 1] if index + 1 < len(source) else ""
        if state == "raw":
            if source.startswith(raw_terminator, index):
                state = "code"
                index += len(raw_terminator) - 1
        elif state == "line_comment":
            if char == "\n":
                state = "code"
        elif state == "block_comment":
            if char == "*" and following == "/":
                state = "code"
                index += 1
        elif state in ("string", "character"):
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif (state == "string" and char == '"') or (
                state == "character" and char == "'"
            ):
                state = "code"
        else:
            if char == "/" and following == "/":
                state = "line_comment"
                index += 1
            elif char == "/" and following == "*":
                state = "block_comment"
                index += 1
            elif char == "R" and following == '"':
                delimiter_end = source.find("(", index + 2)
                if delimiter_end < 0:
                    raise AssertionError("malformed C++ raw string delimiter")
                delimiter = source[index + 2:delimiter_end]
                raw_terminator = ")" + delimiter + '"'
                state = "raw"
                index = delimiter_end
            elif char == '"':
                state = "string"
            elif char == "'":
                state = "character"
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return source[start:index + 1]
        index += 1
    raise AssertionError(f"unterminated production function: {marker}")


def hash33(data: bytes) -> int:
    value = 0
    for byte in data:
        value = ((value * 33) + byte) & 0xFFFFFFFF
    return value


def cpp_bytes(value: str, encoding: str = "utf-8") -> str:
    return '"' + "".join(f"\\x{byte:02X}" for byte in value.encode(encoding)) + '"'


def load_direction_values() -> list[str]:
    raw = TEXT_INI.read_bytes().decode("cp1251")
    current = None
    token_type = None
    values: list[str] = []
    for raw_line in raw.splitlines():
        line = raw_line.strip()
        if line.startswith("[") and line.endswith("]"):
            if current == "DIRECTION":
                break
            current = line[1:-1]
        elif current == "DIRECTION":
            key, separator, value = line.partition("=")
            if not separator:
                continue
            if key.strip().lower() == "type":
                token_type = value.strip().upper()
            elif key.strip().lower() == "value":
                values.append(value.strip())
    if token_type != "__VAR" or len(values) != 8:
        raise AssertionError(
            f"DIRECTION must be an eight-entry __VAR token, got {token_type!r}/{len(values)}"
        )
    return values


def load_static_translation(source: str) -> str:
    key = f"{hash33(source.encode('ascii')):08X}"
    with STRINGS_TSV.open("r", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            if row.get("hash", "").upper() == key and row.get("translation"):
                return row["translation"]
    raise AssertionError(f"Russian strings.tsv has no translation for {source!r} ({key})")


STUBS = {
    "windows.h": r"""
#pragma once
#ifndef __cdecl
#define __cdecl
#endif
""",
    "NiTArray.h": r"""
#pragma once
#include <vector>
template <class T>
class NiTArray {
public:
    unsigned int GetSize() const { return static_cast<unsigned int>(m_values.size()); }
    const T& GetAt(unsigned int index) const { return m_values.at(index); }
    unsigned int Add(const T& value) {
        m_values.push_back(value);
        return static_cast<unsigned int>(m_values.size() - 1);
    }
private:
    std::vector<T> m_values;
};
""",
    "core/String.h": r"""
#pragma once
#include <cstdlib>
#include <string>
#include <utility>
class String {
public:
    String() : m_storage(), m_chars(m_storage.c_str()) {}
    explicit String(const char* value)
        : m_storage(value == nullptr ? "" : value), m_chars(m_storage.c_str()) {}
    explicit String(const std::string& value)
        : m_storage(value), m_chars(m_storage.c_str()) {}
    String(const String& other)
        : m_storage(other.m_storage), m_chars(m_storage.c_str()) {}
    String(String&& other) noexcept
        : m_storage(std::move(other.m_storage)), m_chars(m_storage.c_str()) {
        other.Refresh();
    }
    String& operator=(const String& other) {
        if (this != &other) { m_storage = other.m_storage; Refresh(); }
        return *this;
    }
    String& operator=(String&& other) noexcept {
        if (this != &other) {
            m_storage = std::move(other.m_storage);
            Refresh();
            other.Refresh();
        }
        return *this;
    }
    int Length() const {
        if (m_chars == nullptr) std::abort();
        return static_cast<int>(m_storage.size());
    }
    std::string m_storage;
    const char* m_chars;
private:
    void Refresh() noexcept { m_chars = m_storage.c_str(); }
};
""",
    "game/GameTypes.h": r"""
#pragma once
#include "core/String.h"
struct NameRecord {
    int gender;
    int plural;
    String text;
};
""",
}


HARNESS = r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

#include "windows.h"
#include "core/Cp1251.h"
#include "core/Cp1252.h"
#include "core/TextFormat.h"
#include "core/Utf8FormatBuffer.h"
#include "core/Utf8FormatName.h"

class StringTable {
public:
    bool m_isUtf8Catalogue = true;
    std::unordered_map<unsigned int, std::string> m_utf8Translations;
    bool IsUtf8Catalogue() const { return m_isUtf8Catalogue; }
    bool LookupUtf8(unsigned int hash, Utf8Text* output) {
        const auto found = m_utf8Translations.find(hash);
        if (found == m_utf8Translations.end() || output == nullptr) return false;
        Utf8Text translated;
        if (!Utf8Text::TryCreate(found->second, translated)) return false;
        *output = std::move(translated);
        return true;
    }
};

static char g_strBuffer[4096];
static StringTable* g_pStringTable = nullptr;
bool g_bTalkLikeAPirateDay = false;
TextFormatter g_textFormatter;

__FORMATTER_METHODS__

TextFormatter::TextFormatter()
    : m_language(LANGUAGE_ENGLISH_US),
      m_stringTable(nullptr),
      m_outputSize(0),
      m_output(nullptr),
      m_tokenPrefix('@') {
}
TextFormatter::~TextFormatter() = default;
String TextFormatter::GetLanguageCode() { return String(); }
void TextFormatter::GetStringTableName(int, String*) {}
void TextFormatter::SelectDefaultLanguage(bool) {}

__TREASURE_MAP_HELPERS__

static int failures = 0;
static void Check(bool condition, const char* message) {
    std::printf("%s: %s\n", condition ? "ok" : "FAIL", message);
    if (!condition) ++failures;
}
static unsigned int Hash(std::string_view bytes) {
    unsigned int hash = 0;
    // Match TextFormatter::FormatUtf8's legacy source-key hash exactly:
    // plain char signedness is part of the existing CP1251 hash contract.
    for (char byte : bytes) hash = hash * 33u + byte;
    return hash;
}
static void Put(StringTable& table, std::string_view key, std::string_view value) {
    table.m_utf8Translations[Hash(key)] = std::string(value);
}
static bool Equals(const char* actual, std::string_view expected) {
    return actual != nullptr && std::string_view(actual) == expected;
}

static StringTable table;
static NiTArray<String> directionValues;
static TextVariable directionToken;
static TextVariable cityToken;
static NameRecord city;

static void Configure() {
    for (const char* value : {__DIRECTION_VALUES__}) {
        directionValues.Add(String(value));
    }
    directionToken.kind = TTK_LIST;
    directionToken.name = String("DIRECTION");
    directionToken.values = &directionValues;
    directionToken.valuesAreUtf8 = false;
    cityToken.kind = TTK_PERSON;
    cityToken.name = String("CITYNAME");

    g_textFormatter.m_language = LANGUAGE_RUSSIAN;
    g_textFormatter.m_output = g_strBuffer;
    g_textFormatter.m_outputSize = static_cast<int>(sizeof(g_strBuffer));
    g_textFormatter.m_stringTable = &table;
    g_textFormatter.m_variables.Add(&directionToken);
    g_textFormatter.m_variables.Add(&cityToken);
    g_pStringTable = &table;

    city.gender = NG_FEMALE;
    city.plural = 0;
    city.text = String("Havana");

    Put(table, "none", __NONE_TRANSLATION__);
    Put(table, "Previous", __PREVIOUS_TRANSLATION__);
    Put(table, "Next", __NEXT_TRANSLATION__);
    Put(table, "Search in the vicinity of @CITYNAME__FEMALE0",
        __CITY_MISSING_TRANSLATION__);

    std::string directionKey = "Search ";
    directionKey += directionValues.GetAt(2).m_storage;
    directionKey += " of @CITYNAME__FEMALE0";
    Put(table, directionKey, __CITY_DIRECTION_TRANSLATION__);
}

static void TestLiteralLabelsAndAtomicNoMapComposition() {
    Check(TrySetTreasureMapUtf8NoMapText(g_strBuffer, sizeof(g_strBuffer)),
          "no-map helper formats translated none plus ellipsis");
    Check(Equals(g_strBuffer, std::string(__NONE_TRANSLATION__) + "..."),
          "no-map helper publishes the complete translated label and ellipsis");

    Check(TrySetTreasureMapUtf8Literal("Previous", g_strBuffer, sizeof(g_strBuffer)),
          "Previous uses production FormatUtf8Literal");
    Check(Equals(g_strBuffer, __PREVIOUS_TRANSLATION__),
          "Previous matches the Russian strings.tsv translation");

    Check(TrySetTreasureMapUtf8Literal("Next", g_strBuffer, sizeof(g_strBuffer)),
          "Next uses production FormatUtf8Literal");
    Check(Equals(g_strBuffer, __NEXT_TRANSLATION__),
          "Next matches the Russian strings.tsv translation");

    char shortNoMap[8] = "old";
    g_textFormatter.m_output = shortNoMap;
    g_textFormatter.m_outputSize = static_cast<int>(sizeof(shortNoMap));
    Check(!TrySetTreasureMapUtf8NoMapText(shortNoMap, sizeof(shortNoMap)),
          "undersized destination rejects none plus ellipsis");
    Check(Equals(shortNoMap, "old"),
          "no-map capacity failure leaves the destination unchanged");
    g_textFormatter.m_output = g_strBuffer;
    g_textFormatter.m_outputSize = static_cast<int>(sizeof(g_strBuffer));
}

static void TestTypedCityAndDirectionArguments() {
    Check(TrySetTreasureMapUtf8CityHint(true, 0, city, g_strBuffer, sizeof(g_strBuffer)),
          "missing-pieces hint formats CITYNAME as a typed __PER NameRecord");
    Check(Equals(g_strBuffer, __CITY_MISSING_EXPECTED__),
          "missing-pieces hint resolves the translated city-name placeholder");

    Check(TrySetTreasureMapUtf8CityHint(false, 2, city, g_strBuffer, sizeof(g_strBuffer)),
          "ordinary hint formats DIRECTION as a list index and CITYNAME as a name");
    Check(Equals(g_strBuffer, __CITY_DIRECTION_EXPECTED__),
          "direction index 2 resolves the real Russian DIRECTION value and city name");

    char shortHint[12] = "untouched";
    g_textFormatter.m_output = shortHint;
    g_textFormatter.m_outputSize = static_cast<int>(sizeof(shortHint));
    Check(!TrySetTreasureMapUtf8CityHint(true, 0, city, shortHint, sizeof(shortHint)),
          "undersized city-hint destination is rejected");
    Check(Equals(shortHint, "untouched"),
          "city-hint capacity failure leaves the destination unchanged");

    char sentinel[128] = "sentinel";
    g_textFormatter.m_output = sentinel;
    g_textFormatter.m_outputSize = static_cast<int>(sizeof(sentinel));
    Check(!TrySetTreasureMapUtf8CityHint(false, 8, city, sentinel, sizeof(sentinel)),
          "out-of-range DIRECTION list index is rejected by the typed formatter");
    Check(Equals(sentinel, "sentinel"),
          "invalid direction does not publish partial output");

    NameRecord invalidCity = city;
    invalidCity.gender = 99;
    Check(!TrySetTreasureMapUtf8CityHint(true, 0, invalidCity, sentinel, sizeof(sentinel)),
          "invalid NameRecord grammatical metadata is rejected");
    Check(Equals(sentinel, "sentinel"),
          "invalid NameRecord does not modify the destination");
}

static void TestLanguageAndCatalogueGates() {
    char sentinel[128] = "sentinel";
    g_textFormatter.m_output = sentinel;
    g_textFormatter.m_outputSize = static_cast<int>(sizeof(sentinel));
    g_textFormatter.m_language = LANGUAGE_ENGLISH_US;
    Check(!TrySetTreasureMapUtf8Literal("Previous", sentinel, sizeof(sentinel)),
          "English and Pirate Day legacy language path is not intercepted");
    Check(Equals(sentinel, "sentinel"), "language gate leaves the legacy buffer untouched");

    g_textFormatter.m_language = LANGUAGE_RUSSIAN;

    char differentDestination[128] = "destination-sentinel";
    Check(!TrySetTreasureMapUtf8Literal(
              "Next", differentDestination, sizeof(differentDestination)),
          "a destination different from TextFormatter's configured output buffer is rejected");
    Check(Equals(differentDestination, "destination-sentinel"),
          "output-buffer pointer mismatch leaves the destination unchanged");

    g_textFormatter.m_output = differentDestination;
    g_textFormatter.m_outputSize = static_cast<int>(sizeof(differentDestination) + 1);
    Check(!TrySetTreasureMapUtf8Literal(
              "Next", differentDestination, sizeof(differentDestination)),
          "a capacity different from TextFormatter's configured output size is rejected");
    Check(Equals(differentDestination, "destination-sentinel"),
          "output-buffer size mismatch leaves the destination unchanged");

    g_textFormatter.m_output = sentinel;
    g_textFormatter.m_outputSize = static_cast<int>(sizeof(sentinel));
    g_bTalkLikeAPirateDay = true;
    Check(!TrySetTreasureMapUtf8Literal("Previous", sentinel, sizeof(sentinel)),
          "an active Pirate Day flag retains the legacy formatter path");
    g_bTalkLikeAPirateDay = false;

    table.m_isUtf8Catalogue = false;
    Check(!TrySetTreasureMapUtf8Literal("Next", sentinel, sizeof(sentinel)),
          "a non-UTF-8 catalogue uses the legacy formatter");
    table.m_isUtf8Catalogue = true;

    g_pStringTable = nullptr;
    Check(!TrySetTreasureMapUtf8CityHint(true, 0, city, sentinel, sizeof(sentinel)),
          "a formatter/global StringTable mismatch uses the legacy formatter");
    g_pStringTable = &table;

    g_textFormatter.m_stringTable = nullptr;
    Check(!TrySetTreasureMapUtf8NoMapText(sentinel, sizeof(sentinel)),
          "a missing formatter StringTable uses the legacy formatter");
    g_textFormatter.m_stringTable = &table;

    Check(Equals(sentinel, "sentinel"),
          "all compatibility-gate failures leave the destination unchanged");
}

int main() {
    Configure();
    TestLiteralLabelsAndAtomicNoMapComposition();
    TestTypedCityAndDirectionArguments();
    TestLanguageAndCatalogueGates();
    return failures == 0 ? 0 : 1;
}
"""


class TreasureMapsUtf8MigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE_PATH.read_text(encoding="utf-8")
        cls.format_source = FORMAT_PATH.read_text(encoding="utf-8")
        cls.direction_values = load_direction_values()
        cls.static_translations = {
            phrase: load_static_translation(phrase)
            for phrase in ("none", "Previous", "Next")
        }

    def test_exactly_five_original_formatter_operations_have_complete_fallbacks(self):
        self.assertEqual(len(re.findall(r"\bg_textFormatter\.SetText\s*\(", self.source)), 5)
        self.assertEqual(self.source.count("TrySetTreasureMapUtf8NoMapText(") - 1, 1)
        self.assertEqual(self.source.count("TrySetTreasureMapUtf8CityHint(") - 1, 2)
        self.assertEqual(self.source.count("TrySetTreasureMapUtf8Literal(") - 1, 2)
        for source_text in (
            '"none"',
            '"Search in the vicinity of @CITYNAME"',
            '"Search @DIRECTION of @CITYNAME"',
            '"Previous"',
            '"Next"',
        ):
            with self.subTest(source_text=source_text):
                self.assertIn(source_text, self.source)

    def test_russian_token_types_and_direction_order_come_from_text_ini(self):
        raw = TEXT_INI.read_bytes().decode("cp1251")
        self.assertRegex(raw, r"(?ms)^\[CITYNAME\]\s*Type\s*=\s*__PER\b")
        self.assertRegex(raw, r"(?ms)^\[DIRECTION\]\s*Type\s*=\s*__VAR\b")
        self.assertEqual(len(self.direction_values), 8)
        self.assertEqual(self.direction_values[2], "Восток")

    def test_helpers_are_russian_utf8_catalogue_gated_and_publish_atomically(self):
        self.assertIn("g_textFormatter.m_language != LANGUAGE_RUSSIAN", self.source)
        self.assertIn("g_bTalkLikeAPirateDay", self.source)
        self.assertIn("g_textFormatter.m_output != destination", self.source)
        self.assertIn("capacity != static_cast<size_t>(g_textFormatter.m_outputSize)", self.source)
        self.assertIn("g_textFormatter.m_stringTable != g_pStringTable", self.source)
        self.assertIn("IsUtf8Catalogue()", self.source)
        self.assertIn("CopyUtf8TextToBuffer(formatted, destination, capacity)", self.source)
        self.assertIn("Utf8FormatName::TryCreate(city)", self.source)
        self.assertIn("Utf8FormatArgument::ListIndex(", self.source)

    def test_production_formatter_and_treasure_map_helpers_compile_and_run(self):
        compiler = next(
            (shutil.which(name) for name in ("c++", "g++", "clang++") if shutil.which(name)),
            None,
        )
        if compiler is None:
            self.skipTest("no C++ compiler available")

        helpers = "\n\n".join(
            extract_cpp_function(self.source, marker)
            for marker in (
                "static bool CanUseTreasureMapUtf8Formatter(",
                "static bool TrySetTreasureMapUtf8Literal(",
                "static bool TrySetTreasureMapUtf8NoMapText(",
                "static bool TrySetTreasureMapUtf8CityHint(",
            )
        )
        formatter_methods = "\n\n".join(
            extract_cpp_function(self.format_source, marker)
            for marker in (
                "bool TextFormatter::FormatUtf8Literal(",
                "bool TextFormatter::FormatUtf8(",
            )
        )

        harness = HARNESS.replace("__FORMATTER_METHODS__", formatter_methods)
        harness = harness.replace("__TREASURE_MAP_HELPERS__", helpers)
        harness = harness.replace(
            "__DIRECTION_VALUES__",
            ", ".join(cpp_bytes(value, "cp1251") for value in self.direction_values),
        )
        harness = harness.replace(
            "__NONE_TRANSLATION__", cpp_bytes(self.static_translations["none"])
        )
        harness = harness.replace(
            "__PREVIOUS_TRANSLATION__", cpp_bytes(self.static_translations["Previous"])
        )
        harness = harness.replace(
            "__NEXT_TRANSLATION__", cpp_bytes(self.static_translations["Next"])
        )
        harness = harness.replace(
            "__CITY_MISSING_TRANSLATION__",
            cpp_bytes("Ищите в окрестностях @CITYNAME__FEMALE0"),
        )
        harness = harness.replace(
            "__CITY_DIRECTION_TRANSLATION__",
            cpp_bytes("Ищите к востоку от @CITYNAME__FEMALE0"),
        )
        harness = harness.replace(
            "__CITY_MISSING_EXPECTED__", cpp_bytes("Ищите в окрестностях Havana")
        )
        harness = harness.replace(
            "__CITY_DIRECTION_EXPECTED__", cpp_bytes("Ищите к востоку от Havana")
        )

        with tempfile.TemporaryDirectory(prefix="treasure-maps-utf8-") as temp:
            directory = Path(temp)
            for relative, contents in STUBS.items():
                target = directory / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(contents, encoding="utf-8")

            source = directory / "treasure_maps_utf8_harness.cpp"
            executable = directory / "treasure-maps-utf8"
            source.write_text(harness, encoding="utf-8")
            command = [
                compiler,
                "-std=c++17",
                "-DPIRATES_MODERN",
                "-DPIRATES_LEGACY_CODEPAGE=1251",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-Wno-unused-parameter",
                "-include",
                str(directory / "windows.h"),
                "-I",
                str(directory),
                "-I",
                str(ROOT / "src"),
                str(source),
                str(NAME_BRIDGE_PATH),
                str(ROOT / "src/core/Utf8.cpp"),
                str(ROOT / "src/core/Utf8Text.cpp"),
                "-o",
                str(executable),
            ]
            build = subprocess.run(
                command, capture_output=True, text=True, timeout=180
            )
            if build.returncode != 0:
                self.fail(
                    "TreasureMaps production-linked harness compilation failed:\n"
                    + build.stdout
                    + build.stderr
                )

            run = subprocess.run(
                [str(executable)], capture_output=True, text=True, timeout=30
            )
            self.assertEqual(run.returncode, 0, run.stdout + "\n" + run.stderr)


if __name__ == "__main__":
    unittest.main()
