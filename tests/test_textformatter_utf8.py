"""Production-linked tests for TextFormatter's additive UTF-8 literal path."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r"""
#include <cstdio>
#include <map>
#include <unordered_map>
#include <string>
#include <string_view>
#include <utility>

#include "core/Utf8Text.h"

static constexpr int LANGUAGE_ENGLISH_US = 6;

class CountingUtf8Map {
public:
    using Map = std::unordered_map<unsigned int, std::string>;
    mutable unsigned int lookupCalls = 0;

    Map::const_iterator find(unsigned int keyHash) const {
        ++lookupCalls;
        return values.find(keyHash);
    }
    Map::const_iterator end() const { return values.end(); }
    void emplace(unsigned int keyHash, const char* text) { values.emplace(keyHash, text); }
    void clear() { values.clear(); }

private:
    Map values;
};

class StringTable {
public:
    bool m_isUtf8Catalogue = true;
    CountingUtf8Map m_utf8Translations;

    bool LookupUtf8(unsigned int keyHash, Utf8Text* output);
};

__STRINGTABLE_LOOKUP__

class TextFormatter {
public:
    int m_language = LANGUAGE_ENGLISH_US;
    StringTable* m_stringTable = nullptr;
    char m_tokenPrefix = '@';

    bool FormatUtf8Literal(std::string_view source, Utf8Text* output) const;
};

__PRODUCTION_FUNCTION__

static int failures = 0;

static void Check(bool condition, const char* label) {
    std::printf("%s: %s\n", condition ? "ok" : "FAIL", label);
    failures += !condition;
}

static std::string Bytes(const Utf8Text& text) {
    return std::string(text.Bytes());
}

int main() {
    TextFormatter formatter;
    StringTable table;
    formatter.m_language = 25;
    formatter.m_stringTable = &table;

    Utf8Text output;
    Utf8Text::TryCreate("unchanged", output);

    table.m_utf8Translations.emplace(0xf7aae726u, "Ёж, café, naïve 🏴‍☠️");
    Check(formatter.FormatUtf8Literal("Original source", &output),
          "valid literal source is accepted");
    Check(Bytes(output) == "Ёж, café, naïve 🏴‍☠️",
          "UTF-8 lookup preserves Ё/ё, diacritics and non-BMP text");
    Check(table.m_utf8Translations.lookupCalls == 1, "one lookup is performed");

    // This expected hash is the existing byte-wise hash for the UTF-8 bytes of
    // "Текст" with the platform's signed-char behavior used by Translate().
    table.m_utf8Translations.emplace(0x29a55aa6u, "Unicode key");
    Check(formatter.FormatUtf8Literal("Текст", &output),
          "multibyte UTF-8 source key is accepted");
    Check(Bytes(output) == "Unicode key",
          "lookup hashes the exact original UTF-8 source bytes");

    table.m_utf8Translations.clear();
    Check(formatter.FormatUtf8Literal("Missing translation", &output),
          "missing translation is not an error");
    Check(Bytes(output) == "Missing translation",
          "missing translation falls back to exact source bytes");

    table.m_utf8Translations.emplace(0x2ba6839eu, "");
    Check(formatter.FormatUtf8Literal("Empty translation", &output),
          "empty translation is a successful lookup");
    Check(output.Empty(), "empty translation is not mistaken for a missing entry");

    formatter.m_language = LANGUAGE_ENGLISH_US;
    table.m_utf8Translations.emplace(0xf7aae726u, "Must not be used");
    const unsigned int beforeEnglishLookup = table.m_utf8Translations.lookupCalls;
    Check(formatter.FormatUtf8Literal("Original source", &output),
          "English-US literal is accepted");
    Check(Bytes(output) == "Original source",
          "English-US literal returns the original source");
    Check(table.m_utf8Translations.lookupCalls == beforeEnglishLookup,
          "English-US bypasses catalogue lookup");

    formatter.m_language = 25;
    formatter.m_stringTable = nullptr;
    Check(formatter.FormatUtf8Literal("No table", &output),
          "literal without a table is accepted");
    Check(Bytes(output) == "No table",
          "literal without a table falls back unchanged");

    formatter.m_stringTable = &table;
    Utf8Text::TryCreate("keep this output", output);
    const std::string unchanged = Bytes(output);
    const unsigned int beforeInvalid = table.m_utf8Translations.lookupCalls;

    const std::string malformed("\xf0\x28\x8c\x28", 4);
    Check(!formatter.FormatUtf8Literal(malformed, &output),
          "malformed UTF-8 is rejected");
    Check(Bytes(output) == unchanged,
          "malformed UTF-8 leaves output unchanged");
    Check(table.m_utf8Translations.lookupCalls == beforeInvalid,
          "malformed UTF-8 is rejected before lookup");

    const std::string embeddedNul("abc\0def", 7);
    Check(!formatter.FormatUtf8Literal(embeddedNul, &output),
          "embedded NUL is rejected");
    Check(Bytes(output) == unchanged,
          "embedded NUL leaves output unchanged");

    Check(!formatter.FormatUtf8Literal("\xef\xbb\xbftext", &output),
          "leading BOM is rejected");
    Check(Bytes(output) == unchanged,
          "leading BOM leaves output unchanged");

    Check(!formatter.FormatUtf8Literal("A @SHIPTYPE", &output),
          "tokenized source is rejected");
    Check(!formatter.FormatUtf8Literal("mail@example.com", &output),
          "literal token-prefix characters are rejected rather than guessed");
    Check(Bytes(output) == unchanged,
          "token rejection leaves output unchanged");
    Check(!formatter.FormatUtf8Literal("anything", nullptr),
          "null output is rejected");

    return failures == 0 ? 0 : 1;
}
"""


def extract_cpp_definition(source: str, marker: str) -> str:
    start = source.find(marker)
    if start < 0:
        raise AssertionError(f"production definition not found: {marker}")
    opening = source.find("{", start)
    if opening < 0:
        raise AssertionError(f"opening brace not found: {marker}")

    depth = 0
    state = "code"
    escaped = False
    index = opening
    while index < len(source):
        char = source[index]
        following = source[index + 1] if index + 1 < len(source) else ""
        if state == "line_comment":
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
    raise AssertionError(f"closing brace not found: {marker}")


class TextFormatterUtf8LiteralTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = next(
            (shutil.which(name) for name in ("c++", "g++", "clang++") if shutil.which(name)),
            None,
        )
        if compiler is None:
            raise unittest.SkipTest("no C++ compiler available")

        source = (ROOT / "src/core/TextFormat.cpp").read_text(encoding="utf-8")
        marker = "bool TextFormatter::FormatUtf8Literal(std::string_view source, Utf8Text* output) const {"
        production = extract_cpp_definition(source, marker)

        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        directory = Path(cls.temp.name)
        string_table_source = (ROOT / "src/core/StringTable.cpp").read_text(encoding="utf-8")
        lookup_marker = "bool StringTable::LookupUtf8(unsigned int keyHash, Utf8Text* out) {"
        production_lookup = extract_cpp_definition(string_table_source, lookup_marker)
        driver = HARNESS.replace("__PRODUCTION_FUNCTION__", production).replace(
            "__STRINGTABLE_LOOKUP__", production_lookup
        )
        (directory / "harness.cpp").write_text(driver, encoding="utf-8")
        cls.executable = directory / "textformatter-utf8"
        build = subprocess.run(
            [
                compiler, "-std=c++17", "-O1", "-w",
                "-I", str(ROOT / "src"),
                str(directory / "harness.cpp"),
                str(ROOT / "src/core/Utf8.cpp"),
                str(ROOT / "src/core/Utf8Text.cpp"),
                "-o", str(cls.executable),
            ],
            capture_output=True,
            text=True,
            timeout=180,
        )
        if build.returncode != 0:
            raise AssertionError("failed to compile the TextFormatter UTF-8 harness:\n" + build.stderr)

    def test_production_utf8_literal_formatter(self):
        result = subprocess.run(
            [str(self.executable)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ok: UTF-8 lookup preserves Ё/ё", result.stdout)
