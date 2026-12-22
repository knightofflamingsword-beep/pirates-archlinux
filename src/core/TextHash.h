#ifndef CORE_TEXTHASH_H
#define CORE_TEXTHASH_H

// Preserve the original game's 32-bit hash: each input byte is interpreted as
// a signed 8-bit value, regardless of the compiler's default char signedness.
inline unsigned int LegacyTextHash(const char* text) {
    unsigned int hash = 0;
    if (text != 0) {
        for (const unsigned char* byte = reinterpret_cast<const unsigned char*>(text);
             *byte != 0; ++byte) {
            const int value = *byte < 0x80 ? *byte : static_cast<int>(*byte) - 0x100;
            hash = hash * 33u + static_cast<unsigned int>(value);
        }
    }
    return hash;
}

#endif
