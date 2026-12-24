"""Compile and exercise the production legacy bridge and full table validator."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DRIVER = r"""
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>
#include "game/NameTableText.h"
#include "game/NameTableStructure.h"

int main(int argc, char** argv) {
    if (argc < 4) return 1;
    std::ifstream file(argv[1], std::ios::binary);
    if (!file) return 2;
    const std::string bytes((std::istreambuf_iterator<char>(file)),
                            std::istreambuf_iterator<char>());
    std::vector<std::string> lines;
    const bool cp1251 = std::string(argv[2]) == "cp1251";
    const bool decoded = cp1251
        ? NameTableText::DecodeCp1251Lines(bytes, lines)
        : NameTableText::DecodeUtf8Lines(bytes, lines);
    if (!decoded) return 3;
    if (argc > 4 && std::string(argv[4]) == "extra") lines.push_back("Injected, M");
    NameTableStructure::ParsedTable parsed;
    std::string error;
    const auto kind = static_cast<NameTableStructure::Kind>(std::atoi(argv[3]));
    return NameTableStructure::Parse(kind, lines, parsed, error) ? 0 : 4;
}
"""

CODEPAGE_1252_DRIVER = r"""
#include "game/NameTableText.h"
#include <string>
int main() {
    std::string result = "sentinel";
    if (!NameTableText::Utf8ToLegacy("Antigua", result) || result != "Antigua") return 1;
    if (NameTableText::Utf8ToLegacy("Антигуа", result)) return 2;
    if (result != "Antigua") return 3;
    std::string cp1251;
    if (NameTableText::Cp1251ToLegacy(std::string("\xC0", 1), cp1251)) return 4;
    if (!cp1251.empty()) return 5;
    return 0;
}
"""


class NameTableStructureTests(unittest.TestCase):
    def compiler(self):
        compiler = next((shutil.which(x) for x in ("c++", "g++", "clang++") if shutil.which(x)), None)
        if compiler is None:
            self.skipTest("no C++ compiler available")
        return compiler

    def test_all_four_real_utf8_and_original_cp1251_files_pass_full_validation(self):
        compiler = self.compiler()
        tables = (("CityNames", 0), ("Location_Names", 1), ("ShipNames", 2), ("PirateNames", 3))
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source, binary = directory / "validator.cpp", directory / "validator"
            source.write_text(DRIVER, encoding="utf-8")
            build = subprocess.run(
                [compiler, "-std=c++23", "-DPIRATES_LEGACY_CODEPAGE=1251",
                 "-I", str(ROOT / "src"), str(source), str(ROOT / "src/core/Utf8.cpp"), "-o", str(binary)],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            for stem, kind in tables:
                for suffix, encoding in (("_UTF8_ENU.txt", "utf8"), ("_ENU.txt", "cp1251")):
                    with self.subTest(table=stem, path=suffix):
                        path = ROOT / "localization" / "ru" / f"{stem}{suffix}"
                        result = subprocess.run(
                            [str(binary), str(path), encoding, str(kind)],
                            capture_output=True, text=True, timeout=30,
                        )
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_extra_rows_are_rejected_and_cp1252_never_accepts_cp1251_bytes(self):
        compiler = self.compiler()
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source, binary = directory / "validator.cpp", directory / "validator"
            source.write_text(DRIVER, encoding="utf-8")
            build = subprocess.run(
                [compiler, "-std=c++23", "-DPIRATES_LEGACY_CODEPAGE=1251",
                 "-I", str(ROOT / "src"), str(source), str(ROOT / "src/core/Utf8.cpp"), "-o", str(binary)],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            city = ROOT / "localization" / "ru" / "CityNames_UTF8_ENU.txt"
            result = subprocess.run(
                [str(binary), str(city), "utf8", "0", "extra"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, 4, result.stdout + result.stderr)

            cp_source, cp_binary = directory / "codepage.cpp", directory / "codepage"
            cp_source.write_text(CODEPAGE_1252_DRIVER, encoding="utf-8")
            cp_build = subprocess.run(
                [compiler, "-std=c++23", "-DPIRATES_LEGACY_CODEPAGE=1252",
                 "-I", str(ROOT / "src"), str(cp_source), str(ROOT / "src/core/Utf8.cpp"), "-o", str(cp_binary)],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(cp_build.returncode, 0, cp_build.stdout + cp_build.stderr)
            cp_result = subprocess.run([str(cp_binary)], capture_output=True, text=True, timeout=30)
            self.assertEqual(cp_result.returncode, 0, cp_result.stdout + cp_result.stderr)


if __name__ == "__main__":
    unittest.main()
