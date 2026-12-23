from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


DRIVER = r"""
#include "ui/UnicodeFontFormat.h"

#include <cstdint>
#include <cstdio>
#include <vector>

using UnicodeFontFormat::FontData;
using UnicodeFontFormat::GlyphRecord;

static GlyphRecord Glyph(std::uint32_t codePoint, float width, float u) {
    GlyphRecord glyph;
    glyph.codePoint = codePoint;
    glyph.u = u;
    glyph.v = 0.0f;
    glyph.width = width;
    glyph.uWidth = codePoint == 0x20 ? 0.0f : width / 256.0f;
    glyph.baseline = 8.0f;
    glyph.overhang = 0.0f;
    return glyph;
}

static FontData ValidFont() {
    FontData font;
    font.textureWidth = 256;
    font.textureHeight = 256;
    font.lineHeight = 16.0f;
    font.glyphs.push_back(Glyph(0x20, 4.0f, 0.0f));
    font.glyphs.push_back(Glyph(0x3f, 7.0f, 0.02f));
    font.glyphs.push_back(Glyph(0x0416, 12.0f, 0.05f));
    font.glyphs.push_back(Glyph(0x1f642, 12.0f, 0.10f));
    return font;
}

int main() {
    FontData source = ValidFont();
    std::vector<std::uint8_t> encoded;
    if (!UnicodeFontFormat::Encode(source, encoded)) return 1;
    if (encoded.size() != UnicodeFontFormat::kHeaderSize +
                          source.glyphs.size() * UnicodeFontFormat::kRecordSize) return 2;

    FontData decoded;
    if (!UnicodeFontFormat::Decode(encoded.data(), encoded.size(), decoded)) return 3;
    if (decoded.glyphs.size() != source.glyphs.size() ||
        decoded.glyphs[2].codePoint != 0x0416 ||
        decoded.glyphs[3].codePoint != 0x1f642 ||
        decoded.glyphs[2].width != 12.0f) return 4;

    FontData unchanged = decoded;
    if (UnicodeFontFormat::Decode(encoded.data(), encoded.size() - 1, decoded)) return 5;
    if (decoded.glyphs.size() != unchanged.glyphs.size() ||
        decoded.glyphs[2].codePoint != unchanged.glyphs[2].codePoint) return 6;

    std::vector<std::uint8_t> bad = encoded;
    bad[0] = 'X';
    if (UnicodeFontFormat::Decode(bad.data(), bad.size(), decoded)) return 7;

    bad = encoded;
    bad[4] = 2;
    if (UnicodeFontFormat::Decode(bad.data(), bad.size(), decoded)) return 8;

    bad = encoded;
    UnicodeFontFormat::WriteU32(bad.data() + UnicodeFontFormat::kHeaderSize, 0xd800);
    if (UnicodeFontFormat::Decode(bad.data(), bad.size(), decoded)) return 9;

    bad = encoded;
    UnicodeFontFormat::WriteU32(
        bad.data() + UnicodeFontFormat::kHeaderSize + UnicodeFontFormat::kRecordSize, 0x20);
    if (UnicodeFontFormat::Decode(bad.data(), bad.size(), decoded)) return 10;

    bad = encoded;
    bad.push_back(0);
    if (UnicodeFontFormat::Decode(bad.data(), bad.size(), decoded)) return 11;

    FontData withoutFallback = source;
    withoutFallback.glyphs.erase(withoutFallback.glyphs.begin() + 1);
    std::vector<std::uint8_t> sentinel{0xaa, 0xbb};
    if (UnicodeFontFormat::Encode(withoutFallback, sentinel)) return 12;
    if (sentinel.size() != 2 || sentinel[0] != 0xaa || sentinel[1] != 0xbb) return 13;

    std::puts("ok");
    return 0;
}
"""


class UnicodeFontFormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = next(
            (shutil.which(name) for name in ("c++", "g++", "clang++") if shutil.which(name)),
            None,
        )
        if compiler is None:
            raise unittest.SkipTest("no C++ compiler available")

        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        source = Path(cls.temp.name) / "unicode_font_format.cpp"
        cls.executable = Path(cls.temp.name) / "unicode_font_format"
        source.write_text(DRIVER, encoding="utf-8")
        build = subprocess.run(
            [
                compiler,
                "-std=c++17",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                "-I",
                str(ROOT / "src"),
                str(source),
                "-o",
                str(cls.executable),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if build.returncode != 0:
            raise AssertionError("failed to compile UnicodeFontFormat harness:\n" + build.stderr)

    def test_versioned_unicode_font_format_round_trip_and_rejects_invalid_data(self):
        result = subprocess.run(
            [str(self.executable)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.strip(), "ok")


if __name__ == "__main__":
    unittest.main()
