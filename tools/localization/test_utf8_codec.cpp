#include "core/Utf8.h"

#include <assert.h>
#include <stdint.h>
#include <string.h>

static void ExpectCodePoint(const char* text, size_t length, uint32_t expected) {
    size_t offset = 0;
    uint32_t actual = 0;
    assert(Utf8::DecodeNext(text, length, &offset, &actual));
    assert(actual == expected);
    assert(offset == length);
}

static void ExpectInvalid(const char* text, size_t length) {
    size_t offset = 0;
    uint32_t codePoint = 0x12345678;
    assert(!Utf8::DecodeNext(text, length, &offset, &codePoint));
    assert(offset == 0);
    assert(codePoint == 0x12345678);
    assert(!Utf8::Validate(text, length));
}

static void ExpectEncoding(uint32_t codePoint, const char* expected, size_t expectedLength) {
    char encoded[4] = {0, 0, 0, 0};
    size_t length = 99;
    assert(Utf8::Encode(codePoint, encoded, &length));
    assert(length == expectedLength);
    assert(memcmp(encoded, expected, length) == 0);

    size_t offset = 0;
    uint32_t decoded = 0;
    assert(Utf8::DecodeNext(encoded, length, &offset, &decoded));
    assert(decoded == codePoint);
}

static void ExpectUnencodable(uint32_t codePoint) {
    char encoded[4] = {0, 0, 0, 0};
    size_t length = 99;
    assert(!Utf8::Encode(codePoint, encoded, &length));
    assert(length == 99);
    assert(encoded[0] == 0 && encoded[1] == 0 && encoded[2] == 0 && encoded[3] == 0);
}

int main() {
    ExpectCodePoint("A", 1, 0x0041);
    ExpectCodePoint("\xD0\xAF", 2, 0x042F);  // Я
    ExpectCodePoint("\xD1\x91", 2, 0x0451);  // ё
    ExpectCodePoint("\xE2\x80\x94", 3, 0x2014);  // em dash
    ExpectCodePoint("\xF0\x9F\x8F\xB4", 4, 0x1F3F4);  // supplementary plane

    const char mixed[] = "ASCII + \xD0\x9F\xD1\x80\xD0\xB8\xD0\xB2\xD0\xB5\xD1\x82";
    assert(Utf8::Validate(mixed, sizeof(mixed) - 1));
    assert(Utf8::Validate("", 0));

    ExpectEncoding(0x0041, "A", 1);
    const char encodedYa[] = {static_cast<char>(0xD0), static_cast<char>(0xAF)};
    ExpectEncoding(0x042F, encodedYa, sizeof(encodedYa));
    const char encodedEmDash[] = {static_cast<char>(0xE2), static_cast<char>(0x80), static_cast<char>(0x94)};
    ExpectEncoding(0x2014, encodedEmDash, sizeof(encodedEmDash));
    const char encodedFlag[] = {static_cast<char>(0xF0), static_cast<char>(0x9F), static_cast<char>(0x8F),
                                static_cast<char>(0xB4)};
    ExpectEncoding(0x1F3F4, encodedFlag, sizeof(encodedFlag));
    ExpectUnencodable(0xD800);
    ExpectUnencodable(0x110000);

    ExpectInvalid("\x80", 1);                    // stray continuation
    ExpectInvalid("\xC0\xAF", 2);              // overlong form
    ExpectInvalid("\xE0\x80\x80", 3);        // overlong form
    ExpectInvalid("\xED\xA0\x80", 3);        // surrogate
    ExpectInvalid("\xF4\x90\x80\x80", 4);  // above U+10FFFF
    ExpectInvalid("\xE2\x82", 2);              // truncated sequence
    ExpectInvalid("\xE2" "A\xAC", 3);             // invalid continuation

    return 0;
}
