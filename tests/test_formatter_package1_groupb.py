"""Regression tests for shared Package 1 UTF-8 formatter adapters."""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MODERN_HARNESS = r"""
#include <cstring>
#include <string>
#include <string_view>
#include <vector>
#include "core/Utf8FormatBuffer.h"

static constexpr int LANGUAGE_RUSSIAN = 25;
static constexpr int LANGUAGE_ENGLISH_US = 6;

struct TestArgument { int value; };

class TestFormatter {
public:
    int m_language = LANGUAGE_RUSSIAN;
    std::string literalResponse;
    std::string tokenResponse;
    bool failLiteral = false;
    bool failTokens = false;
    mutable int lastArgument = -1;

    bool FormatUtf8Literal(std::string_view, Utf8Text* output) const {
        if (failLiteral) return false;
        return Utf8Text::TryCreate(literalResponse, *output);
    }

    bool FormatUtf8(std::string_view, const std::vector<TestArgument>& arguments, Utf8Text* output) const {
        if (failTokens) return false;
        if (!arguments.empty()) lastArgument = arguments.front().value;
        return Utf8Text::TryCreate(tokenResponse, *output);
    }
};

int main() {
    TestFormatter formatter;
    char buffer[64] = "old";
    formatter.literalResponse = "Перевод";
    if (!TryFormatUtf8LiteralToBuffer(formatter, LANGUAGE_RUSSIAN, "Source", buffer, sizeof(buffer))) return 1;
    if (std::string(buffer) != "Перевод") return 2;

    formatter.m_language = LANGUAGE_ENGLISH_US;
    std::strcpy(buffer, "legacy sentinel");
    if (TryFormatUtf8LiteralToBuffer(formatter, LANGUAGE_RUSSIAN, "Source", buffer, sizeof(buffer))) return 3;
    if (std::string(buffer) != "legacy sentinel") return 4;

    formatter.m_language = LANGUAGE_RUSSIAN;
    formatter.failLiteral = true;
    if (TryFormatUtf8LiteralToBuffer(formatter, LANGUAGE_RUSSIAN, "Source", buffer, sizeof(buffer))) return 5;
    if (std::string(buffer) != "legacy sentinel") return 6;
    formatter.failLiteral = false;

    formatter.literalResponse.assign(sizeof(buffer), 'x');
    if (TryFormatUtf8LiteralToBuffer(formatter, LANGUAGE_RUSSIAN, "Source", buffer, sizeof(buffer))) return 7;
    if (std::string(buffer) != "legacy sentinel") return 8;

    formatter.tokenResponse = "Port 3";
    if (!TryFormatUtf8TokensToBuffer(formatter, LANGUAGE_RUSSIAN, "@NUM",
            {TestArgument{3}}, buffer, sizeof(buffer))) return 9;
    if (std::string(buffer) != "Port 3" || formatter.lastArgument != 3) return 10;

    formatter.failTokens = true;
    std::strcpy(buffer, "token sentinel");
    if (TryFormatUtf8TokensToBuffer(formatter, LANGUAGE_RUSSIAN, "@NUM",
            {TestArgument{4}}, buffer, sizeof(buffer))) return 11;
    if (std::string(buffer) != "token sentinel") return 12;
    formatter.failTokens = false;

    formatter.literalResponse = "мир";
    std::strcpy(buffer, "Привет ");
    if (!TryAppendUtf8LiteralToBuffer(formatter, LANGUAGE_RUSSIAN, "world",
            buffer, sizeof(buffer))) return 13;
    if (std::string(buffer) != "Привет мир") return 14;

    std::memset(buffer, 'x', sizeof(buffer));
    buffer[sizeof(buffer) - 1] = '\0';
    const std::string full(buffer);
    formatter.literalResponse = "ё";
    if (TryAppendUtf8LiteralToBuffer(formatter, LANGUAGE_RUSSIAN, "letter",
            buffer, sizeof(buffer))) return 15;
    if (std::string(buffer) != full) return 16;
    return 0;
}
"""

MATCHING_HARNESS = r"""
#include <cstring>
#include "core/Utf8FormatBuffer.h"
struct MatchingFormatter { int m_language = 25; };
int main() {
    MatchingFormatter formatter;
    char buffer[32] = "unchanged";
    if (TryFormatUtf8LiteralToBuffer(formatter, 25, "Source", buffer, sizeof(buffer))) return 1;
    return std::strcmp(buffer, "unchanged") == 0 ? 0 : 2;
}
"""


def compile_and_run(source: str, modern: bool) -> None:
    compiler = next(
        (shutil.which(name) for name in ("c++", "g++", "clang++") if shutil.which(name)),
        None,
    )
    if compiler is None:
        raise unittest.SkipTest("no C++ compiler available")
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        harness = directory / "harness.cpp"
        executable = directory / "harness"
        harness.write_text(source, encoding="utf-8")
        command = [compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "src")]
        if modern:
            command += ["-DPIRATES_MODERN", str(harness), str(ROOT / "src/core/Utf8.cpp"),
                        str(ROOT / "src/core/Utf8Text.cpp")]
        else:
            command += [str(harness)]
        command += ["-o", str(executable)]
        build = subprocess.run(command, capture_output=True, text=True, timeout=180)
        if build.returncode != 0:
            raise AssertionError("C++ harness compilation failed:\n" + build.stdout + build.stderr)
        run = subprocess.run([str(executable)], capture_output=True, text=True, timeout=30)
        if run.returncode != 0:
            raise AssertionError(f"C++ harness failed with {run.returncode}:\n{run.stdout}{run.stderr}")


def modern_token_calls_are_guarded(source: str) -> bool:
    stack = []
    for line in source.splitlines():
        directive = line.strip()
        if directive.startswith("#ifdef PIRATES_MODERN") or re.match(
            r"#if\s+.*defined\s*\(\s*PIRATES_MODERN\s*\)", directive
        ):
            stack.append(["modern", True])
        elif directive.startswith("#ifndef PIRATES_MODERN"):
            stack.append(["not_modern", True])
        elif directive.startswith("#if") or directive.startswith("#ifdef"):
            stack.append(["other", True])
        elif directive.startswith("#else") and stack:
            if stack[-1][0] in ("modern", "not_modern"):
                stack[-1][1] = not stack[-1][1]
        elif directive.startswith("#elif") and stack:
            if "PIRATES_MODERN" in directive:
                stack[-1] = ["modern", True]
            else:
                stack[-1] = ["other", True]
        elif directive.startswith("#endif") and stack:
            stack.pop()

        if "TryFormatUtf8TokensToBuffer(" in line:
            positive = any(kind == "modern" and active for kind, active in stack)
            negative = any(kind == "not_modern" and active for kind, active in stack)
            if not positive or negative:
                return False
    return True


class FormatterPackage1GroupBTests(unittest.TestCase):
    def test_shared_adapters_on_modern_path(self):
        compile_and_run(MODERN_HARNESS, modern=True)

    def test_shared_header_compiles_for_matching_without_modern_definitions(self):
        compile_and_run(MATCHING_HARNESS, modern=False)

    def test_adapters_are_centralized_and_typed_calls_are_modern_guarded(self):
        files = [
            "src/menu/MainMenu.cpp", "src/platform/Gamepad.cpp", "src/platform/WinMain.cpp",
            "src/ui/LogScreen.cpp", "src/menu/LoadSaveMenu.cpp",
            "src/ui/MessageBox.cpp", "src/render/HudDraw.cpp",
        ]
        sources = {path: (ROOT / path).read_text(encoding="utf-8") for path in files}
        for path, source in sources.items():
            self.assertIn('#include "core/Utf8FormatBuffer.h"', source, path)
            self.assertNotRegex(source, r"static\s+bool\s+Try(?:Set|Append)Utf8")
            self.assertNotIn("TrySetUtf8LiteralInGameBuffer", source)
            self.assertNotIn("TrySetUtf8TokensInGameBuffer", source)
            self.assertNotIn("TryAppendUtf8LiteralToGameBuffer", source)
            self.assertTrue(modern_token_calls_are_guarded(source), path)

        self.assertEqual(sum(s.count("TryFormatUtf8LiteralToBuffer(") for s in sources.values()), 24)
        self.assertEqual(sum(s.count("TryFormatUtf8TokensToBuffer(") for s in sources.values()), 7)
        self.assertEqual(sum(s.count("TryAppendUtf8LiteralToBuffer(") for s in sources.values()), 1)


if __name__ == "__main__":
    unittest.main()
