#ifndef CORE_UTF8_H
#define CORE_UTF8_H

#include <stddef.h>
#include <stdint.h>

// Decode one Unicode scalar value from UTF-8. On failure, returns false and leaves outputs untouched.
inline bool Utf8DecodeCodePoint(const char* text, size_t available, uint32_t* codePoint, size_t* byteCount) {
    if (text == NULL || codePoint == NULL || byteCount == NULL || available == 0) {
        return false;
    }

    const unsigned char first = static_cast<unsigned char>(text[0]);
    uint32_t value = 0;
    size_t continuationCount = 0;
    uint32_t minimum = 0;
    if (first < 0x80) {
        value = first;
    } else if ((first & 0xE0) == 0xC0) {
        value = first & 0x1F;
        continuationCount = 1;
        minimum = 0x80;
    } else if ((first & 0xF0) == 0xE0) {
        value = first & 0x0F;
        continuationCount = 2;
        minimum = 0x800;
    } else if ((first & 0xF8) == 0xF0) {
        value = first & 0x07;
        continuationCount = 3;
        minimum = 0x10000;
    } else {
        return false;
    }

    if (continuationCount > available - 1) {
        return false;
    }
    for (size_t i = 1; i <= continuationCount; ++i) {
        const unsigned char next = static_cast<unsigned char>(text[i]);
        if ((next & 0xC0) != 0x80) {
            return false;
        }
        value = (value << 6) | (next & 0x3F);
    }
    if (value < minimum || value > 0x10FFFF || (value >= 0xD800 && value <= 0xDFFF)) {
        return false;
    }

    *codePoint = value;
    *byteCount = continuationCount + 1;
    return true;
}

inline bool Utf8DecodeCodePoint(const char* text, uint32_t* codePoint, size_t* byteCount) {
    if (text == NULL) {
        return false;
    }
    size_t available = 0;
    while (available < 4 && text[available] != '\0') {
        ++available;
    }
    return Utf8DecodeCodePoint(text, available, codePoint, byteCount);
}

inline bool Utf8Validate(const char* text, size_t byteCount) {
    if (text == NULL && byteCount != 0) {
        return false;
    }
    size_t position = 0;
    while (position < byteCount) {
        uint32_t codePoint;
        size_t length;
        if (!Utf8DecodeCodePoint(text + position, byteCount - position, &codePoint, &length)) {
            return false;
        }
        position += length;
    }
    return true;
}

// Encode one Unicode scalar value into UTF-8. Returns the number of bytes written, or 0 for an invalid value.
inline size_t Utf8EncodeCodePoint(uint32_t codePoint, char output[4]) {
    if (output == NULL || codePoint > 0x10FFFF || (codePoint >= 0xD800 && codePoint <= 0xDFFF)) {
        return 0;
    }
    if (codePoint < 0x80) {
        output[0] = static_cast<char>(codePoint);
        return 1;
    }
    if (codePoint < 0x800) {
        output[0] = static_cast<char>(0xC0 | (codePoint >> 6));
        output[1] = static_cast<char>(0x80 | (codePoint & 0x3F));
        return 2;
    }
    if (codePoint < 0x10000) {
        output[0] = static_cast<char>(0xE0 | (codePoint >> 12));
        output[1] = static_cast<char>(0x80 | ((codePoint >> 6) & 0x3F));
        output[2] = static_cast<char>(0x80 | (codePoint & 0x3F));
        return 3;
    }
    output[0] = static_cast<char>(0xF0 | (codePoint >> 18));
    output[1] = static_cast<char>(0x80 | ((codePoint >> 12) & 0x3F));
    output[2] = static_cast<char>(0x80 | ((codePoint >> 6) & 0x3F));
    output[3] = static_cast<char>(0x80 | (codePoint & 0x3F));
    return 4;
}

#endif
