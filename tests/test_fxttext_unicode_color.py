from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DRIVER = r"""
#define PIRATES_MODERN 1
#include <cctype>
#include <cstdio>
#include <string>
#include <vector>

#include "core/Utf8.h"

struct NiColorA {
    float r, g, b, a;
    NiColorA(float red = 1.0f, float green = 1.0f, float blue = 1.0f, float alpha = 1.0f)
        : r(red), g(green), b(blue), a(alpha) {}
};

class String {
public:
    String() = default;
    String(const char* text) : value(text != NULL ? text : "") { Refresh(); }
    int Length() const { return static_cast<int>(value.size()); }
    void Set(const char* text) { value.assign(text != NULL ? text : ""); Refresh(); }
    char* m_chars = NULL;
private:
    void Refresh() { m_chars = value.empty() ? NULL : value.data(); }
    std::string value;
};

class FFont {
public:
    bool unicode = true;
    bool IsUnicodeFont() const { return unicode; }
    String VisibleCharacters(const char* text) const { return String(text); }
};

class FFontText {
public:
    FFont* m_font = NULL;
    std::vector<unsigned int> whiteQuads;
    void SetColor(NiColorA) {}
    void SetQuadColor(unsigned int quad, NiColorA color) {
        if (color.r == 1.0f && color.g == 1.0f && color.b == 1.0f && color.a == 1.0f) {
            whiteQuads.push_back(quad);
        }
    }
};

static bool IsPrintChar(char value) {
    return std::isprint(static_cast<unsigned char>(value)) != 0;
}

class FxText {
public:
    FFontText* m_pText = NULL;
    String m_text;
    void SetColor(NiColorA color);
};

__SET_COLOR__

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    FFont font;
    FFontText drawn;
    drawn.m_font = &font;
    FxText text;
    text.m_pText = &drawn;
    text.m_text.Set(argv[1]);
    text.SetColor(NiColorA(0.5f, 0.6f, 0.7f, 1.0f));
    for (size_t i = 0; i < drawn.whiteQuads.size(); ++i) {
        if (i != 0) std::putchar(',');
        std::printf("%u", drawn.whiteQuads[i]);
    }
    std::putchar('\n');
    return 0;
}
"""


class FxTextUnicodeColorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = next(
            (shutil.which(name) for name in ("c++", "g++", "clang++") if shutil.which(name)),
            None,
        )
        if compiler is None:
            raise unittest.SkipTest("no C++ compiler available")

        source = (ROOT / "src/ui/FxText.cpp").read_text(encoding="utf-8")
        marker = "void FxText::SetColor(NiColorA color) {"
        start = source.find(marker)
        if start < 0:
            raise AssertionError("production FxText::SetColor was not found")
        opening = source.find("{", start)
        depth = 0
        state = "code"
        escaped = False
        for position in range(opening, len(source)):
            char = source[position]
            following = source[position + 1] if position + 1 < len(source) else ""
            if state == "line":
                if char == "\n":
                    state = "code"
            elif state == "block":
                if char == "*" and following == "/":
                    state = "code"
            elif state in ("string", "char"):
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif (state == "string" and char == '"') or (state == "char" and char == "'"):
                    state = "code"
            else:
                if char == "/" and following == "/":
                    state = "line"
                elif char == "/" and following == "*":
                    state = "block"
                elif char == '"':
                    state = "string"
                elif char == "'":
                    state = "char"
                elif char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        production_method = source[start:position + 1]
                        break
        else:
            raise AssertionError("unterminated FxText::SetColor definition")

        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        directory = Path(cls.temp.name)
        driver = DRIVER.replace("__SET_COLOR__", production_method)
        (directory / "driver.cpp").write_text(driver, encoding="utf-8")
        cls.executable = directory / "fxttext-color"
        build = subprocess.run(
            [
                compiler,
                "-std=c++17",
                "-w",
                "-I",
                str(ROOT / "src"),
                str(directory / "driver.cpp"),
                str(ROOT / "src/core/Utf8.cpp"),
                "-o",
                str(cls.executable),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if build.returncode:
            raise AssertionError("failed to compile FxText color harness:\n" + build.stderr)

    def test_nonprintable_quads_stay_white_with_multibyte_utf8_text(self):
        text = "\x01Ж\x7f🙂A"
        result = subprocess.run(
            [str(self.executable), text],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "0,2")


if __name__ == "__main__":
    unittest.main()
