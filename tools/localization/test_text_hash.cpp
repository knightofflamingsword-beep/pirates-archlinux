#include "core/TextHash.h"

#include <assert.h>

int main() {
    assert(LegacyTextHash("Hello") == 0x05502054u);
    assert(LegacyTextHash("Sign aboard with the английский.") == 0xC20229FEu);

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
    assert(LegacyTextHash("") == 0u);
    assert(LegacyTextHash(0) == 0u);
    return 0;
}
