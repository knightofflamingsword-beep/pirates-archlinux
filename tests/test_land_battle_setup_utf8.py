"""Tests for the five LandBattleSetup HUD-label UTF-8 callsites."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]

MODERN_HARNESS = r"""
#include <cstring>
#include <string>
#include <string_view>
#include "land/LandBattleSetupText.h"

class TestFormatter {
public:
    int m_language = 25;
    std::string translation = "Отряд";
    bool fail = false;
    char* output = nullptr;
    std::size_t outputSize = 0;
    int legacyCalls = 0;

    bool FormatUtf8Literal(std::string_view, Utf8Text* result) const {
        return !fail && Utf8Text::TryCreate(translation, *result);
    }

    void SetText(const char* source) {
        ++legacyCalls;
        if (output == nullptr || outputSize == 0) return;
        const std::size_t length = std::strlen(source);
        const std::size_t copied = length < outputSize - 1 ? length : outputSize - 1;
        std::memcpy(output, source, copied);
        output[copied] = '\0';
    }
};

static bool Is(const char* actual, const char* expected) {
    return std::strcmp(actual, expected) == 0;
}

int main() {
    char buffer[64] = "sentinel";
    TestFormatter formatter;
    formatter.output = buffer;
    formatter.outputSize = sizeof(buffer);

    // Russian Modern catalogue output is published as complete UTF-8.
    LandBattleSetupText::SetLabel(formatter, false, 25, "Ctrl", buffer, sizeof(buffer));
    if (!Is(buffer, "Отряд") || formatter.legacyCalls != 0) return 1;

    // Non-Russian locales remain on the original SetText route.
    formatter.m_language = 6;
    formatter.translation = "wrong locale";
    LandBattleSetupText::SetLabel(formatter, false, 25, "Shift", buffer, sizeof(buffer));
    if (!Is(buffer, "Shift") || formatter.legacyCalls != 1) return 2;

    // Pirate Day retains the original hook-bearing SetText operation.
    formatter.m_language = 25;
    formatter.translation = "must not publish";
    LandBattleSetupText::SetLabel(formatter, true, 25, "Troop Placement", buffer, sizeof(buffer));
    if (!Is(buffer, "Troop Placement") || formatter.legacyCalls != 2) return 3;

    // Formatting failure and invalid UTF-8 both fall back atomically.
    formatter.fail = true;
    LandBattleSetupText::SetLabel(formatter, false, 25, "Change start location", buffer, sizeof(buffer));
    if (!Is(buffer, "Change start location") || formatter.legacyCalls != 3) return 4;
    formatter.fail = false;
    formatter.translation.assign("bad\xFF", 4);
    LandBattleSetupText::SetLabel(formatter, false, 25, "Start the battle!", buffer, sizeof(buffer));
    if (!Is(buffer, "Start the battle!") || formatter.legacyCalls != 4) return 5;

    // A translated value that does not fit is not partially published.
    formatter.translation.assign(sizeof(buffer), 'x');
    std::strcpy(buffer, "preexisting");
    LandBattleSetupText::SetLabel(formatter, false, 25, "Ctrl", buffer, sizeof(buffer));
    if (!Is(buffer, "Ctrl") || formatter.legacyCalls != 5) return 6;
    return 0;
}
"""

MATCHING_HARNESS = r"""
#include <cstring>
#include "land/LandBattleSetupText.h"

class TestFormatter {
public:
    int m_language = 25;
    int legacyCalls = 0;
    char* output = nullptr;
    std::size_t outputSize = 0;
    void SetText(const char* source) {
        ++legacyCalls;
        if (output != nullptr && outputSize > 0) {
            const std::size_t length = std::strlen(source);
            const std::size_t copied = length < outputSize - 1 ? length : outputSize - 1;
            std::memcpy(output, source, copied);
            output[copied] = '\0';
        }
    }
};

int main() {
    char buffer[32] = "sentinel";
    TestFormatter formatter;
    formatter.output = buffer;
    formatter.outputSize = sizeof(buffer);
    LandBattleSetupText::SetLabel(formatter, false, 25, "Troop Placement", buffer, sizeof(buffer));
    return formatter.legacyCalls == 1 && std::strcmp(buffer, "Troop Placement") == 0 ? 0 : 1;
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
            raise AssertionError(f"C++ harness failed with {run.returncode}:\n{run.stdout}{run.stderr}")


class LandBattleSetupUtf8Tests(unittest.TestCase):
    def test_modern_helper_and_fallback_contract(self):
        compile_and_run(MODERN_HARNESS, modern=True)

    def test_matching_build_uses_legacy_formatter(self):
        compile_and_run(MATCHING_HARNESS, modern=False)

    def test_all_five_production_labels_use_the_shared_helper_at_original_draw_points(self):
        source = (ROOT / "src/land/LandBattleSetup.cpp").read_text(encoding="utf-8")
        calls = re.findall(
            r'LandBattleSetupText::SetLabel\(\s*g_textFormatter,\s*g_bTalkLikeAPirateDay,\s*'
            r'LANGUAGE_RUSSIAN,\s*"([^"]+)"',
            source,
        )
        self.assertEqual(
            calls,
            ["Ctrl", "Shift", "Troop Placement", "Change start location", "Start the battle!"],
        )
        self.assertEqual(source.count("LandBattleSetupText::SetLabel("), 5)
        self.assertNotIn("g_textFormatter.SetText(", source)

        for label in calls:
            call = f'LANGUAGE_RUSSIAN, "{label}"'
            start = source.index(call)
            following = source[start:start + 420]
            self.assertIn("DrawHudText(NULL, g_strBuffer", following, label)

        self.assertIn("DrawHudModel(&g_menuBulletModel", source)
        self.assertIn("AddClickRegion(PLACEMENT_CHANGE_START", source)
        self.assertIn("AddClickRegion(PLACEMENT_START_BATTLE", source)


if __name__ == "__main__":
    unittest.main()
