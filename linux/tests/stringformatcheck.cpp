#include "core/String.h"

#include <stdio.h>
#include <string.h>

#include <string>

static int s_failures;

static void Check(bool ok, const char* what) {
    printf("%s: %s\n", ok ? "ok  " : "FAIL", what);
    s_failures += !ok;
}

int main() {
    String value;
    std::string longAscii(8192, 'A');
    value.Format("%s", longAscii.c_str());
    Check(value.Length() == (int)longAscii.size() &&
              memcmp(value.m_chars, longAscii.data(), longAscii.size()) == 0,
          "String::FormatV sizes long ASCII strings exactly");

    const char utf8[] = u8"Корабль 🌊";
    value.Format("prefix:%s:suffix", utf8);
    const std::string expected = std::string("prefix:") + utf8 + ":suffix";
    Check(value.Length() == (int)expected.size() &&
              memcmp(value.m_chars, expected.data(), expected.size()) == 0,
          "String::FormatV preserves UTF-8 bytes passed through narrow %s");

    value.Format("%S", L"\x041F\x0440\x0438\x0432\x0435\x0442");
    const unsigned char cp1251[] = {0xCF, 0xF0, 0xE8, 0xE2, 0xE5, 0xF2};
    Check(value.Length() == 6 && memcmp(value.m_chars, cp1251, sizeof(cp1251)) == 0,
          "String::FormatV preserves the existing wide-to-CP1251 %S conversion");

    value.Format("%F|%a|%A", 1.25, 1.5, 1.5);
    Check(strcmp(value.m_chars, "1.250000|0x1.8p+0|0X1.8P+0") == 0,
          "String::FormatV sizes F, a and A floating conversions");

    value.Format("[%*s][%*s]", 8, "x", -8, "y");
    Check(strcmp(value.m_chars, "[       x][y       ]") == 0,
          "String::FormatV handles positive and negative dynamic widths");

    value.Format("%*.*s", -8, -1, "abc");
    Check(strcmp(value.m_chars, "abc     ") == 0,
          "String::FormatV treats negative dynamic precision as omitted");

    value = "self-alias";
    value.Format("%s!", value.m_chars);
    Check(strcmp(value.m_chars, "self-alias!") == 0,
          "String::FormatV keeps arguments that alias the destination alive until formatting completes");

    value.Format("%.0f", 1.0);
    Check(strcmp(value.m_chars, "1") == 0,
          "String::FormatV handles zero floating precision");

    return s_failures != 0;
}
