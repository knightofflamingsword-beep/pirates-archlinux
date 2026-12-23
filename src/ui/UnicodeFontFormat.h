#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <utility>
#include <vector>

namespace UnicodeFontFormat {

// UFNT v1 is a little-endian, fixed-record bitmap-font descriptor. It is
// deliberately separate from the legacy, unversioned .fnt format.
//
// Header (24 bytes):
//   magic[4] = "UFNT", u16 version, u16 header_size,
//   u32 glyph_count, u32 texture_width, u32 texture_height, f32 line_height.
//
// Each 28-byte record contains u32 Unicode scalar value followed by the six
// f32 FontGlyph metrics in their existing order: u, v, width, uWidth,
// baseline, overhang. U+0020 and U+003F are mandatory.
constexpr std::uint16_t kVersion = 1;
constexpr std::size_t kHeaderSize = 24;
constexpr std::size_t kRecordSize = 28;
constexpr std::uint32_t kMaxGlyphCount = 8192;
constexpr std::uint32_t kMaxTextureDimension = 16384;

struct GlyphRecord {
    std::uint32_t codePoint = 0;
    float u = 0.0f;
    float v = 0.0f;
    float width = 0.0f;
    float uWidth = 0.0f;
    float baseline = 0.0f;
    float overhang = 0.0f;
};

struct FontData {
    std::uint32_t textureWidth = 0;
    std::uint32_t textureHeight = 0;
    float lineHeight = 0.0f;
    std::vector<GlyphRecord> glyphs;
};

inline std::uint16_t ReadU16(const std::uint8_t* data) noexcept {
    return static_cast<std::uint16_t>(data[0]) |
           static_cast<std::uint16_t>(static_cast<std::uint16_t>(data[1]) << 8);
}

inline std::uint32_t ReadU32(const std::uint8_t* data) noexcept {
    return static_cast<std::uint32_t>(data[0]) |
           (static_cast<std::uint32_t>(data[1]) << 8) |
           (static_cast<std::uint32_t>(data[2]) << 16) |
           (static_cast<std::uint32_t>(data[3]) << 24);
}

inline void WriteU16(std::uint8_t* data, std::uint16_t value) noexcept {
    data[0] = static_cast<std::uint8_t>(value & 0xff);
    data[1] = static_cast<std::uint8_t>((value >> 8) & 0xff);
}

inline void WriteU32(std::uint8_t* data, std::uint32_t value) noexcept {
    data[0] = static_cast<std::uint8_t>(value & 0xff);
    data[1] = static_cast<std::uint8_t>((value >> 8) & 0xff);
    data[2] = static_cast<std::uint8_t>((value >> 16) & 0xff);
    data[3] = static_cast<std::uint8_t>((value >> 24) & 0xff);
}

inline float ReadF32(const std::uint8_t* data) noexcept {
    const std::uint32_t bits = ReadU32(data);
    float value = 0.0f;
    std::memcpy(&value, &bits, sizeof(value));
    return value;
}

inline void WriteF32(std::uint8_t* data, float value) noexcept {
    std::uint32_t bits = 0;
    std::memcpy(&bits, &value, sizeof(bits));
    WriteU32(data, bits);
}

inline bool IsUnicodeScalar(std::uint32_t value) noexcept {
    return value <= 0x10ffffu && !(value >= 0xd800u && value <= 0xdfffu);
}

inline bool IsValid(const FontData& font) {
    if (font.textureWidth == 0 || font.textureHeight == 0 ||
        font.textureWidth > kMaxTextureDimension ||
        font.textureHeight > kMaxTextureDimension ||
        !std::isfinite(font.lineHeight) || font.lineHeight <= 0.0f ||
        font.lineHeight > static_cast<float>(font.textureHeight) ||
        font.glyphs.size() < 2 || font.glyphs.size() > kMaxGlyphCount) {
        return false;
    }

    bool hasSpace = false;
    bool hasFallback = false;
    std::vector<std::uint32_t> keys;
    keys.reserve(font.glyphs.size());

    for (const GlyphRecord& glyph : font.glyphs) {
        if (!IsUnicodeScalar(glyph.codePoint) ||
            !std::isfinite(glyph.u) || !std::isfinite(glyph.v) ||
            !std::isfinite(glyph.width) || !std::isfinite(glyph.uWidth) ||
            !std::isfinite(glyph.baseline) || !std::isfinite(glyph.overhang) ||
            glyph.u < 0.0f || glyph.v < 0.0f ||
            glyph.width <= 0.0f || glyph.width > static_cast<float>(font.textureWidth) ||
            glyph.uWidth < 0.0f ||
            (glyph.codePoint != 0x20u && glyph.uWidth == 0.0f) ||
            glyph.u > 1.0f || glyph.v >= 1.0f ||
            glyph.uWidth > 1.0f || glyph.u + glyph.uWidth > 1.001f ||
            glyph.u + glyph.width / static_cast<float>(font.textureWidth) > 1.001f ||
            glyph.v + font.lineHeight / static_cast<float>(font.textureHeight) > 1.001f ||
            glyph.baseline < -font.lineHeight ||
            glyph.baseline > font.lineHeight * 2.0f ||
            glyph.overhang < 0.0f) {
            return false;
        }
        hasSpace = hasSpace || glyph.codePoint == 0x20u;
        hasFallback = hasFallback || glyph.codePoint == 0x3fu;
        keys.push_back(glyph.codePoint);
    }

    std::sort(keys.begin(), keys.end());
    if (std::adjacent_find(keys.begin(), keys.end()) != keys.end()) {
        return false;
    }
    return hasSpace && hasFallback;
}

inline bool Decode(const std::uint8_t* data, std::size_t size, FontData& output) {
    if (data == nullptr || size < kHeaderSize ||
        std::memcmp(data, "UFNT", 4) != 0 ||
        ReadU16(data + 4) != kVersion ||
        ReadU16(data + 6) != kHeaderSize) {
        return false;
    }

    const std::uint32_t count = ReadU32(data + 8);
    if (count < 2 || count > kMaxGlyphCount ||
        static_cast<std::size_t>(count) >
            (static_cast<std::size_t>(-1) - kHeaderSize) / kRecordSize ||
        size != kHeaderSize + static_cast<std::size_t>(count) * kRecordSize) {
        return false;
    }

    FontData candidate;
    candidate.textureWidth = ReadU32(data + 12);
    candidate.textureHeight = ReadU32(data + 16);
    candidate.lineHeight = ReadF32(data + 20);
    candidate.glyphs.reserve(count);

    const std::uint8_t* record = data + kHeaderSize;
    for (std::uint32_t i = 0; i < count; ++i, record += kRecordSize) {
        GlyphRecord glyph;
        glyph.codePoint = ReadU32(record);
        glyph.u = ReadF32(record + 4);
        glyph.v = ReadF32(record + 8);
        glyph.width = ReadF32(record + 12);
        glyph.uWidth = ReadF32(record + 16);
        glyph.baseline = ReadF32(record + 20);
        glyph.overhang = ReadF32(record + 24);
        candidate.glyphs.push_back(glyph);
    }

    if (!IsValid(candidate)) {
        return false;
    }
    output = std::move(candidate);
    return true;
}

inline bool Encode(const FontData& font, std::vector<std::uint8_t>& output) {
    if (!IsValid(font)) {
        return false;
    }

    std::vector<std::uint8_t> encoded(kHeaderSize + font.glyphs.size() * kRecordSize, 0);
    std::memcpy(encoded.data(), "UFNT", 4);
    WriteU16(encoded.data() + 4, kVersion);
    WriteU16(encoded.data() + 6, static_cast<std::uint16_t>(kHeaderSize));
    WriteU32(encoded.data() + 8, static_cast<std::uint32_t>(font.glyphs.size()));
    WriteU32(encoded.data() + 12, font.textureWidth);
    WriteU32(encoded.data() + 16, font.textureHeight);
    WriteF32(encoded.data() + 20, font.lineHeight);

    std::uint8_t* record = encoded.data() + kHeaderSize;
    for (const GlyphRecord& glyph : font.glyphs) {
        WriteU32(record, glyph.codePoint);
        WriteF32(record + 4, glyph.u);
        WriteF32(record + 8, glyph.v);
        WriteF32(record + 12, glyph.width);
        WriteF32(record + 16, glyph.uWidth);
        WriteF32(record + 20, glyph.baseline);
        WriteF32(record + 24, glyph.overhang);
        record += kRecordSize;
    }

    output.swap(encoded);
    return true;
}

} // namespace UnicodeFontFormat
