"""Compile and exercise the production Russian name-table resource selector."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DRIVER = r"""
#include <cstring>
#include "game/NameTablesResource.h"

static bool Primary(const char* table, const char* expected) {
    const char* actual = GetRussianNameTableResourcePath(true, table, "_ENU");
#ifdef PIRATES_MODERN
    return actual != NULL && std::strcmp(actual, expected) == 0;
#else
    (void)expected;
    return actual == NULL;
#endif
}

static bool Fallback(const char* table, const char* expected) {
    const char* actual = GetRussianNameTableCp1251FallbackResourcePath(true, table, "_ENU");
    return actual != NULL && std::strcmp(actual, expected) == 0;
}

int main() {
    if (!Primary("CityNames", "CityNames_UTF8_ENU.txt")) return 1;
    if (!Primary("Location_Names", "Location_Names_UTF8_ENU.txt")) return 2;
    if (!Primary("ShipNames", "ShipNames_UTF8_ENU.txt")) return 3;
    if (!Primary("PirateNames", "PirateNames_UTF8_ENU.txt")) return 4;
    if (!Fallback("CityNames", "CityNames_ENU.txt")) return 5;
    if (!Fallback("Location_Names", "Location_Names_ENU.txt")) return 6;
    if (!Fallback("ShipNames", "ShipNames_ENU.txt")) return 7;
    if (!Fallback("PirateNames", "PirateNames_ENU.txt")) return 8;
    if (GetRussianNameTableResourcePath(true, "CityNames", "_FRA") != NULL) return 9;
    if (GetRussianNameTableResourcePath(false, "CityNames", "_ENU") != NULL) return 10;
    if (GetRussianNameTableResourcePath(true, "Unknown", "_ENU") != NULL) return 11;
    if (GetRussianNameTableResourcePath(true, "CityNames", "enu") != NULL) return 12;
    return 0;
}
"""


class NameTablesResourceSelectionTests(unittest.TestCase):
    def test_modern_and_matching_paths_keep_original_cp1251_filenames(self):
        compiler = next(
            (shutil.which(name) for name in ("c++", "g++", "clang++") if shutil.which(name)),
            None,
        )
        if compiler is None:
            self.skipTest("no C++ compiler available")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for name, define in (("modern", "-DPIRATES_MODERN"), ("matching", None)):
                source = directory / f"{name}.cpp"
                executable = directory / name
                source.write_text(DRIVER, encoding="utf-8")
                command = [compiler, "-std=c++98", "-I", str(ROOT / "src")]
                if define:
                    command.append(define)
                command.extend([str(source), "-o", str(executable)])
                build = subprocess.run(command, capture_output=True, text=True, timeout=60)
                self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
                result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
