"""Focused UTF-8 contract tests for LandingParty dig-result messages."""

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

#include "sailing/LandingPartyText.h"

constexpr int LANGUAGE_RUSSIAN = 25;
constexpr int LANGUAGE_ENGLISH_US = 6;

struct FakeArgument {
    int value;
};

class TestFormatter {
public:
    int m_language = LANGUAGE_RUSSIAN;
    bool fail = false;
    bool invalidOutput = false;
    mutable int formatCalls = 0;
    int legacyCalls = 0;
    std::string translated = "Сокровище найдено";

    bool FormatUtf8(
        std::string_view,
        const std::vector<FakeArgument>& arguments,
        Utf8Text* output) const
    {
        ++formatCalls;
        if (fail || output == nullptr || arguments.empty()) {
            return false;
        }
        if (invalidOutput) {
            const std::string invalid("bad\xFF", 4);
            return Utf8Text::TryCreate(invalid, *output);
        }
        return Utf8Text::TryCreate(translated, *output);
    }

    void SetText(const char* source) {
        ++legacyCalls;
        translated = source;
    }
};

static bool Is(const char* actual, const char* expected) {
    return std::strcmp(actual, expected) == 0;
}

int main() {
    char buffer[128] = "stale";
    TestFormatter formatter;

    if (!LandingPartyText::TrySetTokens(
            formatter, false, LANGUAGE_RUSSIAN, "@TOP10 @NUM",
            {FakeArgument{1000}}, buffer, sizeof(buffer))) return 1;
    if (!Is(buffer, "Сокровище найдено") || formatter.formatCalls != 1) return 2;
    if (formatter.legacyCalls != 0) return 3;

    std::strcpy(buffer, "keep");
    formatter.m_language = LANGUAGE_ENGLISH_US;
    if (LandingPartyText::TrySetTokens(
            formatter, false, LANGUAGE_RUSSIAN, "@RELATIVE",
            {FakeArgument{1}}, buffer, sizeof(buffer))) return 4;
    if (!Is(buffer, "keep") || formatter.formatCalls != 1) return 5;

    formatter.m_language = LANGUAGE_RUSSIAN;
    if (LandingPartyText::TrySetTokens(
            formatter, true, LANGUAGE_RUSSIAN, "@LOSTCITY",
            {FakeArgument{0}}, buffer, sizeof(buffer))) return 6;
    if (!Is(buffer, "keep") || formatter.formatCalls != 1) return 7;

    formatter.fail = true;
    if (LandingPartyText::TrySetTokens(
            formatter, false, LANGUAGE_RUSSIAN, "@RELATIVE",
            {FakeArgument{1}}, buffer, sizeof(buffer))) return 8;
    if (!Is(buffer, "keep")) return 9;

    formatter.fail = false;
    formatter.invalidOutput = true;
    if (LandingPartyText::TrySetTokens(
            formatter, false, LANGUAGE_RUSSIAN, "@LOSTCITY",
            {FakeArgument{0}}, buffer, sizeof(buffer))) return 10;
    if (!Is(buffer, "keep")) return 11;

    formatter.invalidOutput = false;
    formatter.translated = "Слишком длинная строка";
    char small[4] = "old";
    if (LandingPartyText::TrySetTokens(
            formatter, false, LANGUAGE_RUSSIAN, "@NUM",
            {FakeArgument{1}}, small, sizeof(small))) return 12;
    if (!Is(small, "old")) return 13;

    // The production caller performs one original SetText after a failed attempt.
    if (LandingPartyText::TrySetTokens(
            formatter, true, LANGUAGE_RUSSIAN, "@NUM",
            {FakeArgument{1}}, buffer, sizeof(buffer))) return 14;
    formatter.SetText("legacy fallback");
    if (formatter.legacyCalls != 1 || formatter.translated != "legacy fallback") return 15;
    return 0;
}
"""

MATCHING_HARNESS = r"""
#include "sailing/LandingPartyText.h"
int main() { return 0; }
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
        command = [
            compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror",
            "-I", str(ROOT / "src"),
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
        build = subprocess.run(command, capture_output=True, text=True, timeout=180)
        if build.returncode != 0:
            raise AssertionError("C++ harness compilation failed:\n" + build.stdout + build.stderr)
        run = subprocess.run([str(executable)], capture_output=True, text=True, timeout=30)
        if run.returncode != 0:
            raise AssertionError(
                f"C++ harness failed with {run.returncode}:\n{run.stdout}{run.stderr}"
            )


class LandingPartyDigUtf8Tests(unittest.TestCase):
    def test_modern_typed_utf8_and_fallback_contract(self):
        compile_and_run(MODERN_HARNESS, modern=True)

    def test_matching_build_keeps_header_out_of_utf8_path(self):
        compile_and_run(MATCHING_HARNESS, modern=False)

    def test_two_independent_production_messages_and_legacy_r1_prefix_preserve_order(self):
        source = (ROOT / "src/sailing/LandingParty.cpp").read_text(encoding="utf-8")

        self.assertIn('#include "core/Utf8FormatName.h"', source)
        self.assertIn('#include "sailing/LandingPartyText.h"', source)
        self.assertEqual(source.count("LandingPartyText::TrySetTokens("), 2)
        self.assertIn(
            "Utf8FormatName::TryCreate(g_topPirateNames[treasure.topPirate])",
            source,
        )
        self.assertIn("Utf8FormatArgument::Number(gold)", source)
        normalized = " ".join(source.split())
        self.assertRegex(
            normalized,
            r"Utf8FormatArgument::ListIndex\(\s*static_cast<std::size_t>\(g_player\.nLostCitiesFound\)\s*\)",
        )

        treasure = source.index("if (!topPirateName || !LandingPartyText::TrySetTokens(")
        treasure_fallback = source.index("g_textFormatter.SetText(", treasure)
        treasure_wrap = source.index("WordWrapToThreeLines(44)", treasure)
        treasure_scene = source.index("PlayTreasureDigScene()", treasure)
        treasure_gold = source.index("g_player.stock[GT_Gold] += gold;", treasure)
        treasure_log = source.index("AddLogEvent(LE_PlayerFoundTreasure", treasure)
        self.assertLess(treasure, treasure_fallback)
        self.assertLess(treasure_fallback, treasure_wrap)
        self.assertLess(treasure_wrap, treasure_scene)
        self.assertLess(treasure_scene, treasure_gold)
        self.assertLess(treasure_gold, treasure_log)

        # R1 stays wholly legacy until the MaroonAndPrison callee migrates as one chain.
        relative = source.index(
            'g_textFormatter.SetText("You have rescued your long lost @RELATIVE! "',
            treasure_log,
        )
        relative_animation = source.index(
            "PlayFoundPersonAnimationAndUpdateState(g_player.nRelativesFound, -1, true)",
            relative,
        )
        relative_frames = source.index("g_framesToSkip = 1;", relative)
        self.assertEqual(
            source.count('g_textFormatter.SetText("You have rescued your long lost @RELATIVE! "'),
            1,
        )
        self.assertLess(relative, relative_animation)
        self.assertLess(relative_animation, relative_frames)

        lost_city = source.index("if (!LandingPartyText::TrySetTokens(", relative_frames)
        lost_fallback = source.index("g_textFormatter.SetText(", lost_city)
        lost_wrap = source.index("WordWrapToThreeLines(32)", lost_city)
        lost_scene = source.index("PlayLostCityScene(NULL)", lost_city)
        lost_log = source.index("AddLogEvent(LE_PlayerFoundLostCity", lost_city)
        self.assertLess(lost_city, lost_fallback)
        self.assertLess(lost_fallback, lost_wrap)
        self.assertLess(lost_wrap, lost_scene)
        self.assertLess(lost_scene, lost_log)


if __name__ == "__main__":
    unittest.main()
