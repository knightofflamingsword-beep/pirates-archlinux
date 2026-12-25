"""Production-linked tests for the Package 1 UTF-8 consumer adapters.

The test extracts the exact static adapter definitions from production UI .cpp
files, then compiles them with the production Utf8Text and buffer helper code.
The TextFormatter itself is a deterministic test double: formatter API behavior
is covered by test_textformatter_utf8*.py.
"""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r"""
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include <string>
#include <string_view>
#include <vector>

#include "core/Utf8Text.h"
#include "core/Utf8FormatBuffer.h"

static constexpr int LANGUAGE_ENGLISH_US = 6;
static constexpr int LANGUAGE_RUSSIAN = 25;

class Utf8FormatArgument {
public:
    enum Kind { NumberKind, ListIndexKind };

    static Utf8FormatArgument Number(int value) {
        Utf8FormatArgument result;
        result.kind = NumberKind;
        result.number = value;
        return result;
    }

    static Utf8FormatArgument ListIndex(std::size_t value) {
        Utf8FormatArgument result;
        result.kind = ListIndexKind;
        result.listIndex = value;
        return result;
    }

    Kind kind = NumberKind;
    int number = 0;
    std::size_t listIndex = 0;
};

class TextFormatter {
public:
    int m_language = LANGUAGE_RUSSIAN;
    std::string literalResponse;
    std::string tokenResponse;
    bool failLiteral = false;
    bool failTokens = false;
    mutable int literalCalls = 0;
    mutable int tokenCalls = 0;
    mutable std::size_t lastArgumentCount = 0;
    mutable Utf8FormatArgument::Kind lastArgumentKind = Utf8FormatArgument::NumberKind;
    mutable int lastNumber = 0;
    mutable std::size_t lastListIndex = 0;

    bool FormatUtf8Literal(std::string_view, Utf8Text* output) const {
        ++literalCalls;
        if (failLiteral) return false;
        return Utf8Text::TryCreate(literalResponse, *output);
    }

    bool FormatUtf8(
        std::string_view,
        const std::vector<Utf8FormatArgument>& arguments,
        Utf8Text* output) const {
        ++tokenCalls;
        lastArgumentCount = arguments.size();
        if (!arguments.empty()) {
            lastArgumentKind = arguments[0].kind;
            lastNumber = arguments[0].number;
            lastListIndex = arguments[0].listIndex;
        }
        if (failTokens) return false;
        return Utf8Text::TryCreate(tokenResponse, *output);
    }
};

TextFormatter g_textFormatter;
char g_strBuffer[4096] = {};

__LITERAL_ADAPTER__

__TOKEN_ADAPTER__

__APPEND_ADAPTER__

static int failures = 0;

static void Check(bool condition, const char* label) {
    std::printf("%s: %s\n", condition ? "ok" : "FAIL", label);
    failures += !condition;
}

static std::string Buffer() {
    return std::string(g_strBuffer);
}

int main() {
    g_textFormatter.m_language = LANGUAGE_RUSSIAN;
    g_textFormatter.literalResponse = "Перевод";
    std::strcpy(g_strBuffer, "old contents");
    Check(TrySetUtf8LiteralInGameBuffer("Source"), "Russian literal adapter succeeds");
    Check(Buffer() == "Перевод", "Russian literal adapter copies the exact UTF-8 result");

    g_textFormatter.m_language = LANGUAGE_ENGLISH_US;
    std::strcpy(g_strBuffer, "keep this");
    const int literalCallsBeforeEnglish = g_textFormatter.literalCalls;
    Check(!TrySetUtf8LiteralInGameBuffer("Source"), "non-Russian literal uses legacy fallback");
    Check(Buffer() == "keep this", "non-Russian fallback leaves the destination untouched");
    Check(g_textFormatter.literalCalls == literalCallsBeforeEnglish,
          "non-Russian path does not call the UTF-8 formatter");

    g_textFormatter.m_language = LANGUAGE_RUSSIAN;
    g_textFormatter.failLiteral = true;
    std::strcpy(g_strBuffer, "unchanged after failure");
    Check(!TrySetUtf8LiteralInGameBuffer("Source"), "formatter failure is propagated");
    Check(Buffer() == "unchanged after failure", "formatter failure leaves destination untouched");
    g_textFormatter.failLiteral = false;

    g_textFormatter.literalResponse.assign(4096, 'x');
    std::strcpy(g_strBuffer, "small destination remains");
    Check(!TrySetUtf8LiteralInGameBuffer("Source"), "oversized formatted text is rejected");
    Check(Buffer() == "small destination remains", "oversize copy is failure-atomic");

    g_textFormatter.tokenResponse = "Нация";
    std::strcpy(g_strBuffer, "old");
    Check(TrySetUtf8TokensInGameBuffer("@NATIONALITY", {Utf8FormatArgument::ListIndex(3)}),
          "typed list-token adapter succeeds");
    Check(Buffer() == "Нация", "typed list-token output is copied");
    Check(g_textFormatter.lastArgumentCount == 1, "one typed list argument is forwarded");
    Check(g_textFormatter.lastArgumentKind == Utf8FormatArgument::ListIndexKind,
          "NATIONALITY uses a list-index argument");
    Check(g_textFormatter.lastListIndex == 3, "list index is preserved");

    g_textFormatter.tokenResponse = "Port 2";
    Check(TrySetUtf8TokensInGameBuffer("@NUM", {Utf8FormatArgument::Number(2)}),
          "typed numeric-token adapter succeeds");
    Check(g_textFormatter.lastArgumentKind == Utf8FormatArgument::NumberKind,
          "NUM uses a number argument");
    Check(g_textFormatter.lastNumber == 2, "numeric argument is preserved");

    g_textFormatter.failTokens = true;
    std::strcpy(g_strBuffer, "token failure sentinel");
    Check(!TrySetUtf8TokensInGameBuffer("@NUM", {Utf8FormatArgument::Number(2)}),
          "token formatter failure is propagated");
    Check(Buffer() == "token failure sentinel", "token formatter failure leaves destination untouched");
    g_textFormatter.failTokens = false;

    g_textFormatter.literalResponse = "мир";
    std::strcpy(g_strBuffer, "Привет ");
    Check(TryAppendUtf8LiteralToGameBuffer("world"), "UTF-8 append adapter succeeds");
    Check(Buffer() == "Привет мир", "UTF-8 append preserves and extends the existing text");

    std::memset(g_strBuffer, 'x', sizeof(g_strBuffer));
    g_strBuffer[sizeof(g_strBuffer) - 1] = '\0';
    const std::string fullBuffer = Buffer();
    g_textFormatter.literalResponse = "ё";
    Check(!TryAppendUtf8LiteralToGameBuffer("letter"), "append exceeding capacity is rejected");
    Check(Buffer() == fullBuffer, "failed append does not partially modify the destination");

    return failures == 0 ? 0 : 1;
}
"""


def extract_cpp_function(source: str, marker: str) -> str:
    start = source.find(marker)
    if start < 0:
        raise AssertionError(f"production adapter not found: {marker}")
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


class FormatterPackage1GroupBTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = next(
            (shutil.which(name) for name in ("c++", "g++", "clang++") if shutil.which(name)),
            None,
        )
        if compiler is None:
            raise unittest.SkipTest("no C++ compiler available")

        main_menu = (ROOT / "src/menu/MainMenu.cpp").read_text(encoding="utf-8")
        gamepad = (ROOT / "src/platform/Gamepad.cpp").read_text(encoding="utf-8")
        log_screen = (ROOT / "src/ui/LogScreen.cpp").read_text(encoding="utf-8")

        literal = extract_cpp_function(
            main_menu, "static bool TrySetUtf8LiteralInGameBuffer(const char* source)"
        )
        tokens = extract_cpp_function(
            gamepad, "static bool TrySetUtf8TokensInGameBuffer("
        )
        append = extract_cpp_function(
            log_screen, "static bool TryAppendUtf8LiteralToGameBuffer(const char* source)"
        )

        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        directory = Path(cls.temp.name)
        driver = (
            HARNESS.replace("__LITERAL_ADAPTER__", literal)
            .replace("__TOKEN_ADAPTER__", tokens)
            .replace("__APPEND_ADAPTER__", append)
        )
        (directory / "harness.cpp").write_text(driver, encoding="utf-8")
        cls.executable = directory / "formatter-package1-groupb"
        build = subprocess.run(
            [
                compiler, "-std=c++17", "-DPIRATES_MODERN", "-O1", "-Wall", "-Wextra", "-Werror",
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
            raise AssertionError(
                "failed to compile production Package 1 adapters:\n"
                + build.stdout
                + build.stderr
            )

    def test_production_adapters(self):
        run = subprocess.run(
            [str(self.executable)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertNotIn("FAIL:", run.stdout)


if __name__ == "__main__":
    unittest.main()
