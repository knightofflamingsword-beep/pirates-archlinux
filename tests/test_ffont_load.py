"""Exercise the real FFont::Load against checked-in .fnt resources."""

import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONT_FILES = (
    "localization/ru/capt kidd 30pt.fnt",
    "localization/ru/capt kidd 48pt.fnt",
    "localization/ru/newfontwithbuttons_150.fnt",
    "localization/ru/pirateshand.fnt",
    "localization/ru/signupfont_48pt.fnt",
)

DRIVER = r"""
#define PIRATES_MODERN 1
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <string>
#include <strings.h>
#include <vector>
#include "ui/UnicodeFontFormat.h"

#define _stricmp strcasecmp

using DWORD = unsigned int;
static const int FM_Read = 0;
static const int FF_None = 0;
static const unsigned int FONT_GLYPH_HASH_SIZE = 257;

struct FontGlyph {
    float u, v, width, uWidth, baseline, overhang;
};
class FontGlyphMap {
public:
    std::map<unsigned int, FontGlyph*> values;
    explicit FontGlyphMap(unsigned int) {}
    void SetAt(unsigned int key, FontGlyph* value) { values[key] = value; }
    bool GetAt(unsigned int key, FontGlyph*& value) const {
        auto found = values.find(key);
        if (found == values.end()) { value = NULL; return false; }
        value = found->second;
        return true;
    }
    size_t Size() const { return values.size(); }
};

class AssetStream {
public:
    std::vector<char> bytes;
    size_t position = 0;
    bool Open(const char* path, int, int, int) {
        std::ifstream input(path, std::ios::binary);
        if (!input) return false;
        bytes.assign(std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>());
        position = 0;
        return true;
    }
    DWORD Read(void* destination, DWORD count) {
        size_t available = position <= bytes.size() ? bytes.size() - position : 0;
        size_t copied = std::min<size_t>(available, count);
        if (copied != 0) std::memcpy(destination, bytes.data() + position, copied);
        position += copied;
        return static_cast<DWORD>(copied);
    }
    DWORD GetLength() const { return static_cast<DWORD>(bytes.size()); }
    void Close() {}
};

struct NiSourceTexture {
    unsigned int GetWidth() const { return 64; }
    unsigned int GetHeight() const { return 64; }
};
struct NiTexturingProperty {
    enum { FILTER_TRILERP = 1, FILTER_TRILERP_ALWAYS = 2 };
    void SetBaseTexture(NiSourceTexture*) {}
    void SetBaseFilterMode(int) {}
};
struct NiVertexColorProperty {
    enum { SOURCE_EMISSIVE = 1, LIGHTING_E = 2 };
    void SetSourceMode(int) {}
    void SetLightingMode(int) {}
};
struct NiAlphaProperty {
    enum AlphaFunction { ALPHA_INVSRCALPHA = 1, ALPHA_ONE = 2 };
};
using NiAlphaPropertyPtr = NiAlphaProperty*;

static unsigned int g_assetSearchDirCount = 0;
static const char** g_assetSearchDirs = NULL;
static bool AssetExists(const char*) { return false; }
static void* LoadTexture(const char*, void*) { return new NiSourceTexture; }
static void SetFontBlend(NiAlphaPropertyPtr&, NiAlphaProperty::AlphaFunction) {}
static NiSourceTexture* LoadSharperFontTexture(const char*, unsigned int, unsigned int) { return NULL; }

class String {
public:
    char m_chars[512] = {};
    void InitFormat(const char* format, const char* value) {
        std::snprintf(m_chars, sizeof(m_chars), format, value);
    }
};
static void NiMessageBox(const char*, const char*, void*) {}

class FFont {
public:
    char* m_path = NULL;
    FontGlyph* m_glyphs = NULL;
    FontGlyphMap* m_glyphMap = NULL;
    float m_lineHeight = 0.0f;
    unsigned int m_textureWidth = 0;
    unsigned int m_textureHeight = 0;
    float m_spacing = 0.0f;
    NiSourceTexture* m_spTexture = NULL;
    NiTexturingProperty* m_spTexturing = NULL;
    NiVertexColorProperty* m_spVertexColor = NULL;
    NiAlphaPropertyPtr m_spAlpha[2] = {NULL, NULL};
    bool m_unicodeFont = false;
    void Load(const char* path);
};

__SKIP_DIRECTORY__
__LOAD_METHOD__

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    FFont font;
    font.Load(argv[1]);
    FontGlyph* ascii = NULL;
    FontGlyph* space = NULL;
    FontGlyph* cyrillic = NULL;
    const bool hasAscii = font.m_glyphMap->GetAt('A', ascii);
    const bool hasSpace = font.m_glyphMap->GetAt(' ', space);
    const bool hasCyrillic = font.m_glyphMap->GetAt(0x0416, cyrillic);
    std::printf("%zu\t%.3f\t%d\t%d\t%.3f\t%d\t%d\t%.3f\n", font.m_glyphMap->Size(),
                font.m_lineHeight, hasAscii ? 1 : 0, hasSpace ? 1 : 0,
                hasSpace && space != NULL ? space->width : -1.0f,
                font.m_unicodeFont ? 1 : 0, hasCyrillic ? 1 : 0,
                hasCyrillic && cyrillic != NULL ? cyrillic->width : -1.0f);
    return 0;
}
"""


class FFontLoadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = next((shutil.which(name) for name in ("c++", "g++", "clang++") if shutil.which(name)), None)
        if compiler is None:
            raise unittest.SkipTest("no C++ compiler available")
        source = (ROOT / "src/ui/FFont.cpp").read_text(encoding="utf-8")
        skip_directory = cls.extract_definition(source, "static inline const char* SkipDirectory(const char* path) {")
        load = cls.extract_definition(source, "void FFont::Load(const char* path) {")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        directory = Path(cls.temp.name)
        driver = DRIVER.replace("__SKIP_DIRECTORY__", skip_directory).replace("__LOAD_METHOD__", load)
        (directory / "driver.cpp").write_text(driver, encoding="utf-8")
        cls.executable = directory / "ffont-load"
        build = subprocess.run(
            [compiler, "-std=gnu++17", "-fshort-wchar", "-O0", "-w", "-I", str(ROOT / "src"),
             str(directory / "driver.cpp"), "-o", str(cls.executable)],
            capture_output=True, text=True, timeout=180,
        )
        if build.returncode != 0:
            raise AssertionError("failed to compile the FFont::Load harness:\n" + build.stderr)

    @staticmethod
    def extract_definition(source, marker):
        start = source.find(marker)
        if start < 0:
            raise AssertionError(f"production definition not found: {marker}")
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
                        return source[start:position + 1]
        raise AssertionError(f"unterminated production definition: {marker}")


    def test_unicode_font_loader_builds_full_scalar_glyph_map(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "unicode.ufnt"
            glyphs = [
                (0x20, 0.0, 0.0, 4.0, 0.0, 0.0, 0.0),
                (0x3f, 0.1, 0.0, 8.0, 0.125, 8.0, 0.0),
                (0x0416, 0.2, 0.0, 12.0, 0.1875, 8.0, 0.0),
            ]
            data = bytearray(struct.pack(
                "<4sHHIIIf", b"UFNT", 1, 24, len(glyphs), 64, 64, 16.0
            ))
            for glyph in glyphs:
                data += struct.pack("<I6f", glyph[0], *glyph[1:])
            path.write_bytes(data)

            result = subprocess.run(
                [str(self.executable), str(path)],
                capture_output=True,
                timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            (map_size, line_height, has_ascii, has_space, space_width,
             unicode_mode, has_cyrillic, cyrillic_width) = result.stdout.decode("ascii").split()
            self.assertEqual(int(map_size), 3)
            self.assertAlmostEqual(float(line_height), 16.0)
            self.assertEqual((int(has_ascii), int(has_space)), (0, 1))
            self.assertAlmostEqual(float(space_width), 4.0)
            self.assertEqual((int(unicode_mode), int(has_cyrillic)), (1, 1))
            self.assertAlmostEqual(float(cyrillic_width), 12.0)

    def test_real_font_loader_reads_each_russian_fnt_and_builds_glyph_map(self):
        for relative in FONT_FILES:
            with self.subTest(font=relative):
                path = ROOT / relative
                raw = path.read_bytes()
                count = struct.unpack_from("<I", raw, 0)[0]
                line_height = struct.unpack_from("<f", raw, 4 + count * 2 + 8)[0]
                result = subprocess.run([str(self.executable), str(path)], capture_output=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
                (map_size, actual_line_height, has_ascii, has_space, space_width,
                 unicode_mode, has_cyrillic, cyrillic_width) = result.stdout.decode("ascii").split()
                self.assertGreaterEqual(int(map_size), count)
                self.assertAlmostEqual(float(actual_line_height), line_height, places=3)
                self.assertEqual((int(has_ascii), int(has_space)), (1, 1))
                self.assertGreater(float(space_width), 0.0)
                self.assertEqual((int(unicode_mode), int(has_cyrillic)), (0, 0))
                self.assertAlmostEqual(float(cyrillic_width), -1.0)


if __name__ == "__main__":
    unittest.main()
