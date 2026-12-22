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

// Hashes UTF-8 as unsigned bytes. The fixed-width arithmetic makes the result independent
// of whether the compiler treats plain char as signed or unsigned.
inline uint32_t Hash(const char* data, size_t length) {
    uint32_t hash = 0;
    for (size_t i = 0; i < length; ++i) {
        hash = hash * 33U + static_cast<unsigned char>(data[i]);
    }
    return hash;
}

// Compatibility hash for rows whose original source text is unavailable.
// It reproduces the historical signed-octet calculation over UTF-8 runtime bytes.
inline uint32_t HashLegacySigned(const char* data, size_t length) {
    uint32_t hash = 0;
    for (size_t i = 0; i < length; ++i) {
        const uint32_t byte = static_cast<unsigned char>(data[i]);
        hash = hash * 33U + (byte < 0x80U ? byte : byte - 0x100U);
    }
    return hash;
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

// Counts Unicode scalar values. Malformed bytes are counted individually so callers can still move through
// damaged text without getting stuck.
inline int Count(const char* data, size_t length) {
    if (data == NULL) return 0;
    size_t offset = 0;
    int count = 0;
    while (offset < length) {
        size_t next = offset;
        uint32_t codePoint = 0;
        if (!DecodeNext(data, length, &next, &codePoint)) next = offset + 1;
        offset = next;
        ++count;
    }
    return count;
}

// Returns the byte offset at the start of the Unicode scalar at index; the end offset when index is past the end.
inline size_t ByteOffset(const char* data, size_t length, int index) {
    if (data == NULL || index <= 0) return 0;
    size_t offset = 0;
    int count = 0;
    while (offset < length && count < index) {
        size_t next = offset;
        uint32_t codePoint = 0;
        if (!DecodeNext(data, length, &next, &codePoint)) next = offset + 1;
        offset = next;
        ++count;
    }
    return offset;
}

}  // namespace Utf8

#endif  // CORE_UTF8_H
