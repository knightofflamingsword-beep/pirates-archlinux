#pragma once

#include "core/Cp1251.h"
#include "core/Cp1252.h"
#include "core/Utf8.h"

#include <cstddef>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#ifndef PIRATES_LEGACY_CODEPAGE
#define PIRATES_LEGACY_CODEPAGE 1251
#endif
#if PIRATES_LEGACY_CODEPAGE != 1251 && PIRATES_LEGACY_CODEPAGE != 1252
#error "PIRATES_LEGACY_CODEPAGE must be 1251 or 1252"
#endif

namespace NameTableText {

inline bool EncodeLegacyCodePoint(char32_t codePoint, unsigned char* byte) {
#if PIRATES_LEGACY_CODEPAGE == 1251
    // EncodeByte is deliberately used instead of the font-oriented
    // EncodeCodePoint: name-table conversion must never substitute dashes.
    return Cp1251::EncodeByte(codePoint, byte);
#else
    return Cp1252::EncodeByte(codePoint, byte);
#endif
}

inline bool DecodeLegacyByte(unsigned char byte, char32_t* codePoint) {
#if PIRATES_LEGACY_CODEPAGE == 1251
    return Cp1251::DecodeByte(byte, codePoint);
#else
    return Cp1252::DecodeByte(byte, codePoint);
#endif
}

inline bool AppendExactLegacyCodePoint(char32_t codePoint, std::string& output) {
    unsigned char byte = 0;
    char32_t roundTrip = 0;
    if (!EncodeLegacyCodePoint(codePoint, &byte) ||
        !DecodeLegacyByte(byte, &roundTrip) || roundTrip != codePoint) return false;
    output.push_back(static_cast<char>(byte));
    return true;
}

inline bool Utf8ToLegacy(std::string_view input, std::string& output) {
    std::string converted;
    converted.reserve(input.size());
    std::size_t offset = 0;
    while (offset < input.size()) {
        char32_t codePoint = 0;
        std::size_t nextOffset = 0;
        if (Utf8::DecodeNext(input, offset, codePoint, nextOffset) != Utf8::DecodeStatus::Success ||
            Utf8::IsTextControl(codePoint) ||
            !AppendExactLegacyCodePoint(codePoint, converted)) return false;
        offset = nextOffset;
    }
    output.swap(converted);
    return true;
}

inline bool LegacyToUtf8(std::string_view input, std::string& output) {
    std::string converted;
    converted.reserve(input.size() * 2);
    for (unsigned char byte : input) {
        char32_t codePoint = 0;
        if (!DecodeLegacyByte(byte, &codePoint) || codePoint == 0 ||
            Utf8::IsTextControl(codePoint) || !Utf8::Encode(codePoint, converted)) return false;
    }
    if (converted.size() >= 3 && converted.compare(0, 3, "\xEF\xBB\xBF", 3) == 0) return false;
    output.swap(converted);
    return true;
}

inline bool Cp1251ToLegacy(std::string_view input, std::string& output) {
    std::string converted;
    converted.reserve(input.size());
    for (unsigned char byte : input) {
        char32_t codePoint = 0;
        if (!Cp1251::DecodeByte(byte, &codePoint) || codePoint == 0 ||
            Utf8::IsTextControl(codePoint) || !AppendExactLegacyCodePoint(codePoint, converted)) return false;
    }
    output.swap(converted);
    return true;
}

inline bool SplitLines(std::string_view document, std::vector<std::string>& output) {
    std::vector<std::string> lines;
    std::size_t lineStart = 0;
    while (lineStart < document.size()) {
        std::size_t lineEnd = lineStart;
        while (lineEnd < document.size() && document[lineEnd] != '\r' && document[lineEnd] != '\n')
            ++lineEnd;
        lines.emplace_back(document.substr(lineStart, lineEnd - lineStart));
        if (lineEnd == document.size()) {
            lineStart = lineEnd;
        } else {
            if (document[lineEnd] == '\r' && lineEnd + 1 < document.size() && document[lineEnd + 1] == '\n')
                ++lineEnd;
            lineStart = lineEnd + 1;
        }
    }
    output.swap(lines);
    return true;
}

inline bool DecodeUtf8Lines(std::string_view document, std::vector<std::string>& output) {
    if (document.size() >= 3 && document.substr(0, 3) == "\xEF\xBB\xBF") return false;
    std::vector<std::string> utf8Lines;
    if (!SplitLines(document, utf8Lines)) return false;
    std::vector<std::string> converted;
    converted.reserve(utf8Lines.size());
    for (const std::string& line : utf8Lines) {
        std::string legacy;
        if (!Utf8ToLegacy(line, legacy)) return false;
        converted.push_back(std::move(legacy));
    }
    output.swap(converted);
    return true;
}

inline bool DecodeCp1251Lines(std::string_view document, std::vector<std::string>& output) {
    std::vector<std::string> cp1251Lines;
    if (!SplitLines(document, cp1251Lines)) return false;
    std::vector<std::string> converted;
    converted.reserve(cp1251Lines.size());
    for (const std::string& line : cp1251Lines) {
        std::string legacy;
        if (!Cp1251ToLegacy(line, legacy)) return false;
        converted.push_back(std::move(legacy));
    }
    output.swap(converted);
    return true;
}

} // namespace NameTableText
