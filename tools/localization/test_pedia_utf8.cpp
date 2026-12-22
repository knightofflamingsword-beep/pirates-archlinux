#include "pedia/PediaUtf8.h"

#include <assert.h>

int main() {
    // Russian alphabetical order is Е, Ё, Ж; Ё must not sort before А.
    assert(PediaUtf8::CompareNoCase("\xD0\xB5", "\xD1\x91") < 0); // е < ё
    assert(PediaUtf8::CompareNoCase("\xD1\x91", "\xD0\xB6") < 0); // ё < ж
    assert(PediaUtf8::CompareNoCase("\xD0\xB0", "\xD1\x91") < 0); // а < ё

    // Match the original Find(..., 1) + 1 wrap semantics for the first letter.
    assert(PediaUtf8::NextPageLetterIndex(0, 33) == 0);
    assert(PediaUtf8::NextPageLetterIndex(1, 33) == 2);
    assert(PediaUtf8::NextPageLetterIndex(32, 33) == 0);
    assert(PediaUtf8::NextPageLetterIndex(-1, 33) == 0);
    assert(PediaUtf8::NextPageLetterIndex(0, 0) == 0);
    return 0;
}
