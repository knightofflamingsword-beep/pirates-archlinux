#include "core/TextHash.h"

#include <assert.h>

int main() {
    assert(LegacyTextHash("Hello") == 0x05502054u);

    const char westernBytes[] = {'C', 'a', 'f', static_cast<char>(0xE9), '\0'};
    assert(LegacyTextHash(westernBytes) == 0x00266713u);

    const char cyrillicCp1251[] = {
        static_cast<char>(0xCF), static_cast<char>(0xF0),
        static_cast<char>(0xE8), static_cast<char>(0xE2),
        static_cast<char>(0xE5), static_cast<char>(0xF2), '\0'
    };
    assert(LegacyTextHash(cyrillicCp1251) == 0x8C8404E0u);

    const char cyrillicUtf8[] = {
        static_cast<char>(0xD0), static_cast<char>(0x9F),
        static_cast<char>(0xD1), static_cast<char>(0x80),
        static_cast<char>(0xD0), static_cast<char>(0xB8),
        static_cast<char>(0xD0), static_cast<char>(0xB2),
        static_cast<char>(0xD0), static_cast<char>(0xB5),
        static_cast<char>(0xD1), static_cast<char>(0x82), '\0'
    };
    assert(LegacyTextHash(cyrillicUtf8) == 0xE5C4FCE2u);

    unsigned int convertedHash = 0;
    assert(LegacyTextHashUtf8AsWindows1251("Hello", &convertedHash));
    assert(convertedHash == 0x05502054u);
    assert(LegacyTextHashUtf8AsWindows1251("Sign aboard with the английский.", &convertedHash));
    assert(convertedHash == 0x84E3B4FDu);
    assert(LegacyTextHashUtf8AsWindows1251(
        "Press keypad '5' to attack иезуитский Прибрежная барка", &convertedHash));
    assert(convertedHash == 0x0014D7E0u);
    assert(LegacyTextHashUtf8AsWindows1251("Ёжик", &convertedHash));
    assert(convertedHash == 0xFFCF4CE0u);

    assert(!LegacyTextHashUtf8AsWindows1251("\xF0\x9F\x8F\xB4", &convertedHash));
    assert(LegacyTextHash("") == 0u);
    assert(LegacyTextHash(0) == 0u);
    return 0;
}
