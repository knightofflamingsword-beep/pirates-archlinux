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
    assert(offset == length);
}

static void ExpectUnencodable(uint32_t codePoint) {
    char encoded[4] = {'x', 'x', 'x', 'x'};
    size_t length = 99;
    assert(!Utf8::Encode(codePoint, encoded, &length));
    assert(length == 99);
    assert(encoded[0] == 'x');
}

int main() {
    const char ascii[] = {'A'};
    const char russianUpper[] = {static_cast<char>(0xD0), static_cast<char>(0xAF)};
    const char russianLowerYo[] = {static_cast<char>(0xD1), static_cast<char>(0x91)};
    const char emDash[] = {static_cast<char>(0xE2), static_cast<char>(0x80), static_cast<char>(0x94)};
    const char supplementary[] = {
        static_cast<char>(0xF0), static_cast<char>(0x9F),
        static_cast<char>(0x8F), static_cast<char>(0xB4)
    };

    ExpectCodePoint(ascii, sizeof(ascii), 0x0041);
    ExpectCodePoint(russianUpper, sizeof(russianUpper), 0x042F);
    ExpectCodePoint(russianLowerYo, sizeof(russianLowerYo), 0x0451);
    ExpectCodePoint(emDash, sizeof(emDash), 0x2014);
    ExpectCodePoint(supplementary, sizeof(supplementary), 0x1F3F4);

    const char mixed[] = "ASCII + \xD0\x9F\xD1\x80\xD0\xB8\xD0\xB2\xD0\xB5\xD1\x82";
    assert(Utf8::Validate(mixed, sizeof(mixed) - 1));
    assert(Utf8::Validate("", 0));

    // Hashes are defined over unsigned UTF-8 bytes, not platform-dependent plain-char values.
    assert(Utf8::Hash("", 0) == 0x00000000U);
    assert(Utf8::Hash("ASCII", 5) == 0x04C6E2E9U);
    const char russianWord[] = "\xD0\x9F\xD1\x80\xD0\xB8\xD0\xB2\xD0\xB5\xD1\x82";
    assert(Utf8::Hash(russianWord, sizeof(russianWord) - 1) == 0x60BD48E2U);
    assert(Utf8::HashLegacySigned(russianWord, sizeof(russianWord) - 1) == 0xE5C4FCE2U);
    assert(Utf8::HashLegacySigned("ASCII", 5) == Utf8::Hash("ASCII", 5));
    const char pirateFlag[] = "\xF0\x9F\x8F\xB4\xE2\x80\x8D\xE2\x98\xA0\xEF\xB8\x8F";
    assert(Utf8::Hash(pirateFlag, sizeof(pirateFlag) - 1) == 0x9D5914B1U);

    const char indexed[] = "A\xD0\xAF" "B";
    assert(Utf8::Count(indexed, sizeof(indexed) - 1) == 3);
    assert(Utf8::ByteOffset(indexed, sizeof(indexed) - 1, 0) == 0);
    assert(Utf8::ByteOffset(indexed, sizeof(indexed) - 1, 1) == 1);
    assert(Utf8::ByteOffset(indexed, sizeof(indexed) - 1, 2) == 3);
    assert(Utf8::ByteOffset(indexed, sizeof(indexed) - 1, 3) == 4);

    ExpectEncoding(0x0041, ascii, sizeof(ascii));
    ExpectEncoding(0x042F, russianUpper, sizeof(russianUpper));
    ExpectEncoding(0x2014, emDash, sizeof(emDash));
    ExpectEncoding(0x1F3F4, supplementary, sizeof(supplementary));
    ExpectUnencodable(0xD800);
    ExpectUnencodable(0x110000);

    const char strayContinuation[] = {static_cast<char>(0x80)};
    const char overlong2[] = {static_cast<char>(0xC0), static_cast<char>(0xAF)};
    const char overlong3[] = {static_cast<char>(0xE0), static_cast<char>(0x80), static_cast<char>(0x80)};
    const char surrogate[] = {static_cast<char>(0xED), static_cast<char>(0xA0), static_cast<char>(0x80)};
    const char aboveUnicode[] = {
        static_cast<char>(0xF4), static_cast<char>(0x90),
        static_cast<char>(0x80), static_cast<char>(0x80)
    };
    const char truncated[] = {static_cast<char>(0xE2), static_cast<char>(0x82)};
    const char invalidContinuation[] = {
        static_cast<char>(0xE2), 'A', static_cast<char>(0xAC)
    };

    ExpectInvalid(strayContinuation, sizeof(strayContinuation));
    ExpectInvalid(overlong2, sizeof(overlong2));
    ExpectInvalid(overlong3, sizeof(overlong3));
    ExpectInvalid(surrogate, sizeof(surrogate));
    ExpectInvalid(aboveUnicode, sizeof(aboveUnicode));
    ExpectInvalid(truncated, sizeof(truncated));
    ExpectInvalid(invalidContinuation, sizeof(invalidContinuation));
    return 0;
}
