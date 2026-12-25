"""Regression tests for appending typed UTF-8 formatter output to a C buffer."""

from __future__ import annotations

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

struct TestArgument {
    int value;
};

class TestFormatter {
public:
    int m_language = LANGUAGE_RUSSIAN;
    std::string response = "42 монеты";
    bool fail = false;
    mutable int calls = 0;
    mutable int lastArgument = -1;

    bool FormatUtf8(
        std::string_view,
        const std::vector<TestArgument>& arguments,
        Utf8Text* output) const {
        ++calls;
        if (fail || output == nullptr || arguments.size() != 1) return false;
        lastArgument = arguments.front().value;
        return Utf8Text::TryCreate(response, *output);
    }
};

int main() {
    TestFormatter formatter;
    char buffer[96] = "Счёт: ";

    if (!TryAppendUtf8TokensToBuffer(
            formatter, LANGUAGE_RUSSIAN, "@NUM coins",
            {TestArgument{42}}, buffer, sizeof(buffer))) return 1;
    if (std::string(buffer) != "Счёт: 42 монеты") return 2;
    if (formatter.lastArgument != 42 || formatter.calls != 1) return 3;

    // A language mismatch must leave the destination untouched and must not
    // invoke FormatUtf8; the caller can then take the legacy formatter path.
    const std::string beforeLanguageMismatch(buffer);
    const int callsBeforeMismatch = formatter.calls;
    formatter.m_language = LANGUAGE_ENGLISH_US;
    if (TryAppendUtf8TokensToBuffer(
            formatter, LANGUAGE_RUSSIAN, "@NUM coins",
            {TestArgument{7}}, buffer, sizeof(buffer))) return 4;
    if (std::string(buffer) != beforeLanguageMismatch) return 5;
    if (formatter.calls != callsBeforeMismatch) return 6;

    formatter.m_language = LANGUAGE_RUSSIAN;
    formatter.fail = true;
    if (TryAppendUtf8TokensToBuffer(
            formatter, LANGUAGE_RUSSIAN, "@NUM coins",
            {TestArgument{7}}, buffer, sizeof(buffer))) return 7;
    if (std::string(buffer) != beforeLanguageMismatch) return 8;

    formatter.fail = false;
    formatter.response.assign(128, 'x');
    if (TryAppendUtf8TokensToBuffer(
            formatter, LANGUAGE_RUSSIAN, "@NUM coins",
            {TestArgument{7}}, buffer, sizeof(buffer))) return 9;
    if (std::string(buffer) != beforeLanguageMismatch) return 10;

    // The append helper rejects a legacy/malformed prefix rather than silently
    // mixing it with the new UTF-8 suffix.
    char invalidPrefix[16] = {'x', static_cast<char>(0xFF), '\0'};
    formatter.response = "мир";
    if (TryAppendUtf8TokensToBuffer(
            formatter, LANGUAGE_RUSSIAN, "@NUM coins",
            {TestArgument{7}}, invalidPrefix, sizeof(invalidPrefix))) return 11;
    if (invalidPrefix[0] != 'x' ||
        static_cast<unsigned char>(invalidPrefix[1]) != 0xFF ||
        invalidPrefix[2] != '\0') return 12;

    // A non-terminated destination is rejected before any append occurs.
    char unterminated[8] = {'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'};
    if (TryAppendUtf8TokensToBuffer(
            formatter, LANGUAGE_RUSSIAN, "@NUM coins",
            {TestArgument{7}}, unterminated, sizeof(unterminated))) return 13;
    for (char value : unterminated) if (value != 'a' && value != 'b' &&
        value != 'c' && value != 'd' && value != 'e' && value != 'f' &&
        value != 'g' && value != 'h') return 14;

    return 0;
}
"""

MATCHING_HARNESS = r"""
#include <cstring>
#include "core/Utf8FormatBuffer.h"

struct MatchingFormatter {};

int main() {
    MatchingFormatter formatter;
    char buffer[32] = "legacy result";
    if (TryAppendUtf8TokensToBuffer(
            formatter, 25, "@NUM", {7}, buffer, sizeof(buffer))) return 1;
    return std::strcmp(buffer, "legacy result") == 0 ? 0 : 2;
}
"""


def compile_and_run(source: str, modern: bool) -> None:
    compiler = next(
        (shutil.which(name) for name in ("c++", "g++", "clang++") if shutil.which(name)),
        None,
    )
    if compiler is None:
        raise unittest.SkipTest("no C++ compiler available")

    with tempfile.TemporaryDirectory(prefix="utf8-token-append-") as temp:
        directory = Path(temp)
        harness = directory / "harness.cpp"
        executable = directory / "harness"
        harness.write_text(source, encoding="utf-8")

        command = [
            compiler,
            "-std=c++17",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-I",
            str(ROOT / "src"),
        ]
        if modern:
            command += [
                "-DPIRATES_MODERN",
                str(harness),
                str(ROOT / "src/core/Utf8.cpp"),
                str(ROOT / "src/core/Utf8Text.cpp"),
            ]
        else:
            command += [str(harness)]
        command += ["-o", str(executable)]

        build = subprocess.run(
            command, capture_output=True, text=True, timeout=180
        )
        if build.returncode != 0:
            raise AssertionError(
                "C++ harness compilation failed:\n" + build.stdout + build.stderr
            )

        run = subprocess.run(
            [str(executable)], capture_output=True, text=True, timeout=30
        )
        if run.returncode != 0:
            raise AssertionError(
                f"C++ harness failed with {run.returncode}:\n{run.stdout}{run.stderr}"
            )


class Utf8TokenAppendBufferAdapterTests(unittest.TestCase):
    def test_modern_tokenized_append_is_utf8_and_preserves_prefix(self):
        compile_and_run(MODERN_HARNESS, modern=True)

    def test_matching_path_falls_back_without_touching_buffer(self):
        compile_and_run(MATCHING_HARNESS, modern=False)


if __name__ == "__main__":
    unittest.main()
