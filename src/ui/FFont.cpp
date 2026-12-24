#include "ui/FFont.h"

#include <NiMessageBox.h>
#include <NiNode.h>
#include <NiPixelData.h>
#include <NiSourceTexture.h>
#include <ctype.h>
#ifdef PIRATES_MODERN
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>
#endif
#include <limits.h>
#include <new>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

#include "core/AssetIndex.h"
#include "core/TextFormat.h"
#ifdef PIRATES_MODERN
#include "core/Utf8.h"
#include "ui/UnicodeFontFormat.h"
#endif
#include "core/MathUtil.h"
#include "game/GameGlobals.h"
#include "render/Renderer.h"
#include "ui/PadGlyphs.h"

// The font image's colour keys (32-bit, alpha 0). Glyphs are separated by columns, and their rows by rows, of
// FONT_SEPARATOR; a FONT_BASELINE_MARKER pixel in a glyph's column marks its baseline, and a magenta pixel whose
// green is 1..0x7f gives its overhang.
const unsigned int FONT_SEPARATOR = 0x00ff00ff;
const unsigned int FONT_MARKER_MASK = 0x00ff00ff;
const unsigned int FONT_BASELINE_MARKER = 0x00ffff00;
const unsigned int FONT_MAX_OVERHANG = 0x80;
const unsigned int FONT_NO_ROW = 0xffffffff;

FFont* g_pFontList;

// The file name of the path, after its last directory separator.
static inline const char* SkipDirectory(const char* path) {
    if (strrchr(path, '\\') != NULL) {
        return strrchr(path, '\\') + 1;
    }
    if (strrchr(path, '/') != NULL) {
        return strrchr(path, '/') + 1;
    }
    return path;
}

// The CRT's character classes are defined for -128..255 only.
static inline bool IsCharacterIn(int c) {
    return c >= -128 && c < 256;
}

// The Linux build deliberately keeps LC_CTYPE at "C". In that locale, isprint() does not recognize
// CP1251 Cyrillic bytes, even though they are ordinary text glyphs in the Russian bitmap fonts. Treat the
// Russian alphabet as printable so BuildFontText applies the caller's text colour instead of forcing it white.
static inline bool IsPrintableTextCharacter(char c) {
    unsigned char value = (unsigned char)c;
    return isprint(value) != 0 || (g_textFormatter.m_language == LANGUAGE_RUSSIAN && value >= 0xc0);
}

#ifdef PIRATES_MODERN
static bool DecodeNextFontCodePoint(std::string_view text, size_t byteOffset, unsigned int& codePoint,
                                    size_t& nextByteOffset) {
    char32_t decoded = 0;
    size_t next = byteOffset;
    if (Utf8::DecodeNext(text, byteOffset, decoded, next) == Utf8::DecodeStatus::Success) {
        codePoint = static_cast<unsigned int>(decoded);
        nextByteOffset = next;
        return true;
    }
    if (byteOffset >= text.size()) {
        return false;
    }
    codePoint = static_cast<unsigned int>('?');
    nextByteOffset = byteOffset + 1;
    return true;
}

// .ufnt maps Unicode scalars directly. A legacy .fnt atlas is a Windows-1251 slot map;
// reverse-map Unicode text to that byte slot rather than treating U+0080..U+00FF as
// the identically numbered byte.
static unsigned int UnicodeToLegacyFontSlot(unsigned int codePoint) {
    static const unsigned int windows1251[128] = {
        0x0402, 0x0403, 0x201a, 0x0453, 0x201e, 0x2026, 0x2020, 0x2021,
        0x20ac, 0x2030, 0x0409, 0x2039, 0x040a, 0x040c, 0x040b, 0x040f,
        0x0452, 0x2018, 0x2019, 0x201c, 0x201d, 0x2022, 0x2013, 0x2014,
        0xfffd, 0x2122, 0x0459, 0x203a, 0x045a, 0x045c, 0x045b, 0x045f,
        0x00a0, 0x040e, 0x045e, 0x0408, 0x00a4, 0x0490, 0x00a6, 0x00a7,
        0x0401, 0x00a9, 0x0404, 0x00ab, 0x00ac, 0x00ad, 0x00ae, 0x0407,
        0x00b0, 0x00b1, 0x0406, 0x0456, 0x0491, 0x00b5, 0x00b6, 0x00b7,
        0x0451, 0x2116, 0x0454, 0x00bb, 0x0458, 0x0405, 0x0455, 0x0457,
        0x0410, 0x0411, 0x0412, 0x0413, 0x0414, 0x0415, 0x0416, 0x0417,
        0x0418, 0x0419, 0x041a, 0x041b, 0x041c, 0x041d, 0x041e, 0x041f,
        0x0420, 0x0421, 0x0422, 0x0423, 0x0424, 0x0425, 0x0426, 0x0427,
        0x0428, 0x0429, 0x042a, 0x042b, 0x042c, 0x042d, 0x042e, 0x042f,
        0x0430, 0x0431, 0x0432, 0x0433, 0x0434, 0x0435, 0x0436, 0x0437,
        0x0438, 0x0439, 0x043a, 0x043b, 0x043c, 0x043d, 0x043e, 0x043f,
        0x0440, 0x0441, 0x0442, 0x0443, 0x0444, 0x0445, 0x0446, 0x0447,
        0x0448, 0x0449, 0x044a, 0x044b, 0x044c, 0x044d, 0x044e, 0x044f,
    };
    for (unsigned int i = 0; i < 128; ++i) {
        if (windows1251[i] == codePoint && codePoint != 0xfffd) {
            return i + 0x80;
        }
    }
    return 0;
}

static FontGlyph* GetUnicodeGlyph(FFont* font, unsigned int codePoint) {
    FontGlyph* glyph = NULL;
    if (font->m_unicodeFont) {
        glyph = font->GetGlyphCodePoint(codePoint);
    } else if (codePoint < 0x80) {
        glyph = font->GetGlyphCodePoint(codePoint);
    } else if (codePoint <= 0xff) {
        // A legacy .fnt slot is a Windows-1251 byte, not the Unicode character with the same value.
        const unsigned int legacySlot = UnicodeToLegacyFontSlot(codePoint);
        if (legacySlot != 0) {
            glyph = font->GetGlyphCodePoint(legacySlot);
        }
        // Western legacy .fnt atlases use their original one-byte slots for accented Latin letters
        // (for example é, ü and ß). In Russian, the same byte values are CP1251 slots and must not
        // be used for those Unicode code points.
        if (glyph == NULL && g_textFormatter.m_language != LANGUAGE_RUSSIAN) {
            glyph = font->GetGlyphCodePoint(codePoint);
        }
    } else {
        const unsigned int legacySlot = UnicodeToLegacyFontSlot(codePoint);
        if (legacySlot != 0) {
            glyph = font->GetGlyphCodePoint(legacySlot);
        }
        // Keep support for custom .fnt maps that explicitly contain Unicode code points outside the byte range.
        if (glyph == NULL) {
            glyph = font->GetGlyphCodePoint(codePoint);
        }
    }
    return glyph != NULL ? glyph : font->GetGlyphCodePoint('?');
}

bool FFont::UsesUtf8Text(const char* text) const {
    if (m_unicodeFont) {
        return true;
    }
    if (text == NULL) {
        return false;
    }
    const std::string_view view(text);
    bool hasMultibyte = false;
    for (unsigned char byte : view) {
        hasMultibyte = hasMultibyte || byte >= 0x80;
    }
    return hasMultibyte && Utf8::IsValid(view);
}

static unsigned int CountUnicodeGlyphs(FFont* font, const char* text) {
    const std::string_view view(text != NULL ? text : "");
    unsigned int count = 0;
    for (size_t offset = 0; offset < view.size();) {
        if (view[offset] == '<') {
            const unsigned int tagLength = font->ParseMarkup(view.data(), static_cast<unsigned int>(offset), true);
            if (tagLength != 0) {
                offset += tagLength;
                continue;
            }
        }
        unsigned int padTagLength = 0;
        if (ParsePadButtonTag(view.data() + offset, &padTagLength) >= 0) {
            offset += padTagLength;
            continue;
        }
        unsigned int codePoint = 0;
        size_t nextOffset = offset;
        if (!DecodeNextFontCodePoint(view, offset, codePoint, nextOffset)) {
            break;
        }
        if (codePoint != ' ' && codePoint != '\n') {
            ++count;
        }
        offset = nextOffset;
    }
    return count;
}

static String VisibleUnicodeCharacters(FFont* font, const char* text) {
    String visible;
    const std::string_view view(text != NULL ? text : "");
    for (size_t offset = 0; offset < view.size();) {
        if (view[offset] == '<') {
            const unsigned int tagLength = font->ParseMarkup(view.data(), static_cast<unsigned int>(offset), true);
            if (tagLength != 0) {
                offset += tagLength;
                continue;
            }
        }
        unsigned int padTagLength = 0;
        if (ParsePadButtonTag(view.data() + offset, &padTagLength) >= 0) {
            offset += padTagLength;
            continue;
        }
        const size_t start = offset;
        unsigned int codePoint = 0;
        size_t nextOffset = offset;
        if (!DecodeNextFontCodePoint(view, offset, codePoint, nextOffset)) {
            break;
        }
        if (codePoint != ' ' && codePoint != '\n') {
            const char replacement = '?';
            const size_t byteCount = nextOffset - start;
            const bool valid = Utf8::IsValid(view.substr(start, byteCount));
            const size_t appendLength = valid ? byteCount : 1;
            const int oldLength = visible.Length();
            visible.SetLength(oldLength + static_cast<int>(appendLength));
            if (valid) {
                memcpy(visible.m_chars + oldLength, view.data() + start, appendLength);
            } else {
                visible.m_chars[oldLength] = replacement;
            }
            visible.m_chars[oldLength + appendLength] = '\0';
        }
        offset = nextOffset;
    }
    return visible;
}

static float MeasureUnicodeText(FFont* font, const char* text, bool firstLineOnly) {
    const std::string_view view(text != NULL ? text : "");
    float widest = 0.0f;
    float width = 0.0f;
    for (size_t offset = 0; offset < view.size();) {
        if (view[offset] == '<') {
            const unsigned int tagLength = font->ParseMarkup(view.data(), static_cast<unsigned int>(offset), true);
            if (tagLength != 0) {
                offset += tagLength;
                continue;
            }
        }
        unsigned int padTagLength = 0;
        if (ParsePadButtonTag(view.data() + offset, &padTagLength) >= 0) {
            width += GetPadGlyphAdvance(font);
            offset += padTagLength;
            continue;
        }
        unsigned int codePoint = 0;
        size_t nextOffset = offset;
        if (!DecodeNextFontCodePoint(view, offset, codePoint, nextOffset)) {
            break;
        }
        if (codePoint == '\n') {
            if (firstLineOnly) {
                return width;
            }
            if (widest < width) {
                widest = width;
            }
            width = 0.0f;
        } else {
            FontGlyph* glyph = GetUnicodeGlyph(font, codePoint);
            width += glyph->width + font->m_spacing - glyph->overhang;
        }
        offset = nextOffset;
    }
    return widest < width ? width : widest;
}

static void BuildUnicodeFontText(FFont* font, NiPoint3 position, const char* text, int flags, FFontText* out,
                                 bool append, NiColorA colour) {
    const std::string_view view(text != NULL ? text : "");
    float left = position.x;
    float x = position.x;
    float top = position.z;
    font->m_textColor = colour;
    font->m_markupColor = colour;
    if (!append) {
        left = 0.5f;
        top = 0.0f;
    }

    const int horizontal = flags & FTF_LEFT;
    if (horizontal) {
        x = left;
    } else if (flags & FTF_RIGHT) {
        x = left - MeasureText(font, text, true);
    } else if (flags & FTF_CENTRED) {
        x = left - TruncateToPlaces(MeasureText(font, text, true) * 0.5f, 0);
    }
    if (flags & FTF_MIDDLE) {
        top = TruncateToPlaces(MeasureTextHeight(text, font) * 0.5f + top, 0);
    }
    if (!append) {
        out->m_lineTop = top + 0.5f;
        out->m_padGlyphCount = 0;
    }
    if (out->m_trailingSpaces > 0) {
        FontGlyph* space = GetUnicodeGlyph(font, ' ');
        if (space != NULL) {
            x += (space->width + font->m_spacing) * out->m_trailingSpaces;
        }
    }

    const float invWidth = 1.0f / font->m_textureWidth;
    const float invHeight = 1.0f / font->m_textureHeight;
    out->Reserve(font->CountGlyphs(text), append);
    for (size_t offset = 0; offset < view.size();) {
        if (view[offset] == '<') {
            const unsigned int tagLength = font->ParseMarkup(view.data(), static_cast<unsigned int>(offset), false);
            if (tagLength != 0) {
                offset += tagLength;
                continue;
            }
        }
        unsigned int padTagLength = 0;
        const int padButton = ParsePadButtonTag(view.data() + offset, &padTagLength);
        if (padButton >= 0) {
            out->m_trailingSpaces = 0;
            x = out->AddPadGlyph(padButton, x);
            offset += padTagLength;
            continue;
        }

        unsigned int codePoint = 0;
        size_t nextOffset = offset;
        if (!DecodeNextFontCodePoint(view, offset, codePoint, nextOffset)) {
            break;
        }
        FontGlyph* glyph = GetUnicodeGlyph(font, codePoint);
        if (codePoint == ' ') {
            out->m_trailingSpaces++;
        } else if (codePoint == '\n') {
            out->m_trailingSpaces = 0;
            out->m_lineTop -= font->m_lineHeight;
            if (horizontal) {
                x = left;
            } else if (flags & FTF_RIGHT) {
                x = left - MeasureText(font, view.data() + nextOffset, true);
            } else if (flags & FTF_CENTRED) {
                x = left - MeasureText(font, view.data() + nextOffset, true) * 0.5f;
            }
        } else {
            out->m_trailingSpaces = 0;
            const NiColorA* glyphColour =
                codePoint >= 0x20 && codePoint != 0x7f ? &font->m_markupColor : NULL;
            NiColorA white(1.0f, 1.0f, 1.0f, 1.0f);
            out->AddQuad(out->m_lineTop - glyph->baseline, x, glyph->width, font->m_lineHeight, glyph->v,
                         glyph->u, invWidth * glyph->width, invHeight * font->m_lineHeight,
                         glyphColour != NULL ? *glyphColour : white);
        }
        if (codePoint != '\n') {
            x += glyph->width + font->m_spacing - glyph->overhang;
        }
        offset = nextOffset;
    }
    out->UpdateGeometry();
    if (!append) {
        out->m_spRoot->SetTranslate(position);
    }
}

struct UnicodeFontWrapToken {
    size_t begin;
    size_t end;
    float advance;
    bool space;
    bool newline;
};

static float WrapUnicodeText(FFont* font, float width, const char* text, char* out) {
    if (out == NULL) {
        return 0.0f;
    }
    const std::string_view view(text != NULL ? text : "");
    std::vector<UnicodeFontWrapToken> tokens;
    tokens.reserve(view.size());

    for (size_t offset = 0; offset < view.size();) {
        const size_t begin = offset;
        if (view[offset] == '<') {
            const unsigned int tagLength = font->ParseMarkup(view.data(), static_cast<unsigned int>(offset), true);
            if (tagLength != 0) {
                offset += tagLength;
                tokens.push_back({begin, offset, 0.0f, false, false});
                continue;
            }
        }
        unsigned int padTagLength = 0;
        if (ParsePadButtonTag(view.data() + offset, &padTagLength) >= 0) {
            offset += padTagLength;
            tokens.push_back({begin, offset, GetPadGlyphAdvance(font), false, false});
            continue;
        }

        unsigned int codePoint = 0;
        size_t nextOffset = offset;
        if (!DecodeNextFontCodePoint(view, offset, codePoint, nextOffset)) {
            break;
        }
        const bool space = codePoint == ' ';
        const bool newline = codePoint == '\n';
        float advance = 0.0f;
        if (!newline) {
            FontGlyph* glyph = GetUnicodeGlyph(font, codePoint);
            advance = glyph->width + font->m_spacing - glyph->overhang;
        }
        tokens.push_back({begin, nextOffset, advance, space, newline});
        offset = nextOffset;
    }

    std::string wrapped;
    wrapped.reserve(view.size() + tokens.size() / 8);
    size_t lineStart = 0;
    size_t tokenIndex = 0;
    size_t lastSpace = static_cast<size_t>(-1);
    float lineWidth = 0.0f;
    float lines = 0.0f;

    while (tokenIndex < tokens.size()) {
        const UnicodeFontWrapToken& token = tokens[tokenIndex];
        if (token.newline) {
            if (token.begin > lineStart) {
                wrapped.append(view.data() + lineStart, token.begin - lineStart);
            }
            wrapped.push_back('\n');
            lineStart = token.end;
            ++lines;
            ++tokenIndex;
            lineWidth = 0.0f;
            lastSpace = static_cast<size_t>(-1);
            continue;
        }

        if (token.space) {
            lastSpace = tokenIndex;
        }
        if (width < lineWidth + token.advance && lastSpace != static_cast<size_t>(-1)) {
            const UnicodeFontWrapToken& breakToken = tokens[lastSpace];
            if (breakToken.begin > lineStart) {
                wrapped.append(view.data() + lineStart, breakToken.begin - lineStart);
            }
            wrapped.push_back('\n');
            lineStart = breakToken.end;
            ++lines;
            tokenIndex = lastSpace + 1;
            while (tokenIndex < tokens.size() && tokens[tokenIndex].space) {
                lineStart = tokens[tokenIndex].end;
                ++tokenIndex;
            }
            lineWidth = 0.0f;
            lastSpace = static_cast<size_t>(-1);
            continue;
        }

        lineWidth += token.advance;
        ++tokenIndex;
    }

    if (lineStart < view.size()) {
        wrapped.append(view.data() + lineStart, view.size() - lineStart);
    }
    memcpy(out, wrapped.data(), wrapped.size());
    out[wrapped.size()] = '\0';
    return font->m_lineHeight * lines;
}
#endif

// The blending of a font's texts: source alpha over destination (dest: ALPHA_INVSRCALPHA) or added to it (dest:
// ALPHA_ONE); texels of alpha 0 are not drawn.
static __forceinline void SetFontBlend(NiAlphaPropertyPtr& alpha, NiAlphaProperty::AlphaFunction dest) {
    alpha->SetAlphaBlending(true);
    alpha->SetSrcBlendMode(NiAlphaProperty::ALPHA_SRCALPHA);
    alpha->SetDestBlendMode(dest);
    alpha->SetAlphaTesting(true);
    alpha->SetTestMode(NiAlphaProperty::TEST_NOTEQUAL);
    alpha->SetNoSorter(false);
    alpha->SetTestRef(0);
}

// The characters of the fonts the game makes, in their images' order: the text fonts' (with the accented letters,
// the typographic marks and the button pictures 0x0e..0x11 and 0x01), and the menu font's.
static const char s_textFontCharacters[] =
    "!\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\xd7]^_`abcdefghijklmnopqrstuvwxyz{}~\\\xdf\xc0\xc1"
    "\xc2\xc3\xc4\xc5\xc6\xc7\xc8\xc9\xca\xcb\xcc\xcd\xce\xcf\xd0\xd1\xd2\xd3\xd4\xd5\xd6\xd8\xd9\xda\xdb\xdc\xdd\xde"
    "\x9f\xdf\xe0\xe1\xe2\xe3\xe4\xe5\xe6\xe7\xe8\xe9\xea\xeb\xec\xed\xee\xef\xf0\xf1\xf2\xf3\xf4\xf5\xf6\xf7\xf8\xf9"
    "\xfa\xfb\xfc\xfd\xfe\xff\xbf\xa1\xab\xbb\xb0\x8a\x8c\x8e\x9a\x9c\x9e\x99\xa9\xae\x0e\x0f\x10\x11\x01\x80\xa3\xa2"
    "\x94\x91\x93\x85\x92";
static const char s_menuFontCharacters[] =
    "!\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\xd7]^_`abcdefghijklmnopqrstuvwxyz{}~\x0e\x0f\x10\x11"
    "\x01";

void CreateFontFiles() {
    FFont* font = new FFont;
    String chars;
    WideString wideChars;
    chars = s_textFontCharacters;
    wideChars.AssignNarrow(chars.m_chars, 0, chars.m_chars != NULL ? (int)strlen(chars.m_chars) : 0);
    font->CreateFromImage("capt kidd 30pt.tga", wideChars.m_chars, true);
    font->CreateFromImage("NewFontWithButtons_67.tga", wideChars.m_chars, true);
    font->CreateFromImage("NewFontWithButtons_75.tga", wideChars.m_chars, true);
    font->CreateFromImage("NewFontWithButtons_100.tga", wideChars.m_chars, true);
    font->CreateFromImage("NewFontWithButtons_120.tga", wideChars.m_chars, true);
    font->CreateFromImage("NewFontWithButtons_150.tga", wideChars.m_chars, true);
    chars = s_menuFontCharacters;
    wideChars.AssignNarrow(chars.m_chars, 0, chars.m_chars != NULL ? (int)strlen(chars.m_chars) : 0);
    font->CreateFromImage("PiratesXMenuFontGold3.tga", wideChars.m_chars, true);
    delete font;
}

FFont::FFont() {
    m_pNext = g_pFontList;
    g_pFontList = this;
    m_path = NULL;
    m_defaultColor = NiColorA::WHITE;
    m_pkGeometryGroup = NULL;
#ifdef PIRATES_MODERN
    m_glyphMap = NULL;
    m_glyphs = NULL;
    m_lineHeight = 0.0f;
    m_textureWidth = 0;
    m_textureHeight = 0;
    m_spacing = 1.0f;
    m_unicodeFont = false;
    m_loaded = false;
#endif
}

FFont::~FFont() {
    if (g_pFontList != NULL) {
        FFont** link = &g_pFontList;
        while (*link != this) {
            link = &(*link)->m_pNext;
            if (*link == NULL) {
                break;
            }
        }
        if (*link != NULL) {
            *link = (*link)->m_pNext;
        }
    }
    m_spTexture = NULL;
    m_spTexturing = NULL;
    m_spVertexColor = NULL;
    m_spAlpha[0] = NULL;
    m_spAlpha[1] = NULL;
    if (m_path != NULL) {
#ifdef PIRATES_BUGFIX
        // made with new[]
        delete[] m_path;
#else
        delete m_path;
#endif
        m_path = NULL;
    }
    if (m_pkGeometryGroup != NULL) {
        m_pkGeometryGroup = NULL;
    }
    if (m_glyphs != NULL) {
        delete[] m_glyphs;
        m_glyphs = NULL;
    }
    if (m_glyphMap != NULL) {
        delete m_glyphMap;
        m_glyphMap = NULL;
    }
}

bool FFont::IsNamed(const char* name) const {
    const char* path = m_path;
    if (path == NULL) {
        return false;
    }
    if (name == NULL || _stricmp(path, name) == 0) {
        return true;
    }
    const char* slash = strrchr(path, '/');
    const char* backslash = strrchr(path, '\\');
    if (backslash < slash) {
        path = slash + 1;
    }
    if (backslash > slash) {
        path = backslash + 1;
    }
    return _strnicmp(path, name, strlen(name)) == 0;
}

void FFont::CreateFromImage(const char* imagePath, const wchar_t* chars, bool save) {
    NiTexture::FormatPrefs prefs;
    prefs.m_ePixelLayout = NiTexture::FormatPrefs::TRUE_COLOR_32;
    prefs.m_eAlphaFmt = NiTexture::FormatPrefs::SMOOTH;
    prefs.m_eMipMapped = NiTexture::FormatPrefs::YES;
    m_spTexture = NiSourceTexture::Create(imagePath, prefs);
    const char* name = SkipDirectory(imagePath);
    m_path = new char[strlen(name) + 1];
    strcpy(m_path, name);
    m_spTexturing = new NiTexturingProperty;
    m_spTexturing->SetBaseTexture(m_spTexture);
    m_spTexturing->SetBaseFilterMode(NiTexturingProperty::FILTER_TRILERP);
    m_spVertexColor = new NiVertexColorProperty;
    m_spVertexColor->SetSourceMode(NiVertexColorProperty::SOURCE_EMISSIVE);
    m_spVertexColor->SetLightingMode(NiVertexColorProperty::LIGHTING_E);
    m_spAlpha[0] = new NiAlphaProperty;
    SetFontBlend(m_spAlpha[0], NiAlphaProperty::ALPHA_INVSRCALPHA);
    m_spAlpha[1] = new NiAlphaProperty;
    SetFontBlend(m_spAlpha[1], NiAlphaProperty::ALPHA_ONE);
    ReadGlyphs(chars, save);
    m_spacing = 1.0f;
#ifdef PIRATES_MODERN
    m_unicodeFont = false;
    m_loaded = m_spTexture != NULL && m_glyphMap != NULL;
#endif
}

#ifdef PIRATES_MODERN
// A denser copy of a font's texture (pirates64_assets\fonts\<name>_hd.dds beside the exe, made from the original by
// tools/assets/font_hires.py): every glyph at the same place in a texture a whole number of times the original's
// size, with its mipmaps (at 1024 x 768 the text is drawn at a quarter of the copy's size or less). The .fnt's u, v
// are fractions of the texture and hold for both. NULL when there is none or it is not such a copy of a madeWidth x
// madeHeight texture.
static NiSourceTexture* LoadSharperFontTexture(const char* fontName, unsigned int madeWidth,
                                                   unsigned int madeHeight, bool unicodeFont) {
    static const char folder[] = "pirates64_assets\\fonts\\";
    static const char suffix[] = "_hd.dds";
    static const char unicodeSuffix[] = "_ufnt";
    char path[256];
    const char* extension = strrchr(fontName, '.');
    size_t stemLength = extension != NULL ? (size_t)(extension - fontName) : strlen(fontName);
    size_t extraLength = unicodeFont ? sizeof(unicodeSuffix) - 1 : 0;
    if (stemLength == 0 || sizeof(folder) - 1 + stemLength + extraLength + sizeof(suffix) > sizeof(path) ||
        madeWidth == 0 || madeHeight == 0) {
        return NULL;
    }
    // Russian ships its own glyph maps and original atlases. Do not pair them with the generic GOG HD
    // atlases: their glyph positions differ. A Russian HD copy may be installed under the same virtual path in
    // localization/ru/pirates64_assets/fonts/ when generated.
    if (g_textFormatter.m_language == LANGUAGE_RUSSIAN) {
        char localizedPath[512];
        sprintf(localizedPath, "localization\\ru\\%s%.*s%s%s", folder, (int)stemLength, fontName,
                unicodeFont ? unicodeSuffix : "", suffix);
        if (!DoesPathExist(localizedPath)) {
            return NULL;
        }
    }
    sprintf(path, "%s%.*s%s%s", folder, (int)stemLength, fontName,
            unicodeFont ? unicodeSuffix : "", suffix);
    if (!AssetExists(path)) {
        return NULL;
    }
    NiTexture::FormatPrefs prefs;
    prefs.m_ePixelLayout = NiTexture::FormatPrefs::TRUE_COLOR_32;
    prefs.m_eMipMapped = NiTexture::FormatPrefs::YES;
    prefs.m_eAlphaFmt = NiTexture::FormatPrefs::SMOOTH;
    NiSourceTexture* texture = static_cast<NiSourceTexture*>(LoadTexture(path, &prefs));
    if (texture == NULL) {
        return NULL;
    }
    unsigned int width = texture->GetWidth();
    unsigned int height = texture->GetHeight();
    if (width < madeWidth || width % madeWidth != 0 || height % madeHeight != 0 ||
        width / madeWidth != height / madeHeight) {
        return NULL;
    }
    return texture;
}
#endif

// The .fnt: the character count n, the n characters (UTF-16), the texture's width and height and the line height
// as it was made, then n + 1 FontGlyphs (the last the space).
#ifdef PIRATES_MODERN
bool FFont::Load(const char* path) {
    if (path == NULL) {
        return false;
    }

    const char* requestedName = SkipDirectory(path);
    char selectedPath[512];
    const size_t pathLength = strlen(path);
    if (pathLength >= sizeof(selectedPath)) {
        return false;
    }
    memcpy(selectedPath, path, pathLength + 1);

    const char* descriptorName = SkipDirectory(selectedPath);
    const char* descriptorExtension = strrchr(descriptorName, '.');
    const bool unicodeFile = descriptorExtension != NULL && _stricmp(descriptorExtension, ".ufnt") == 0;

    const auto clearLoadedData = [this]() {
        if (m_glyphs != NULL) {
            delete[] m_glyphs;
            m_glyphs = NULL;
        }
        if (m_glyphMap != NULL) {
            delete m_glyphMap;
            m_glyphMap = NULL;
        }
        m_spTexture = NULL;
        m_spTexturing = NULL;
        m_spVertexColor = NULL;
        m_spAlpha[0] = NULL;
        m_spAlpha[1] = NULL;
        if (m_path != NULL) {
            delete[] m_path;
            m_path = NULL;
        }
        m_lineHeight = 0.0f;
        m_textureWidth = 0;
        m_textureHeight = 0;
        m_spacing = 1.0f;
        m_unicodeFont = false;
        m_loaded = false;
    };

    const auto setRequestedName = [this, requestedName]() {
        if (m_path != NULL) {
            delete[] m_path;
        }
        m_path = new char[strlen(requestedName) + 1];
        strcpy(m_path, requestedName);
    };

    const auto tryLegacyFallback = [this, path, requestedName, unicodeFile, &clearLoadedData,
                                    &setRequestedName]() -> bool {
        clearLoadedData();
        if (!unicodeFile) {
            return false;
        }

        const char* extension = strrchr(path, '.');
        if (extension == NULL || _stricmp(extension, ".ufnt") != 0) {
            return false;
        }
        size_t stemLength = static_cast<size_t>(extension - path);
        static const char pairedFontSuffix[] = "_unicode";
        const size_t pairedFontSuffixLength = sizeof(pairedFontSuffix) - 1;
        if (stemLength >= pairedFontSuffixLength &&
            memcmp(path + stemLength - pairedFontSuffixLength, pairedFontSuffix, pairedFontSuffixLength) == 0) {
            stemLength -= pairedFontSuffixLength;
        }
        char fallbackPath[512];
        if (stemLength + sizeof(".fnt") > sizeof(fallbackPath)) {
            return false;
        }
        memcpy(fallbackPath, path, stemLength);
        strcpy(fallbackPath + stemLength, ".fnt");

        if (Load(fallbackPath)) {
            setRequestedName();
            return true;
        }
        if (_stricmp(fallbackPath, "newfontwithbuttons_150.fnt") != 0 &&
            Load("newfontwithbuttons_150.fnt")) {
            setRequestedName();
            return true;
        }
        clearLoadedData();
        return false;
    };

    clearLoadedData();

    char fullPath[512];
    if (strrchr(selectedPath, '\\') == NULL && strrchr(selectedPath, '/') == NULL) {
        if (strlen(selectedPath) >= sizeof(fullPath)) {
            return tryLegacyFallback();
        }
        strcpy(fullPath, selectedPath);
        for (unsigned int i = 0; i < g_assetSearchDirCount; i++) {
            sprintf(fullPath, "%s%s", g_assetSearchDirs[i], selectedPath);
            if (AssetExists(fullPath)) {
                break;
            }
        }
    } else {
        strcpy(fullPath, selectedPath);
    }

    AssetStream file;
    if (file.Open(fullPath, FM_Read, FF_None, 0x8000) != FR_Ok) {
        if (tryLegacyFallback()) {
            return true;
        }
        String message;
        message.InitFormat("Unable to load font %s", requestedName);
        NiMessageBox(message.m_chars, "Error", NULL);
        return false;
    }

    unsigned int madeWidth = 0;
    unsigned int madeHeight = 0;
    NiSourceTexture* sharper = NULL;

    if (unicodeFile) {
        const DWORD length = file.GetLength();
        const std::size_t maximumSize = UnicodeFontFormat::kHeaderSize +
            static_cast<std::size_t>(UnicodeFontFormat::kMaxGlyphCount) * UnicodeFontFormat::kRecordSize;
        if (length < UnicodeFontFormat::kHeaderSize || length > maximumSize) {
            file.Close();
            if (tryLegacyFallback()) {
                return true;
            }
            String message;
            message.InitFormat("Invalid Unicode font file %s", requestedName);
            NiMessageBox(message.m_chars, "Error", NULL);
            return false;
        }

        std::vector<std::uint8_t> bytes(static_cast<std::size_t>(length));
        const DWORD read = file.AssetStream::Read(bytes.data(), length);
        file.Close();
        UnicodeFontFormat::FontData decoded;
        if (read != length || !UnicodeFontFormat::Decode(bytes.data(), bytes.size(), decoded)) {
            if (tryLegacyFallback()) {
                return true;
            }
            String message;
            message.InitFormat("Invalid Unicode font file %s", requestedName);
            NiMessageBox(message.m_chars, "Error", NULL);
            return false;
        }

        m_textureWidth = decoded.textureWidth;
        m_textureHeight = decoded.textureHeight;
        madeWidth = decoded.textureWidth;
        madeHeight = decoded.textureHeight;
        m_lineHeight = decoded.lineHeight;
        m_glyphs = new FontGlyph[decoded.glyphs.size()];
        m_glyphMap = new FontGlyphMap(FONT_GLYPH_HASH_SIZE);
        for (std::size_t i = 0; i < decoded.glyphs.size(); ++i) {
            const UnicodeFontFormat::GlyphRecord& record = decoded.glyphs[i];
            FontGlyph& glyph = m_glyphs[i];
            glyph.u = record.u;
            glyph.v = record.v;
            glyph.width = record.width;
            glyph.uWidth = record.uWidth;
            glyph.baseline = record.baseline;
            glyph.overhang = record.overhang;
            m_glyphMap->SetAt(record.codePoint, &glyph);
        }
        m_unicodeFont = true;
    } else {
        DWORD length = file.GetLength();
        unsigned int count = 0;
        if (length < 4 || file.AssetStream::Read(&count, 4) != 4 ||
            count < 2 || count > UnicodeFontFormat::kMaxGlyphCount) {
            file.Close();
            String message;
            message.InitFormat("Invalid font file %s", requestedName);
            NiMessageBox(message.m_chars, "Error", NULL);
            return false;
        }
        const std::size_t expectedLength = 4 + static_cast<std::size_t>(count) * 2 + 12 +
            (static_cast<std::size_t>(count) + 1) * sizeof(FontGlyph);
        if (length != expectedLength) {
            file.Close();
            String message;
            message.InitFormat("Invalid font file %s", requestedName);
            NiMessageBox(message.m_chars, "Error", NULL);
            return false;
        }

        wchar_t* chars = new wchar_t[count + 1];
        m_glyphs = new FontGlyph[count + 1];
        const DWORD charBytes = count * sizeof(wchar_t);
        const DWORD glyphBytes = (count + 1) * sizeof(FontGlyph);
        if (file.AssetStream::Read(chars, charBytes) != charBytes ||
            file.AssetStream::Read(&madeWidth, 4) != 4 ||
            file.AssetStream::Read(&madeHeight, 4) != 4 ||
            file.AssetStream::Read(&m_lineHeight, 4) != 4 ||
            file.AssetStream::Read(m_glyphs, glyphBytes) != glyphBytes) {
            delete[] chars;
            file.Close();
            if (tryLegacyFallback()) {
                return true;
            }
            String message;
            message.InitFormat("Invalid font file %s", requestedName);
            NiMessageBox(message.m_chars, "Error", NULL);
            return false;
        }
        file.Close();
        chars[count] = 0;

        m_textureWidth = madeWidth;
        m_textureHeight = madeHeight;
        m_glyphMap = new FontGlyphMap(FONT_GLYPH_HASH_SIZE);
        for (unsigned int i = 0; i < count; i++) {
            m_glyphMap->SetAt(static_cast<unsigned int>(chars[i]), &m_glyphs[i]);
        }
        m_glyphMap->SetAt(' ', &m_glyphs[count]);
        delete[] chars;
        m_unicodeFont = false;
    }

    char texturePath[512];
    const size_t descriptorLength = strlen(descriptorName);
    const size_t descriptorStemLength = descriptorExtension != NULL
        ? static_cast<size_t>(descriptorExtension - descriptorName) : descriptorLength;
    const char* textureSuffix = unicodeFile ? "_ufnt.dds" : ".dds";
    if (descriptorStemLength + strlen(textureSuffix) >= sizeof(texturePath)) {
        if (tryLegacyFallback()) {
            return true;
        }
        return false;
    }
    memcpy(texturePath, descriptorName, descriptorStemLength);
    strcpy(texturePath + descriptorStemLength, textureSuffix);

    sharper = LoadSharperFontTexture(descriptorName, madeWidth, madeHeight, unicodeFile);
    if (sharper != NULL) {
        m_spTexture = sharper;
        m_textureWidth = madeWidth;
        m_textureHeight = madeHeight;
    } else {
        if (!AssetExists(texturePath)) {
            char* textureExtension = strrchr(texturePath, '.');
            if (textureExtension != NULL) {
                strcpy(textureExtension, ".tga");
            }
        }
        m_spTexture = static_cast<NiSourceTexture*>(LoadTexture(texturePath, NULL));
        if (m_spTexture == NULL) {
            if (tryLegacyFallback()) {
                return true;
            }
            String message;
            message.InitFormat("Missing font texture %s", texturePath);
            NiMessageBox(message.m_chars, "Error", NULL);
            return false;
        }

        if (unicodeFile) {
            if (m_spTexture->GetWidth() != madeWidth || m_spTexture->GetHeight() != madeHeight) {
                if (tryLegacyFallback()) {
                    return true;
                }
                String message;
                message.InitFormat("Unicode font texture size does not match %s", requestedName);
                NiMessageBox(message.m_chars, "Error", NULL);
                return false;
            }
        } else {
            // Preserve the legacy loader's texture-derived layout dimensions.
            m_textureHeight = m_spTexture->GetHeight();
            m_textureWidth = m_spTexture->GetWidth();
        }
    }

    m_spTexturing = new NiTexturingProperty;
    m_spTexturing->SetBaseTexture(m_spTexture);
    m_spTexturing->SetBaseFilterMode(sharper != NULL ? NiTexturingProperty::FILTER_TRILERP_ALWAYS
                                                     : NiTexturingProperty::FILTER_TRILERP);
    m_spVertexColor = new NiVertexColorProperty;
    m_spVertexColor->SetSourceMode(NiVertexColorProperty::SOURCE_EMISSIVE);
    m_spVertexColor->SetLightingMode(NiVertexColorProperty::LIGHTING_E);
    m_spAlpha[0] = new NiAlphaProperty;
    SetFontBlend(m_spAlpha[0], NiAlphaProperty::ALPHA_INVSRCALPHA);
    m_spAlpha[1] = new NiAlphaProperty;
    SetFontBlend(m_spAlpha[1], NiAlphaProperty::ALPHA_ONE);

    m_path = new char[strlen(requestedName) + 1];
    strcpy(m_path, requestedName);
    m_spacing = 1.0f;
    m_loaded = true;
    return true;
}
#else
void FFont::Load(const char* path) {
    char fullPath[512];
    if (strrchr(path, '\\') == NULL && strrchr(path, '/') == NULL) {
        m_path = new char[strlen(path) + 1];
        strcpy(m_path, path);
        strcpy(fullPath, path);
        for (unsigned int i = 0; i < g_assetSearchDirCount; i++) {
            sprintf(fullPath, "%s%s", g_assetSearchDirs[i], path);
            if (AssetExists(fullPath)) {
                break;
            }
        }
    } else {
        strcpy(fullPath, path);
        path = SkipDirectory(path);
        m_path = new char[strlen(path) + 1];
        strcpy(m_path, path);
    }

    AssetStream file;
    file.Open(fullPath, FM_Read, FF_None, 0x8000);
    unsigned int count;
    file.AssetStream::Read(&count, 4);
    wchar_t* chars = new wchar_t[count + 1];
    file.AssetStream::Read(chars, count * sizeof(wchar_t));
    m_glyphs = new FontGlyph[count + 1];
    chars[count] = 0;
    unsigned int madeWidth;
    unsigned int madeHeight;
    file.AssetStream::Read(&madeWidth, 4);
    file.AssetStream::Read(&madeHeight, 4);
    file.AssetStream::Read(&m_lineHeight, 4);
    file.AssetStream::Read(m_glyphs, (count + 1) * sizeof(FontGlyph));
    file.Close();

    m_glyphMap = new FontGlyphMap(FONT_GLYPH_HASH_SIZE);
    for (unsigned int i = 0; i < count; i++) {
        m_glyphMap->SetAt(chars[i], &m_glyphs[i]);
    }
    m_glyphMap->SetAt(' ', &m_glyphs[count]);

    char texturePath[256];
    strcpy(texturePath, path);
    size_t length = strlen(texturePath);
#ifdef PIRATES_MODERN
    // Sharp text: our denser copy of the texture when there is one. The glyphs' sizes stay the .fnt's, in the
    // original texture's pixels, so the layout is the original's to the bit; only the texels are finer.
    NiSourceTexture* sharper = LoadSharperFontTexture(texturePath, madeWidth, madeHeight);
    if (sharper != NULL) {
        m_spTexture = sharper;
        m_textureWidth = madeWidth;
        m_textureHeight = madeHeight;
    } else
#endif
    {
        strcpy(&texturePath[length - 3], "dds");
        if (!AssetExists(texturePath)) {
            strcpy(&texturePath[length - 3], "tga");
        }
        m_spTexture = static_cast<NiSourceTexture*>(LoadTexture(texturePath, NULL));
        m_textureHeight = m_spTexture->GetHeight();
        m_textureWidth = m_spTexture->GetWidth();
    }
    m_spTexturing = new NiTexturingProperty;
    m_spTexturing->SetBaseTexture(m_spTexture);
#ifdef PIRATES_MODERN
    // Sharp text: the denser copy is drawn at a quarter of its size or less and needs its mipmaps whatever the
    // Texture Filtering setting (Bilinear remaps FILTER_TRILERP's mip filter).
    m_spTexturing->SetBaseFilterMode(sharper != NULL ? NiTexturingProperty::FILTER_TRILERP_ALWAYS
                                                     : NiTexturingProperty::FILTER_TRILERP);
#else
    m_spTexturing->SetBaseFilterMode(NiTexturingProperty::FILTER_TRILERP);
#endif
    m_spVertexColor = new NiVertexColorProperty;
    m_spVertexColor->SetSourceMode(NiVertexColorProperty::SOURCE_EMISSIVE);
    m_spVertexColor->SetLightingMode(NiVertexColorProperty::LIGHTING_E);
    m_spAlpha[0] = new NiAlphaProperty;
    SetFontBlend(m_spAlpha[0], NiAlphaProperty::ALPHA_INVSRCALPHA);
    m_spAlpha[1] = new NiAlphaProperty;
    SetFontBlend(m_spAlpha[1], NiAlphaProperty::ALPHA_ONE);
    if (chars != NULL) {
        delete[] chars;
    }
    m_spacing = 1.0f;
}

#endif

FFontText* CreateFontText(FFont* font, NiPoint3 position, const char* text, int flags, NiColorA colour) {
#ifdef PIRATES_MODERN
    if (font == NULL || !font->IsLoaded()) {
        font = g_pFontList;
        while (font != NULL && !font->IsLoaded()) {
            font = font->m_pNext;
        }
        if (font == NULL) {
            return NULL;
        }
    }
#endif
    if (colour.r == -1.0f && colour.g == -1.0f && colour.b == -1.0f && colour.a == -1.0f) {
        colour = font->m_defaultColor;
    }
    FFontText* drawn = new FFontText(font, flags, colour);
    BuildFontText(font, position, text, flags, drawn, false, colour);
    return drawn;
}

void FFontText::Append(const char* text, NiColorA colour) {
    const NiPoint3& end = m_positions[(m_quadsUsed - 1) * 4 + 3];
    NiPoint3 position(end.x + m_font->m_spacing, end.y, end.z);
    BuildFontText(m_font, position, text, FTF_LEFT, this, true, colour);
}

void BuildFontText(FFont* font, NiPoint3 position, const char* text, int flags, FFontText* out, bool append,
                   NiColorA colour) {
#ifdef PIRATES_MODERN
    if (font == NULL || out == NULL || !font->IsLoaded()) {
        return;
    }
    if (font->UsesUtf8Text(text)) {
        BuildUnicodeFontText(font, position, text, flags, out, append, colour);
        return;
    }
#endif

    float left = position.x;
    float x = position.x;
    float top = position.z;
    font->m_textColor = colour;
    font->m_markupColor = colour;
    if (!append) {
        left = 0.5f;
        top = 0.0f;
    }
    unsigned int length = strlen(text);
    int horizontal = flags & FTF_LEFT;
    if (horizontal) {
        x = left;
    } else if (flags & FTF_RIGHT) {
        x = left - MeasureText(font, text, true);
    } else if (flags & FTF_CENTRED) {
        x = left - TruncateToPlaces(MeasureText(font, text, true) * 0.5f, 0);
    }
    if (flags & FTF_MIDDLE) {
        top = TruncateToPlaces(MeasureTextHeight(text, font) * 0.5f + top, 0);
    }
    if (!append) {
        out->m_lineTop = top + 0.5f;
#ifdef PIRATES_MODERN
        out->m_padGlyphCount = 0;
#endif
    }
    if (out->m_trailingSpaces > 0) {
#ifdef PIRATES_BUGFIX
        // the space's glyph, not the glyph of the font's 33rd character
        x += (font->GetGlyph(' ')->width + font->m_spacing) * out->m_trailingSpaces;
#else
        x += (font->m_glyphs[' '].width + font->m_spacing) * out->m_trailingSpaces;
#endif
    }
    float invWidth = 1.0f / font->m_textureWidth;
    float invHeight = 1.0f / font->m_textureHeight;
    out->Reserve(font->CountGlyphs(text), append);
    for (unsigned int i = 0; i < length; i++) {
        if (text[i] == '<') {
            i += font->ParseMarkup(text, i, false);
            if (i >= length) {
                break;
            }
        }
#ifdef PIRATES_MODERN
        // A pad button's tag (ui/PadGlyphs.h), also right after another tag: its glyph's room, drawn by DrawHudText.
        unsigned int padTagLength;
        int padButton = ParsePadButtonTag(text + i, &padTagLength);
        if (padButton >= 0) {
            out->m_trailingSpaces = 0;
            x = out->AddPadGlyph(padButton, x);
            i += padTagLength - 1;
            continue;
        }
#endif
        char c = text[i];
        FontGlyph* glyph = font->GetGlyph(c);
        if (c != ' ' && c != '\n' && glyph == NULL && font->GetGlyph(c) == NULL) {
            c = '?';
            glyph = font->GetGlyph(c);
        }
        if (c == ' ') {
            out->m_trailingSpaces++;
        } else if (c != '\n') {
            out->m_trailingSpaces = 0;
            NiColorA white;
            const NiColorA* glyphColour;
            if (IsCharacterIn(c) && IsPrintableTextCharacter(c)) {
                glyphColour = &font->m_markupColor;
            } else {
                white = NiColorA(1.0f, 1.0f, 1.0f, 1.0f);
                glyphColour = &white;
            }
            out->AddQuad(out->m_lineTop - glyph->baseline, x, glyph->width, font->m_lineHeight, glyph->v, glyph->u,
                         invWidth * glyph->width, invHeight * font->m_lineHeight, *glyphColour);
        }
        if (c == '\n') {
            out->m_lineTop -= font->m_lineHeight;
            if (horizontal) {
                x = left;
            } else if (flags & FTF_RIGHT) {
                x = left - MeasureText(font, text + i + 1, true);
            } else if (flags & FTF_CENTRED) {
                x = left - MeasureText(font, text + i + 1, true) * 0.5f;
            }
        } else {
            x = glyph->width + font->m_spacing - glyph->overhang + x;
        }
    }
    out->UpdateGeometry();
    if (!append) {
        out->m_spRoot->SetTranslate(position);
    }
}

float MeasureText(FFont* font, const char* text, bool firstLineOnly) {
#ifdef PIRATES_MODERN
    if (font == NULL || !font->IsLoaded()) {
        return 0.0f;
    }
    if (font->UsesUtf8Text(text)) {
        return MeasureUnicodeText(font, text, firstLineOnly);
    }
#endif

    float widest = 0.0f;
    float width = 0.0f;
    unsigned int length = strlen(text);
    for (unsigned int i = 0; i < length; i++) {
        if (text[i] == '<') {
            i += font->ParseMarkup(text, i, true);
            if (i >= length) {
                break;
            }
        }
#ifdef PIRATES_MODERN
        // A pad button's glyph (ui/PadGlyphs.h).
        unsigned int padTagLength;
        if (ParsePadButtonTag(text + i, &padTagLength) >= 0) {
            width += GetPadGlyphAdvance(font);
            i += padTagLength - 1;
            continue;
        }
#endif
        char c = text[i];
        if (c == '\n') {
            if (firstLineOnly) {
                return width;
            }
            if (widest < width) {
                widest = width;
            }
            width = 0.0f;
        } else {
            FontGlyph* glyph = font->GetGlyph(c);
            if (text[i] != ' ' && text[i] != '\n' && glyph == NULL && font->GetGlyph(text[i]) == NULL) {
                glyph = font->GetGlyph('?');
            }
            width = glyph->width + font->m_spacing - glyph->overhang + width;
        }
    }
    if (widest < width) {
        widest = width;
    }
    return widest;
}

float MeasureTextHeight(const char* text, FFont* font) {
#ifdef PIRATES_MODERN
    if (font == NULL || !font->IsLoaded()) {
        return 0.0f;
    }
#endif
    if (text == NULL) {
        return font->m_lineHeight;
    }
    float height = font->m_lineHeight;
    int length = strlen(text);
    for (int i = 0; i < length; i++) {
        if (text[i] == '\n') {
            height += font->m_lineHeight;
        }
    }
    return height;
}

float WrapText(FFont* font, float width, const char* text, char* out) {
#ifdef PIRATES_MODERN
    if (font == NULL || !font->IsLoaded()) {
        if (out != NULL && text != NULL) {
            strcpy(out, text);
        }
        return 0.0f;
    }
    if (font->UsesUtf8Text(text)) {
        return WrapUnicodeText(font, width, text, out);
    }
#endif

    float lineWidth = 0.0f;
    unsigned int length = strlen(text);
    int outPos = 0;
    int lineStart = 0;
    size_t lineLength = 0;
    unsigned int lastBreak = 0;
    float lines = 0.0f;
    for (unsigned int i = 0; i < length; i++, lineLength++) {
        if (text[i] == '<') {
            unsigned int tagLength = font->ParseMarkup(text, i, true);
            i += tagLength;
            lineLength += tagLength;
            if (i >= length) {
                break;
            }
        }
        if (text[i] == '\n') {
            lineWidth = 0.0f;
            lines += 1.0f;
            continue;
        }
#ifdef PIRATES_MODERN
        // A pad button's glyph (ui/PadGlyphs.h): its room, then i on the tag's '>', which no line breaks at.
        unsigned int padTagLength;
        if (ParsePadButtonTag(text + i, &padTagLength) >= 0) {
            lineWidth += GetPadGlyphAdvance(font);
            i += padTagLength - 1;
            lineLength += padTagLength - 1;
        } else
#endif
        {
            FontGlyph* glyph = font->GetGlyph(text[i]);
            if (text[i] != ' ' && text[i] != '\n' && glyph == NULL && font->GetGlyph(text[i]) == NULL) {
                glyph = font->GetGlyph('?');
            }
            lineWidth = glyph->width + font->m_spacing - glyph->overhang + lineWidth;
        }
        if (width < lineWidth) {
            while (text[i] != ' ') {
                i--;
                lineLength--;
                if (i == 0) {
                    break;
                }
            }
            if (i == lastBreak) {
                break;
            }
            lastBreak = i;
            strncpy(out + outPos, text + lineStart, lineLength);
            lines += 1.0f;
            lineStart += lineLength;
            out[outPos + lineLength] = '\n';
            outPos += lineLength + 1;
            lineLength = 0;
            lineWidth = 0.0f;
            if (text[lineStart] == ' ') {
                lineStart++;
            }
        }
    }
    strcpy(out + outPos, text + lineStart);
    return font->m_lineHeight * lines;
}

// Whether the column x of the glyph row from row (height pixels) is a gap between glyphs: separator and marker
// pixels only. Reads the markers into baseline (reset first) and overhang.
static __declspec(noinline) bool IsGapColumn(const unsigned int* pixels, unsigned int x, unsigned int row,
                                             unsigned int height, unsigned int pitch, unsigned int* baseline,
                                             unsigned int* overhang) {
    *baseline = 0;
    unsigned int stride = pitch / 4;
    const unsigned int* pixel = pixels + stride * row + x;
    for (unsigned int y = row; y < row + height; y++, pixel += stride) {
        unsigned int colour = *pixel;
        bool marker = false;
        if ((colour & FONT_MARKER_MASK) == FONT_MARKER_MASK) {
            unsigned int green = (colour >> 8) & 0xff;
            if (green < FONT_MAX_OVERHANG && green > 0) {
                *overhang = green;
                marker = true;
            }
        }
        if (colour == FONT_BASELINE_MARKER) {
            *baseline = row - y + height - 2;
        } else if (!marker && colour != FONT_SEPARATOR) {
            return false;
        }
    }
    return true;
}

// The first row after the next separator row from row, if it has glyph pixels; FONT_NO_ROW if it does not or the
// image ends.
static __declspec(noinline) unsigned int FindGlyphRow(const unsigned int* pixels, unsigned int height,
                                                      unsigned int row, unsigned int pitch, unsigned int width) {
    unsigned int stride = pitch / 4;
    const unsigned int* line = pixels + stride * row;
    bool separator;
    do {
        if (row >= height) {
            break;
        }
        separator = true;
        for (unsigned int x = 0; x < width; x++) {
            if (line[x] != FONT_SEPARATOR) {
                separator = false;
                break;
            }
        }
        row++;
        line += stride;
    } while (!separator);
    bool empty = true;
    if (row < height && width != 0) {
        const unsigned int* pixel = pixels + stride * row;
        for (unsigned int x = width; x != 0; x--, pixel++) {
            if (*pixel != FONT_SEPARATOR) {
                empty = false;
            }
        }
        if (!empty) {
            return row;
        }
    }
    return FONT_NO_ROW;
}

void FFont::ReadGlyphs(const wchar_t* chars, bool save) {
    unsigned int x = 0;
    unsigned int row = 0;
    unsigned int count = wcslen(chars);
    m_glyphs = new FontGlyph[count + 1];
    m_glyphMap = new FontGlyphMap(FONT_GLYPH_HASH_SIZE);
    for (unsigned int i = 0; i < count; i++) {
        m_glyphMap->SetAt(chars[i], &m_glyphs[i]);
    }
    m_glyphMap->SetAt(' ', &m_glyphs[count]);
    m_spTexture->LoadPixelDataFromFile();
    NiPixelData* pixelData = m_spTexture->GetSourcePixelData();
    if (pixelData == NULL) {
        String message;
        message.InitFormat("Missing font file %s", m_path);
        NiMessageBox(message.m_chars, "Error", NULL);
        return;
    }
    m_textureHeight = pixelData->GetHeight();
    m_textureWidth = pixelData->GetWidth();
    unsigned int pitch = pixelData->GetPixelStride() * m_textureWidth;
    const unsigned int* pixels = reinterpret_cast<const unsigned int*>(pixelData->GetPixels());
    unsigned int glyphHeight = FindGlyphRow(pixels, m_textureHeight, 0, pitch, m_textureWidth);
    m_lineHeight = (float)glyphHeight;
    bool done = false;
    float invWidth = 1.0f / m_textureWidth;
    float invHeight = 1.0f / m_textureHeight;
    char text[512];
    for (unsigned int i = 0; i < count && !done; i++) {
        FontGlyph* glyph = NULL;
        m_glyphMap->GetAt(chars[i], glyph);
        glyph->width = 0.0f;
        glyph->uWidth = 0.0f;
        glyph->u = x * invWidth;
        glyph->v = row * invHeight;
        unsigned int baseline;
        unsigned int overhang = 0;
        while (!IsGapColumn(pixels, x, row, glyphHeight, pitch, &baseline, &overhang)) {
            glyph->width += 1.0f;
            x++;
            glyph->uWidth = invWidth + glyph->uWidth;
        }
        glyph->baseline = (float)baseline;
        glyph->overhang = (float)overhang;
        x++;
        if (x >= m_textureWidth || IsGapColumn(pixels, x, row, glyphHeight, pitch, &baseline, &overhang)) {
            x = 0;
            unsigned int nextRow = FindGlyphRow(pixels, m_textureHeight, row, pitch, m_textureWidth);
            if (nextRow == FONT_NO_ROW || nextRow - row == 1) {
                done = true;
            } else if (nextRow - row != glyphHeight) {
                sprintf(text, "FFont::Not all rows are same size. FontHeight = %d, LastY = %d, CurrentY = %d",
                        glyphHeight, row, nextRow);
            }
            row = nextRow;
        }
    }
    FontGlyph* space = NULL;
    m_glyphMap->GetAt(' ', space);
    space->width = (float)(unsigned int)(m_glyphs[0].width * 0.5f + 1.0f);
    space->u = 0.0f;
    space->overhang = 0.0f;
    if (save) {
        strcpy(text, m_path);
        strcpy(&text[strlen(text) - 3], "fnt");
        SaveFnt(text, chars);
    }
    m_spTexture->DestroyAppPixelData();
}

void FFont::SaveFnt(const char* path, const wchar_t* chars) {
    unsigned int count = wcslen(chars);
    NiPixelData* pixelData = m_spTexture->GetSourcePixelData();
    m_textureHeight = pixelData->GetHeight();
    m_textureWidth = pixelData->GetWidth();
    FILE* file = fopen(path, "wb");
    fwrite(&count, 1, 4, file);
    fwrite(chars, count, sizeof(wchar_t), file);
    fwrite(&m_textureWidth, 1, 4, file);
    fwrite(&m_textureHeight, 1, 4, file);
    fwrite(&m_lineHeight, 1, 4, file);
    fwrite(m_glyphs, count + 1, sizeof(FontGlyph), file);
    fclose(file);
}

unsigned int FFont::CountGlyphs(const char* text) {
#ifdef PIRATES_MODERN
    if (!m_loaded) {
        return 0;
    }
    if (UsesUtf8Text(text)) {
        return CountUnicodeGlyphs(this, text);
    }
#endif

    unsigned int length = strlen(text);
    unsigned int count = 0;
    for (unsigned int i = 0; i < length; i++) {
        if (text[i] == '<') {
            i += ParseMarkup(text, i, true);
            if (i >= length) {
                return count;
            }
        }
#ifdef PIRATES_MODERN
        // A pad button's glyph is not a quad of the text's (ui/PadGlyphs.h).
        unsigned int padTagLength;
        if (ParsePadButtonTag(text + i, &padTagLength) >= 0) {
            i += padTagLength - 1;
            continue;
        }
#endif
        if (text[i] != ' ' && text[i] != '\n') {
            count++;
        }
    }
    return count;
}

String FFont::VisibleCharacters(const char* text) {
#ifdef PIRATES_MODERN
    if (!m_loaded) {
        return String();
    }
    if (UsesUtf8Text(text)) {
        return VisibleUnicodeCharacters(this, text);
    }
#endif

    String visible;
    unsigned int length = strlen(text);
    for (unsigned int i = 0; i < length; i++) {
        if (text[i] == '<') {
            i += ParseMarkup(text, i, true);
            if (i >= length) {
                break;
            }
        }
#ifdef PIRATES_MODERN
        // A pad button's glyph is not a character (ui/PadGlyphs.h).
        unsigned int padTagLength;
        if (ParsePadButtonTag(text + i, &padTagLength) >= 0) {
            i += padTagLength - 1;
            continue;
        }
#endif
        char c = text[i];
        if (c != ' ' && c != '\n') {
            int end = visible.Length();
            if (end >= 0) {
                visible.SetLength(end + 1);
                visible.m_chars[visible.Length()] = 0;
                visible.m_chars[end] = c;
            }
        }
    }
    return visible;
}

unsigned int FFont::ParseMarkup(const char* text, unsigned int pos, bool measureOnly) {
    if (text == NULL) {
        return 0;
    }
    const size_t textLength = strlen(text);
    if ((size_t)pos >= textLength || text[pos] != '<') {
        return 0;
    }

    const size_t remaining = textLength - pos;
    if (remaining >= 7 && memcmp(text + pos, "<COLOR:", 7) == 0) {
        const char* p = text + pos + 7;
        unsigned int length = 7;  // "<COLOR:"
        int values[4];
        for (unsigned int n = 0; n < 4; n++) {
            if (*p == '\0' || !isdigit((unsigned char)*p)) {
                return 0;
            }
            int value = 0;
            while (*p != '\0' && isdigit((unsigned char)*p)) {
                const int digit = *p - '0';
                if (value > (INT_MAX - digit) / 10) {
                    value = INT_MAX;
                } else {
                    value = value * 10 + digit;
                }
                ++p;
                ++length;
            }
            values[n] = value;
            if (n != 3) {
                if (*p != ',') {
                    return 0;
                }
                ++p;
                ++length;
            } else {
                if (*p != '>') {
                    return 0;
                }
                ++length;
            }
        }
        if (!measureOnly) {
            m_markupColor.r = values[0] * (1.0f / 255.0f);
            m_markupColor.g = values[1] * (1.0f / 255.0f);
            m_markupColor.b = values[2] * (1.0f / 255.0f);
            m_markupColor.a = values[3] * (1.0f / 255.0f);
        }
        return length;
    }

    static const char revertColorTag[] = "<REVERTCOLOR>";
    if (remaining >= sizeof(revertColorTag) - 1 &&
        memcmp(text + pos, revertColorTag, sizeof(revertColorTag) - 1) == 0) {
        if (!measureOnly) {
            m_markupColor = m_textColor;
        }
        return sizeof(revertColorTag) - 1;
    }
    return 0;
}

FFontText::FFontText(FFont* font, int flags, NiColorA colour) {
    m_color = colour;
    m_font = font;
    m_flags = flags;
    m_quadsUsed = 0;
    m_quadCount = 0;
    m_quadCapacity = 0;
    m_trailingSpaces = 0;
    m_lineTop = 0.0f;
    m_spRoot = NULL;
    m_spData = NULL;
#ifdef PIRATES_MODERN
    m_padGlyphCount = 0;
#endif
}

#ifdef PIRATES_MODERN
float FFontText::AddPadGlyph(int button, float x) {
    float advance = GetPadGlyphAdvance(m_font);
    if (m_padGlyphCount < MAX_PAD_GLYPHS) {
        // Centred on the cell of the font's own A button picture (else of an A), which fills the line.
        FontGlyph* reference = m_font->GetGlyph('\x0e');
        if (reference == NULL) {
            reference = m_font->GetGlyph('A');
        }
        float cellTop = reference != NULL ? m_lineTop - reference->baseline : m_lineTop;
        float size = GetPadGlyphSize(m_font);
        PadGlyph& glyph = m_padGlyphs[m_padGlyphCount++];
        glyph.left = x + (advance - m_font->m_spacing - size) * 0.5f;
        glyph.top = cellTop - m_font->m_lineHeight * 0.5f + size * 0.5f;
        glyph.button = button;
    }
    return x + advance;
}
#endif

FFontText::~FFontText() {
    m_spData = NULL;
    m_spRoot = NULL;
}

void FFontText::SetColor(NiColorA colour) {
    if (m_color != colour) {
        NiColorA old = m_color;
        m_color = colour;
        int vertexCount = m_quadCount * 4;
        for (int i = 0; i < vertexCount; i++) {
            if (m_colors[i].r == old.r && m_colors[i].g == old.g && m_colors[i].b == old.b && m_colors[i].a == old.a) {
                m_colors[i] = m_color;
            }
        }
        m_spRoot->GetModelData()->MarkAsChanged(NiGeometryData::COLOR_MASK);
    }
}

void FFontText::SetQuadColor(unsigned int quad, NiColorA colour) {
    if (quad >= m_quadCount) {
        return;
    }
    m_colors[quad * 4] = colour;
    m_colors[quad * 4 + 1] = colour;
    m_colors[quad * 4 + 2] = colour;
    m_colors[quad * 4 + 3] = colour;
    m_spRoot->GetModelData()->MarkAsChanged(NiGeometryData::COLOR_MASK);
}

void FFontText::SetText(const char* text) {
    NiNode* parent = m_spRoot->GetParent();
    NiPoint3 translate;
    if (parent != NULL) {
        translate = m_spRoot->GetTranslate();
    }
    m_quadCount = 0;
    m_quadsUsed = 0;
    m_trailingSpaces = 0;
    m_lineTop = 0.0f;
    if (parent != NULL) {
        parent->DetachChild(m_spRoot);
    }
    BuildFontText(m_font, NiPoint3::ZERO, text, m_flags, this, false, m_color);
    if (parent != NULL) {
        parent->AttachChild(m_spRoot, true);
        m_spRoot->SetTranslate(translate);
        m_spRoot->Update(0.0f, true);
    }
}

void FFontText::Reserve(unsigned int count, bool append) {
    if (!append) {
        m_quadCount = count;
        if (m_quadCapacity < count) {
            m_positions = new NiPoint3[count * 4];
            m_texCoords = new NiPoint2[m_quadCount * 4];
            m_colors = new NiColorA[m_quadCount * 4];
            m_triangles = new unsigned short[m_quadCount * 6];
            m_quadCapacity = m_quadCount;
            m_spData = new NiTriShapeDynamicData((unsigned short)(m_quadCapacity * 4), m_positions, NULL, m_colors,
                                                 m_texCoords, 1, NiGeometryData::NBT_METHOD_NONE,
                                                 (unsigned short)(m_quadCapacity * 2), m_triangles, 0, 0);
            return;
        }
        if (count != 0) {
            return;
        }
        // An empty text keeps one blank quad.
        m_quadCount = 1;
        m_quadCapacity = 1;
        m_quadsUsed++;
        m_positions = new NiPoint3[4];
        m_texCoords = new NiPoint2[m_quadCount * 4];
        m_colors = new NiColorA[m_quadCount * 4];
        m_triangles = new unsigned short[m_quadCount * 6];
        memset(m_positions, 0, m_quadCount * 4 * sizeof(NiPoint3));
        memset(m_texCoords, 0, m_quadCount * 4 * sizeof(NiPoint2));
        memset(m_colors, 0, m_quadCount * 4 * sizeof(NiColorA));
        memset(m_triangles, 0, m_quadCount * 6 * sizeof(unsigned short));
    } else {
        unsigned int total = m_quadCount + count;
        if (total <= m_quadCapacity) {
            m_quadCount = total;
            return;
        }
        m_quadCapacity = total;
        NiPoint3* positions = new NiPoint3[total * 4];
        NiPoint2* texCoords = new NiPoint2[(m_quadCount + count) * 4];
        NiColorA* colors = new NiColorA[(m_quadCount + count) * 4];
        unsigned short* triangles = new unsigned short[(m_quadCount + count) * 6];
        memcpy(positions, m_positions, m_quadCount * 4 * sizeof(NiPoint3));
        memcpy(texCoords, m_texCoords, m_quadCount * 4 * sizeof(NiPoint2));
        memcpy(colors, m_colors, m_quadCount * 4 * sizeof(NiColorA));
        memcpy(triangles, m_triangles, m_quadCount * 6 * sizeof(unsigned short));
        m_positions = positions;
        m_quadCount += count;
        m_texCoords = texCoords;
        m_colors = colors;
        m_triangles = triangles;
    }
    m_spData = new NiTriShapeDynamicData((unsigned short)(m_quadCapacity * 4), m_positions, NULL, m_colors, m_texCoords,
                                         1, NiGeometryData::NBT_METHOD_NONE, (unsigned short)(m_quadCapacity * 2),
                                         m_triangles, 0, 0);
}

void FFontText::UpdateGeometry() {
    if (m_quadCount == 0) {
        return;
    }
    if (m_spRoot == NULL) {
        m_spData->SetActiveVertexCount((unsigned short)(m_quadCount * 4));
        m_spData->SetActiveTriangleCount((unsigned short)(m_quadCount * 2));
        m_spRoot = new NiTriShape(m_spData);
        m_spRoot->AttachProperty(m_font->m_spTexturing);
        m_spRoot->AttachProperty(m_font->m_spVertexColor);
        m_spRoot->AttachProperty((m_flags & FTF_ADDITIVE) ? m_font->m_spAlpha[1] : m_font->m_spAlpha[0]);
        m_spRoot->UpdateProperties();
        if (m_font->m_pkGeometryGroup != NULL) {
            NiGeometryGroupManager::GetManager()->AddObjectToGroup(m_font->m_pkGeometryGroup, m_spData, NULL, 0);
        }
    } else {
        m_spData->SetActiveVertexCount((unsigned short)(m_quadCount * 4));
        m_spData->SetActiveTriangleCount((unsigned short)(m_quadCount * 2));
        m_spData->MarkAsChanged(NiGeometryData::VERTEX_MASK | NiGeometryData::COLOR_MASK |
                                NiGeometryData::TEXTURE_MASK);
        m_spRoot->SetModelData(m_spData);
    }
    m_spRoot->GetModelData()->GetBound().SetCenterAndRadius(NiPoint3::ZERO, m_quadCount * m_font->m_lineHeight);
}

void FFontText::AddQuad(float top, float left, float width, float height, float v, float u, float uWidth,
                        float vHeight, NiColorA colour) {
    NiPoint3* positions = &m_positions[m_quadsUsed * 4];
    NiPoint2* texCoords = &m_texCoords[m_quadsUsed * 4];
    NiColorA* colors = &m_colors[m_quadsUsed * 4];
    unsigned short* triangles = &m_triangles[m_quadsUsed * 6];
    positions[0] = NiPoint3(left, 0.0f, top);
    texCoords[0] = NiPoint2(u, v);
    colors[0] = colour;
    positions[1] = NiPoint3(left, 0.0f, top - height);
    texCoords[1] = NiPoint2(u, v + vHeight);
    colors[1] = colour;
    positions[2] = NiPoint3(left + width, 0.0f, top - height);
    texCoords[2] = NiPoint2(u + uWidth, v + vHeight);
    colors[2] = colour;
    positions[3] = NiPoint3(left + width, 0.0f, top);
    texCoords[3] = NiPoint2(u + uWidth, v);
    colors[3] = colour;
    unsigned short first = (unsigned short)(m_quadsUsed * 4);
    triangles[0] = first;
    triangles[1] = first + 1;
    triangles[2] = first + 2;
    triangles[3] = first + 2;
    triangles[4] = first + 3;
    triangles[5] = first;
    m_quadsUsed++;
}
