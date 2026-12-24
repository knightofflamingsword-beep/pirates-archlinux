#pragma once
#include "core/Cp1251.h"
#include "core/Utf8.h"
#include "core/Utf8Text.h"
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>

namespace PediaUtf8 {
inline constexpr char32_t s_windows1252Special[] = {
    0x20AC, 0xFFFD, 0x201A, 0x0192, 0x201E, 0x2026, 0x2020, 0x2021,
    0x02C6, 0x2030, 0x0160, 0x2039, 0x0152, 0xFFFD, 0x017D, 0xFFFD,
    0xFFFD, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2013, 0x2014,
    0x02DC, 0x2122, 0x0161, 0x203A, 0x0153, 0xFFFD, 0x017E, 0x0178,
};

// Decode a legacy Western-European byte stream as Windows-1252. Undefined
// Windows-1252 slots become U+FFFD rather than rejecting the entire document.
inline bool TryDecodeWindows1252(std::string_view raw, Utf8Text& output) {
    std::string converted;
    converted.reserve(raw.size() * 2);
    for (unsigned char byte : raw) {
        char32_t codePoint = byte;
        if (byte >= 0x80 && byte <= 0x9F) {
            codePoint = s_windows1252Special[byte - 0x80];
        }
        if (!Utf8::Encode(codePoint, converted)) {
            return false;
        }
    }
    return Utf8Text::TryCreate(converted, output);
}

// Select the one-byte compatibility encoding from the active game language.
// Russian legacy resources are CP1251; original Western-European resources are Windows-1252.
inline bool TryCreateDocument(std::string_view raw, Utf8Text& output, bool russianLegacyEncoding = false) {
    constexpr std::string_view bom("\xEF\xBB\xBF", 3);
    const bool hasBom = raw.starts_with(bom);
    if (hasBom) {
        raw.remove_prefix(bom.size());
        // A BOM explicitly declares UTF-8. Do not reinterpret a malformed
        // BOM-marked file as a legacy single-byte code page.
        return Utf8Text::TryCreate(raw, output);
    }

    // Prefer UTF-8 whenever the complete document is valid. Only files with
    // no BOM and invalid UTF-8 take the Windows-1252 compatibility path.
    if (Utf8Text::TryCreate(raw, output)) {
        return true;
    }
    if (russianLegacyEncoding) {
        std::string converted;
        converted.reserve(raw.size() * 2);
        for (unsigned char byte : raw) {
            char32_t codePoint = 0;
            if (!Cp1251::DecodeByte(byte, &codePoint) || !Utf8::Encode(codePoint, converted)) {
                return false;
            }
        }
        return Utf8Text::TryCreate(converted, output);
    }
    return TryDecodeWindows1252(raw, output);
}

inline bool ReadLine(std::string_view document, std::size_t& position, std::string_view& line) noexcept {
    if (position >= document.size()) return false;
    const std::size_t newline = document.find('\n', position);
    const std::size_t end = newline == std::string_view::npos ? document.size() : newline;
    line = document.substr(position, end - position);
    if (!line.empty() && line.back() == '\r') line.remove_suffix(1);
    position = newline == std::string_view::npos ? document.size() : newline + 1;
    return true;
}
inline bool DecodeAt(std::string_view text, std::size_t byteOffset, char32_t& codePoint, std::size_t& nextOffset) noexcept {
    return Utf8::DecodeNext(text, byteOffset, codePoint, nextOffset) == Utf8::DecodeStatus::Success;
}
inline std::size_t CodePointCount(std::string_view text) noexcept {
    std::size_t count = 0;
    return Utf8::CountCodePoints(text, count) ? count : 0;
}
inline std::string At(std::string_view text, std::size_t index) {
    std::size_t start = 0, end = 0;
    char32_t ignored = 0;
    if (!Utf8::ByteOffsetForCodePoint(text, index, start) || !DecodeAt(text, start, ignored, end)) return {};
    return std::string(text.substr(start, end - start));
}
inline std::string First(std::string_view text) { return At(text, 0); }
inline char32_t Lower(char32_t value) noexcept {
    if (value >= U'A' && value <= U'Z') return value + (U'a' - U'A');
    if ((value >= 0x00C0 && value <= 0x00D6) || (value >= 0x00D8 && value <= 0x00DE)) return value + 0x20;
    if (value >= 0x0410 && value <= 0x042F) return value + 0x20;
    if (value == 0x0401) return 0x0451;
    return value;
}
inline char32_t Upper(char32_t value) noexcept {
    if (value >= U'a' && value <= U'z') return value - (U'a' - U'A');
    if ((value >= 0x00E0 && value <= 0x00F6) || (value >= 0x00F8 && value <= 0x00FE)) return value - 0x20;
    if (value >= 0x0430 && value <= 0x044F) return value - 0x20;
    if (value == 0x0435) return 0x0415;
    if (value == 0x0451) return 0x0401;
    return value;
}
inline std::string CaseFold(std::string_view text) {
    std::string result;
    result.reserve(text.size());
    std::size_t offset = 0;
    while (offset < text.size()) {
        char32_t cp = 0;
        std::size_t next = 0;
        if (!DecodeAt(text, offset, cp, next) || !Utf8::Encode(Lower(cp), result)) return {};
        offset = next;
    }
    return result;
}
inline int CaseCompare(std::string_view left, std::string_view right) noexcept {
    std::size_t lo = 0, ro = 0;
    while (lo < left.size() && ro < right.size()) {
        char32_t lp = 0, rp = 0;
        std::size_t ln = 0, rn = 0;
        if (!DecodeAt(left, lo, lp, ln) || !DecodeAt(right, ro, rp, rn)) {
            const int c = left.compare(right);
            return c < 0 ? -1 : (c > 0 ? 1 : 0);
        }
        // Unicode code-point order puts Ё after Я; Russian collation places it after Е and before Ж.
        const std::uint32_t leftWeight = Lower(lp) == 0x0451
            ? 0x0435u * 2u + 1u : static_cast<std::uint32_t>(Lower(lp)) * 2u;
        const std::uint32_t rightWeight = Lower(rp) == 0x0451
            ? 0x0435u * 2u + 1u : static_cast<std::uint32_t>(Lower(rp)) * 2u;
        if (leftWeight != rightWeight) return leftWeight < rightWeight ? -1 : 1;
        lo = ln; ro = rn;
    }
    if (lo == left.size() && ro == right.size()) return 0;
    return lo == left.size() ? -1 : 1;
}
inline bool CaseEqual(std::string_view left, std::string_view right) noexcept { return CaseCompare(left, right) == 0; }
inline char32_t IndexLetter(char32_t value) noexcept {
    const char32_t lower = Lower(value);
    return lower == 0x0451 ? 0x0435 : lower; // Ё/ё share the Е index bucket, not title identity.
}
inline bool FirstEqual(std::string_view left, std::string_view right) noexcept {
    char32_t lp = 0, rp = 0;
    std::size_t ln = 0, rn = 0;
    return DecodeAt(left, 0, lp, ln) && DecodeAt(right, 0, rp, rn) && IndexLetter(lp) == IndexLetter(rp);
}
inline int IndexOf(std::string_view alphabet, std::string_view letter) noexcept {
    char32_t target = 0;
    std::size_t targetNext = 0;
    if (!DecodeAt(letter, 0, target, targetNext)) return -1;
    const char32_t targetBucket = IndexLetter(target);
    const std::size_t count = CodePointCount(alphabet);
    for (std::size_t i = 0; i < count; ++i) {
        char32_t candidate = 0;
        std::size_t candidateNext = 0;
        if (DecodeAt(alphabet, 0, candidate, candidateNext)) {
            std::size_t byteOffset = 0;
            if (Utf8::ByteOffsetForCodePoint(alphabet, i, byteOffset) &&
                DecodeAt(alphabet, byteOffset, candidate, candidateNext) &&
                IndexLetter(candidate) == targetBucket) {
                return static_cast<int>(i);
            }
        }
    }
    return -1;
}
inline std::string FromCp1251(unsigned char byte) {
    char32_t cp = 0;
    std::string result;
    if (Cp1251::DecodeByte(byte, &cp)) (void)Utf8::Encode(cp, result);
    return result;
}
inline std::string DecodeCp1251(std::string_view bytes) {
    std::string result;
    result.reserve(bytes.size() * 2);
    for (unsigned char byte : bytes) {
        char32_t cp = 0;
        if (!Cp1251::DecodeByte(byte, &cp) || !Utf8::Encode(cp, result)) return {};
    }
    return result;
}
inline bool Contains(std::string_view text, std::string_view cp) noexcept {
    const std::size_t count = CodePointCount(text);
    for (std::size_t i = 0; i < count; ++i) if (CaseEqual(At(text, i), cp)) return true;
    return false;
}
inline bool PopBack(std::string& text) {
    if (text.empty()) return false;
    std::size_t offset = text.size() - 1;
    while (offset > 0 && (static_cast<unsigned char>(text[offset]) & 0xC0) == 0x80) --offset;
    text.resize(offset);
    return true;
}
inline std::string UpperFirst(std::string_view text) {
    char32_t cp = 0;
    std::size_t next = 0;
    std::string result;
    if (!DecodeAt(text, 0, cp, next) || !Utf8::Encode(Upper(cp), result)) return {};
    result.append(text.substr(next));
    return result;
}
} // namespace PediaUtf8
