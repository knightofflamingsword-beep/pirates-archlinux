"""Legacy regression tests for the game's text wrapping and truncation helpers.

The harness extracts the exact production functions from src/core/TextWrap.cpp and compiles
them with the real src/core/String.cpp. Only Gamebryo's font-measurement boundary and global
game state are replaced with deterministic fixtures. No production code is copied or reimplemented.
"""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SHIM = r"""
#pragma once
#define __forceinline inline __attribute__((always_inline))
#define __declspec(x)
#define _alloca __builtin_alloca
typedef long long __int64;
#include <cstddef>
#include <cstdlib>
#include <cstring>
#include <cstdio>
#include <cstdarg>
#include <cwctype>
#include <cwchar>
static inline int HarnessVswprintf(wchar_t* b, const wchar_t* f, va_list a) {
    return vswprintf(b, 4096, f, a);
}
static inline int HarnessSwprintf(wchar_t* b, const wchar_t* f, ...) {
    va_list a;
    va_start(a, f);
    int n = HarnessVswprintf(b, f, a);
    va_end(a);
    return n;
}
#define vswprintf HarnessVswprintf
#define swprintf HarnessSwprintf
extern "C" char* _strnset(char* text, int c, size_t count);
extern "C" int _wtoi(const wchar_t* text);
"""

DRIVER = r"""
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include "core/String.h"

struct FFont {};
struct GameTextBuffer { char text[4096]; char guard[32]; } g_gameTextBuffer;
#define g_strBuffer g_gameTextBuffer.text
int g_hudWidth = 0;

// Deterministic substitute for the Gamebryo font measurement boundary.
// Ordinary ASCII characters and the legacy ellipsis occupy one unit; 'W' occupies two.
double MeasureTextScaled(FFont*, const char* text) {
    double line = 0.0;
    double widest = 0.0;
    for (const unsigned char* p = reinterpret_cast<const unsigned char*>(text); *p != 0; ++p) {
        if (*p == '\n') {
            if (line > widest) widest = line;
            line = 0.0;
        } else {
            line += (*p == 'W') ? 2.0 : 1.0;
        }
    }
    return line > widest ? line : widest;
}

__ELLIPSIS__
__FUNCTIONS__

static std::string ReadAll() {
    std::string data;
    char buffer[4096];
    size_t count;
    while ((count = std::fread(buffer, 1, sizeof(buffer), stdin)) != 0) {
        data.append(buffer, count);
    }
    return data;
}

static void PrintHex(const char* data) {
    for (const unsigned char* p = reinterpret_cast<const unsigned char*>(data); *p != 0; ++p) {
        std::printf("%02x", *p);
    }
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    const std::string operation = argv[1];
    const std::string input = ReadAll();
    if (input.size() >= sizeof(g_strBuffer)) return 3;
    std::memset(g_gameTextBuffer.guard, '#', sizeof(g_gameTextBuffer.guard));
    std::memcpy(g_strBuffer, input.data(), input.size());
    g_strBuffer[input.size()] = '\0';

    int result = 0;
    FFont font;
    if (operation == "wrap") {
        if (argc != 4) return 2;
        result = WordWrap(std::atoi(argv[2]), std::atoi(argv[3]));
    } else if (operation == "line") {
        if (argc != 3) return 2;
        result = TruncateTextToLine(std::atoi(argv[2])) ? 1 : 0;
    } else if (operation == "width") {
        if (argc != 3) return 2;
        result = TruncateTextToWidth(std::atoi(argv[2]), &font) ? 1 : 0;
    } else if (operation == "three") {
        if (argc != 4) return 2;
        g_hudWidth = std::atoi(argv[3]);
        result = WordWrapToThreeLines(std::atoi(argv[2]));
    } else {
        return 2;
    }

    for (char byte : g_gameTextBuffer.guard) {
        if (byte != '#') return 4;
    }
    std::printf("%d\t", result);
    PrintHex(g_strBuffer);
    std::printf("\n");
    return 0;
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
    i = opening
    while i < len(source):
        char = source[i]
        following = source[i + 1] if i + 1 < len(source) else ""
        if state == "line_comment":
            if char == "\n":
                state = "code"
        elif state == "block_comment":
            if char == "*" and following == "/":
                state = "code"
                i += 1
        elif state == "string":
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                state = "code"
        elif state == "character":
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == "'":
                state = "code"
        else:
            if char == "/" and following == "/":
                state = "line_comment"
                i += 1
            elif char == "/" and following == "*":
                state = "block_comment"
                i += 1
            elif char == '"':
                state = "string"
            elif char == "'":
                state = "character"
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return source[start:i + 1]
        i += 1
    raise AssertionError(f"closing brace not found: {marker}")


class TextWrapContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = next(
            (shutil.which(name) for name in ("c++", "g++", "clang++") if shutil.which(name)),
            None,
        )
        if compiler is None:
            raise unittest.SkipTest("no C++ compiler available")

        wrap_source = (ROOT / "src/core/TextWrap.cpp").read_text(encoding="utf-8")
        string_source = (ROOT / "src/core/String.cpp").read_text(encoding="utf-8")
        crt_source = (ROOT / "linux/winshim/crt.cpp").read_text(encoding="utf-8")

        ellipsis = re.search(
            r"static const char s_ellipsis\s*=\s*[^;]+;",
            wrap_source,
        )
        if ellipsis is None:
            raise AssertionError("s_ellipsis declaration not found in TextWrap.cpp")

        markers = (
            "int WordWrap(int width, int indent) {",
            "bool TruncateTextToLine(int width) {",
            "int WordWrapToThreeLines(int width) {",
            "bool TruncateTextToWidth(int maxWidth, FFont* font) {",
        )
        copy_helper = extract_cpp_definition(wrap_source, "static void CopyToGameTextBuffer(const char* text) {")
        functions = copy_helper + "\n\n" + "\n\n".join(
            extract_cpp_definition(wrap_source, marker) for marker in markers
        )

        strnset = re.search(r'extern "C" char\* _strnset\(.*?\n\}', crt_source, re.S)
        wtoi = re.search(r'extern "C" int PiratesWtoi\(.*?\n\}', crt_source, re.S)
        if strnset is None or wtoi is None:
            raise AssertionError("String.cpp CRT dependencies were not found in linux/winshim/crt.cpp")

        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        directory = Path(cls.temp.name)
        (directory / "shim.h").write_text(SHIM, encoding="utf-8")
        (directory / "driver.cpp").write_text(
            DRIVER.replace("__ELLIPSIS__", ellipsis.group(0)).replace("__FUNCTIONS__", functions),
            encoding="utf-8",
        )
        (directory / "crt_excerpt.cpp").write_text(
            strnset.group(0) + "\n\n" + wtoi.group(0).replace("PiratesWtoi", "_wtoi") + "\n",
            encoding="utf-8",
        )
        cls.executable = directory / "text-wrap-harness"
        build = subprocess.run(
            [
                compiler, "-std=gnu++17", "-fno-rtti", "-fno-exceptions", "-w", "-O0",
                "-DPIRATES_BUGFIX", "-DPIRATES_MODERN", "-I", str(ROOT / "src"),
                "-include", str(directory / "shim.h"),
                str(directory / "driver.cpp"), str(ROOT / "src/core/String.cpp"),
                str(directory / "crt_excerpt.cpp"), "-o", str(cls.executable),
            ],
            capture_output=True,
            text=True,
            timeout=180,
        )
        if build.returncode != 0:
            raise AssertionError("failed to compile the TextWrap production harness:\n" + build.stderr)

    def run_text(self, operation, value, *args):
        raw = value.encode("ascii") if isinstance(value, str) else value
        result = subprocess.run(
            [str(self.executable), operation, *(str(arg) for arg in args)],
            input=raw,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        status, text_hex = result.stdout.decode("ascii").rstrip("\n").split("\t", 1)
        return int(status), bytes.fromhex(text_hex)

    def test_truncate_to_line_leaves_text_that_fits_unchanged(self):
        changed, result = self.run_text("line", "hello world", 20)
        self.assertEqual(changed, 0)
        self.assertEqual(result, b"hello world")

    def test_truncate_to_line_uses_first_wrapped_line_and_legacy_ellipsis(self):
        changed, result = self.run_text("line", "one two", 5)
        self.assertEqual(changed, 1)
        self.assertEqual(result, b"one\x85")

    def test_truncate_to_line_shortens_an_unbroken_word(self):
        changed, result = self.run_text("line", "abcdef", 5)
        self.assertEqual(changed, 1)
        self.assertEqual(result, b"abcd\x85")

    def test_truncate_to_width_uses_font_metrics_after_character_limit(self):
        changed, result = self.run_text("width", "WWWW", 5)
        self.assertEqual(changed, 1)
        self.assertEqual(result, b"WW\x85")

    def test_truncate_to_width_preserves_text_that_fits_the_font(self):
        changed, result = self.run_text("width", "abc", 3)
        self.assertEqual(changed, 0)
        self.assertEqual(result, b"abc")

    def test_word_wrap_to_three_lines_expands_width_without_losing_words(self):
        original = "a b c d e f g h"
        lines, result = self.run_text("three", original, 2, 20)
        self.assertLessEqual(lines, 3)
        normalized = result.decode("ascii").replace("\n", " ")
        self.assertEqual(" ".join(normalized.split()), original)

    def test_word_wrap_keeps_the_explicit_tail_after_newline_and_space(self):
        original = "first second\n tail"
        _lines, result = self.run_text("wrap", original, 7, 0)
        self.assertTrue(result.endswith(b"\n tail"))
        self.assertEqual(" ".join(result.decode("ascii").replace("\n", " ").split()),
                         "first second tail")

    def test_indent_expansion_never_overwrites_game_buffer_canary(self):
        value = ("a " * 2048)[:4095]
        _, output = self.run_text("wrap", value, 4, 3)
        self.assertLessEqual(len(output), 4095)

    def test_empty_input_is_not_truncated_and_wraps_to_zero_lines(self):
        changed, result = self.run_text("line", b"", 5)
        self.assertEqual((changed, result), (0, b""))
        lines, wrapped = self.run_text("wrap", b"", 5, 0)
        self.assertEqual((lines, wrapped), (0, b""))

    def test_utf8_truncation_is_characterized_at_a_byte_boundary(self):
        raw = "Привет".encode("utf-8")
        changed, result = self.run_text("line", raw, 5)
        self.assertEqual(changed, 1)
        self.assertEqual(result, raw[:4] + b"\x85")


if __name__ == "__main__":
    unittest.main()
