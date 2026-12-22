#ifndef CORE_UTF8_H
#define CORE_UTF8_H

#include <stddef.h>
#include <stdint.h>

// Strict UTF-8 primitives. These functions are independent of the process locale.
namespace Utf8 {

// Decodes one Unicode scalar value at *offset. On failure, neither output is changed.
// Rejects overlong forms, surrogate code points, invalid continuation bytes and values
// above U+10FFFF. The input does not need to be NUL-terminated.
inline bool DecodeNext(const char* data, size_t length, size_t* offset, uint32_t* codePoint) {
    if (data == NULL || offset == NULL || codePoint == NULL || *offset >= length) {
        return false;
    }

    const size_t start = *offset;
    const unsigned char first = static_cast<unsigned char>(data[start]);
    uint32_t value;
    size_t count;

    if (first <= 0x7F) {
        value = first;
        count = 1;
    } else if (first >= 0xC2 && first <= 0xDF) {
        value = first & 0x1F;
        count = 2;
    } else if (first >= 0xE0 && first <= 0xEF) {
        value = first & 0x0F;
        count = 3;
    } else if (first >= 0xF0 && first <= 0xF4) {
        value = first & 0x07;
        count = 4;
    } else {
        return false;
    }

    if (count > length - start) {
        return false;
    }

    for (size_t i = 1; i < count; ++i) {
        const unsigned char next = static_cast<unsigned char>(data[start + i]);
        if ((next & 0xC0) != 0x80) {
            return false;
        }
        if (i == 1) {
            if (first == 0xE0 && next < 0xA0) return false;
            if (first == 0xED && next > 0x9F) return false;
            if (first == 0xF0 && next < 0x90) return false;
            if (first == 0xF4 && next > 0x8F) return false;
        }
        value = (value << 6) | (next & 0x3F);
    }

    *offset = start + count;
    *codePoint = value;
    return true;
}

// Encodes one Unicode scalar value into UTF-8. output must provide four bytes.
// On failure, *length and output are left unchanged.
inline bool Encode(uint32_t codePoint, char output[4], size_t* length) {
    if (output == NULL || length == NULL || codePoint > 0x10FFFF ||
        (codePoint >= 0xD800 && codePoint <= 0xDFFF)) {
        return false;
    }

    size_t count;
    if (codePoint <= 0x7F) {
        count = 1;
        output[0] = static_cast<char>(codePoint);
    } else if (codePoint <= 0x7FF) {
        count = 2;
        output[0] = static_cast<char>(0xC0 | (codePoint >> 6));
        output[1] = static_cast<char>(0x80 | (codePoint & 0x3F));
    } else if (codePoint <= 0xFFFF) {
        count = 3;
        output[0] = static_cast<char>(0xE0 | (codePoint >> 12));
        output[1] = static_cast<char>(0x80 | ((codePoint >> 6) & 0x3F));
        output[2] = static_cast<char>(0x80 | (codePoint & 0x3F));
    } else {
        count = 4;
        output[0] = static_cast<char>(0xF0 | (codePoint >> 18));
        output[1] = static_cast<char>(0x80 | ((codePoint >> 12) & 0x3F));
        output[2] = static_cast<char>(0x80 | ((codePoint >> 6) & 0x3F));
        output[3] = static_cast<char>(0x80 | (codePoint & 0x3F));
    }

    *length = count;
    return true;
}

// Returns true only when every byte belongs to a well-formed UTF-8 sequence.
inline bool Validate(const char* data, size_t length) {
    if (data == NULL && length != 0) {
        return false;
    }
    size_t offset = 0;
    uint32_t codePoint;
    while (offset < length) {
        if (!DecodeNext(data, length, &offset, &codePoint)) {
            return false;
        }
    }
    return true;
}

// For byte-oriented string searches, ASCII letters/digits and every non-ASCII scalar are word characters.
// Treating non-ASCII scalars conservatively as word characters prevents an ASCII search term from matching
// inside a UTF-8 word in another script.
inline bool IsWordCharacter(uint32_t codePoint) {
    return codePoint >= 0x80 ||
           (codePoint >= '0' && codePoint <= '9') ||
           (codePoint >= 'A' && codePoint <= 'Z') ||
           (codePoint >= 'a' && codePoint <= 'z');
}

// Tests the Unicode scalar beginning at a byte offset. Invalid UTF-8 is conservatively treated as word content.
inline bool IsWordCharacterAt(const char* data, size_t length, size_t offset) {
    if (data == NULL || offset >= length) return false;
    uint32_t codePoint = 0;
    size_t next = offset;
    if (!DecodeNext(data, length, &next, &codePoint)) return true;
    return IsWordCharacter(codePoint);
}

// Tests the Unicode scalar immediately before a byte offset.
inline bool IsWordCharacterBefore(const char* data, size_t length, size_t offset) {
    if (data == NULL || offset == 0 || offset > length) return false;
    size_t start = offset - 1;
    while (start > 0 &&
           (static_cast<unsigned char>(data[start]) & 0xC0) == 0x80 &&
           offset - start < 4) --start;
    uint32_t codePoint = 0;
    size_t next = start;
    if (!DecodeNext(data, offset, &next, &codePoint) || next != offset) return true;
    return IsWordCharacter(codePoint);
}

}  // namespace Utf8

#endif  // CORE_UTF8_H
