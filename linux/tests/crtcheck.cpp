// Characterization tests for the Microsoft CRT dialect implemented by linux/winshim/crt.cpp.
// pirates_linux.h force-includes pirates_crt.h, which routes the standard names used below into the shim.
#include <windows.h>

#include <stdio.h>
#include <string.h>
#include <wchar.h>
#include <limits.h>

static int s_failures;

static void Check(bool ok, const char* what) {
    printf("%s: %s\n", ok ? "ok  " : "FAIL", what);
    s_failures += !ok;
}

int main() {
    char buf[256];

    // ---- printf: Microsoft's 64-bit and long dialect.
    Check(snprintf(buf, sizeof(buf), "%I64d", -1234567890123LL) == 14 &&
              strcmp(buf, "-1234567890123") == 0,
          "%I64d is a 64-bit signed conversion");
    Check(snprintf(buf, sizeof(buf), "%I64u", 18446744073709551615ULL) == 20 &&
              strcmp(buf, "18446744073709551615") == 0,
          "%I64u is a 64-bit unsigned conversion");
    Check(snprintf(buf, sizeof(buf), "%I64x", 0xABCDEF1234567890ULL) == 16 &&
              strcmp(buf, "abcdef1234567890") == 0,
          "%I64x is 64-bit hexadecimal");
    Check(snprintf(buf, sizeof(buf), "%ld", -5) == 2 && strcmp(buf, "-5") == 0,
          "%ld consumes the game's 32-bit Windows long argument");
    Check(snprintf(buf, sizeof(buf), "%hd", 65535) == 2 && strcmp(buf, "-1") == 0,
          "%hd narrows to a short");
    Check(snprintf(buf, sizeof(buf), "%zd", 42LL) == 2 && strcmp(buf, "42") == 0,
          "%zd follows the shim's pointer-sized integer path");

    // ---- printf: narrow/wide string and character conversions.
    Check(snprintf(buf, sizeof(buf), "%s", "hello") == 5 && strcmp(buf, "hello") == 0,
          "%s is a narrow string");
    Check(snprintf(buf, sizeof(buf), "%S", L"hello") == 5 && strcmp(buf, "hello") == 0,
          "%S narrows a wide string");
    Check(snprintf(buf, sizeof(buf), "%hs", "hi") == 2 && strcmp(buf, "hi") == 0,
          "%hs forces a narrow string");
    Check(snprintf(buf, sizeof(buf), "%ls", L"hi") == 2 && strcmp(buf, "hi") == 0,
          "%ls forces a wide string");
    // "Привет" narrows to CP1251 CF F0 E8 E2 E5 F2.
    Check(snprintf(buf, sizeof(buf), "%S", L"\x041F\x0440\x0438\x0432\x0435\x0442") == 6 &&
              (unsigned char)buf[0] == 0xCF && (unsigned char)buf[1] == 0xF0 &&
              (unsigned char)buf[2] == 0xE8 && (unsigned char)buf[3] == 0xE2 &&
              (unsigned char)buf[4] == 0xE5 && (unsigned char)buf[5] == 0xF2,
          "%S narrows Cyrillic to Windows-1251");
    Check(snprintf(buf, sizeof(buf), "%c", 'A') == 1 && buf[0] == 'A',
          "%c is a narrow character");
    Check(snprintf(buf, sizeof(buf), "%C", 0x041F) == 1 && (unsigned char)buf[0] == 0xCF,
          "%C narrows a wide character to CP1251");
    Check(snprintf(buf, sizeof(buf), "%p", (void*)(uintptr_t)0x12AB) == 16 &&
              strcmp(buf, "00000000000012AB") == 0,
          "%p is 16 upper-case hexadecimal digits without 0x");

    // ---- printf: flags, width, precision, %% and %n pass through.
    Check(snprintf(buf, sizeof(buf), "%05d", 42) == 5 && strcmp(buf, "00042") == 0, "zero padding");
    Check(snprintf(buf, sizeof(buf), "%-6d|", 7) == 7 && strcmp(buf, "7     |") == 0,
          "left justification");
    Check(snprintf(buf, sizeof(buf), "%.3s", "hello") == 3 && strcmp(buf, "hel") == 0,
          "string precision");
    Check(snprintf(buf, sizeof(buf), "%#x", 255) == 4 && strcmp(buf, "0xff") == 0,
          "alternate hexadecimal form");
    Check(snprintf(buf, sizeof(buf), "%*d", 5, 42) == 5 && strcmp(buf, "   42") == 0,
          "star width");
    Check(snprintf(buf, sizeof(buf), "100%%") == 4 && strcmp(buf, "100%") == 0,
          "%% is a literal percent");
    int written = 0;
    Check(snprintf(buf, sizeof(buf), "ab%ncd", &written) == 4 && written == 2 &&
              strcmp(buf, "abcd") == 0,
          "%n reports the length so far");
    Check(snprintf(buf, sizeof(buf), "%q") == 2 && strcmp(buf, "%q") == 0,
          "an unknown conversion is copied literally");

    // ---- snprintf: needed length and terminating NUL after truncation.
    memset(buf, 'X', sizeof(buf));
    Check(snprintf(buf, 3, "hello") == 5 && buf[0] == 'h' && buf[1] == 'e' && buf[2] == '\0',
          "snprintf returns the needed length and terminates truncated output");

    // ---- _snprintf: -1 when cut, and no terminator unless there is room.
    char shortBuffer[8];
    memset(shortBuffer, 'X', sizeof(shortBuffer));
    Check(_snprintf(shortBuffer, 8, "hello") == 5 && strcmp(shortBuffer, "hello") == 0,
          "_snprintf fits and terminates");
    memset(shortBuffer, 'X', sizeof(shortBuffer));
    Check(_snprintf(shortBuffer, 3, "hello") == -1 && memcmp(shortBuffer, "hel", 3) == 0 && shortBuffer[3] == 'X',
          "_snprintf returns -1 and does not terminate when cut");
    memset(shortBuffer, 'X', sizeof(shortBuffer));
    Check(_snprintf(shortBuffer, 5, "hello") == 5 && memcmp(shortBuffer, "hello", 5) == 0 && shortBuffer[5] == 'X',
          "_snprintf exactly filling the buffer returns the length without a terminator");
    Check(_snprintf(NULL, 0, "hello") == 5, "_snprintf sizes with a NULL buffer");

    // ---- _snprintf_s: terminated output, -1 when the count or buffer cuts it.
    memset(shortBuffer, 'X', sizeof(shortBuffer));
    Check(_snprintf_s(shortBuffer, 8, _TRUNCATE, "hello") == 5 && strcmp(shortBuffer, "hello") == 0,
          "_snprintf_s fits and terminates");
    memset(shortBuffer, 'X', sizeof(shortBuffer));
    Check(_snprintf_s(shortBuffer, 3, _TRUNCATE, "hello") == -1 &&
              shortBuffer[0] == 'h' && shortBuffer[1] == 'e' && shortBuffer[2] == '\0',
          "_snprintf_s terminates even when it returns -1");
    memset(shortBuffer, 'X', sizeof(shortBuffer));
    Check(_snprintf_s(shortBuffer, 8, 2, "hello") == -1 &&
              shortBuffer[0] == 'h' && shortBuffer[1] == 'e' && shortBuffer[2] == '\0',
          "_snprintf_s honours the count limit");

    // ---- swprintf: in a wide format %s is wide and %S is narrow.
    wchar_t wide[64];
    Check(swprintf(wide, L"%d", 42) == 2 && wide[0] == L'4' && wide[1] == L'2' && wide[2] == 0,
          "swprintf formats numbers");
    Check(swprintf(wide, L"%s", L"hi") == 2 && wide[0] == L'h' && wide[1] == L'i',
          "wide %s is a wide string");
    Check(swprintf(wide, L"%S", "hi") == 2 && wide[0] == L'h' && wide[1] == L'i',
          "wide %S is a narrow string");
    Check(swprintf(wide, L"%I64d", -1LL) == 2 && wide[0] == L'-' && wide[1] == L'1',
          "wide %I64d formats a 64-bit value");
    Check(swprintf(wide, L"%s", L"\x041F\x0440") == 2 &&
              wide[0] == 0x041F && wide[1] == 0x0440,
          "wide %s preserves Cyrillic code points");

    // ---- printf: long output, floating formats, dynamic width and guarded boundaries.
    char longText[4097];
    char longOutput[4097];
    memset(longText, 'L', sizeof(longText) - 1);
    longText[sizeof(longText) - 1] = '\0';
    Check(snprintf(longOutput, sizeof(longOutput), "%s", longText) == 4096 &&
              memcmp(longOutput, longText, sizeof(longText)) == 0,
          "long narrow strings are not truncated by an intermediate buffer");

    wchar_t longWide[1501];
    char wideOutput[1501];
    for (size_t i = 0; i < sizeof(longWide) / sizeof(longWide[0]) - 1; ++i) longWide[i] = L'W';
    longWide[1500] = 0;
    Check(snprintf(wideOutput, sizeof(wideOutput), "%S", longWide) == 1500 &&
              strlen(wideOutput) == 1500 && wideOutput[1499] == 'W',
          "long %S output is sized after wide-to-CP1251 conversion");

    const char utf8Text[] = u8"Пиратский корабль 🌊";
    char utf8Output[sizeof(utf8Text)];
    Check(snprintf(utf8Output, sizeof(utf8Output), "%s", utf8Text) ==
              (int)strlen(utf8Text) && memcmp(utf8Output, utf8Text, sizeof(utf8Text)) == 0,
          "UTF-8 passed through %s remains byte-for-byte unchanged");

    Check(snprintf(buf, sizeof(buf), "%F", 1.25) == 8 && strcmp(buf, "1.250000") == 0,
          "%F uses fixed-point floating formatting");
    Check(snprintf(buf, sizeof(buf), "%a", 1.5) == 8 && strcmp(buf, "0x1.8p+0") == 0,
          "%a formats hexadecimal floating point");
    Check(snprintf(buf, sizeof(buf), "%A", 1.5) == 8 && strcmp(buf, "0X1.8P+0") == 0,
          "%A formats uppercase hexadecimal floating point");

    char longFloat[1600];
    int longFloatLength = snprintf(longFloat, sizeof(longFloat), "%.*F", 1500, 1.25);
    Check(longFloatLength == 1502 && strlen(longFloat) == (size_t)longFloatLength &&
              longFloat[0] == '1' && longFloat[1] == '.' && longFloat[2] == '2',
          "large floating precision is not truncated at 1023 bytes");

    Check(snprintf(buf, sizeof(buf), "%*s", 8, "abc") == 8 && strcmp(buf, "     abc") == 0,
          "positive dynamic width right-justifies");
    Check(snprintf(buf, sizeof(buf), "%*.*s", -8, -1, "abc") == 8 && strcmp(buf, "abc     ") == 0,
          "negative dynamic width left-justifies and negative precision is omitted");

    memset(buf, 'X', sizeof(buf));
    int invalidWidthResult = snprintf(buf, sizeof(buf), "abc%*d", INT_MIN, 1);
    Check(invalidWidthResult == -1 && buf[0] == '\0',
          "formatting errors leave a bounded destination as an empty string");

    char overLimit[64];
    memset(overLimit, 'X', sizeof(overLimit));
    int overLimitResult = snprintf(overLimit, sizeof(overLimit), "%.*s", 1048577, "x");
    Check(overLimitResult == -1 && overLimit[0] == '\0',
          "formatting rejects precision above the documented one-MiB limit");

    memset(overLimit, 'X', sizeof(overLimit));
    int overWidthResult = snprintf(overLimit, sizeof(overLimit), "%1048577d", 1);
    Check(overWidthResult == -1 && overLimit[0] == '\0',
          "formatting rejects width above the documented one-MiB limit");

    char guarded[12];
    memset(guarded, '#', sizeof(guarded));
    int guardedLength = snprintf(guarded + 2, 4, "%s", "abcdef");
    Check(guardedLength == 6 && guarded[0] == '#' && guarded[1] == '#' &&
              guarded[2] == 'a' && guarded[3] == 'b' && guarded[4] == 'c' &&
              guarded[5] == '\0' && guarded[6] == '#' && guarded[11] == '#',
          "bounded output leaves canaries intact at an undersized buffer boundary");

    // ---- Integer conversions.
    Check(strcmp(_itoa(255, buf, 16), "ff") == 0, "_itoa hexadecimal is lower-case");
    Check(strcmp(_itoa(-255, buf, 10), "-255") == 0, "_itoa decimal keeps the sign");
    Check(strcmp(_itoa(-255, buf, 16), "ffffff01") == 0,
          "_itoa non-decimal conversion is unsigned 32-bit two's complement");
    Check(strcmp(_itoa(0, buf, 2), "0") == 0, "_itoa zero");
    Check(strcmp(_i64toa(0x100000000LL, buf, 16), "100000000") == 0, "_i64toa 64-bit hexadecimal");
    Check(strcmp(_i64toa(-1, buf, 10), "-1") == 0, "_i64toa negative decimal");
    Check(_atoi64("-9223372036854775808") == (-9223372036854775807LL - 1),
          "_atoi64 reads LLONG_MIN");
    Check(_atoi64("123abc") == 123, "_atoi64 stops at the first non-digit");

    // ---- Path decomposition and composition.
    char drive[8], dir[128], fname[128], ext[32];
    _splitpath("C:\\dir\\sub\\file.txt", drive, dir, fname, ext);
    Check(strcmp(drive, "C:") == 0 && strcmp(dir, "\\dir\\sub\\") == 0 &&
              strcmp(fname, "file") == 0 && strcmp(ext, ".txt") == 0,
          "_splitpath splits drive, directory, name and extension");
    _splitpath("file.txt", drive, dir, fname, ext);
    Check(drive[0] == '\0' && dir[0] == '\0' && strcmp(fname, "file") == 0 &&
              strcmp(ext, ".txt") == 0,
          "_splitpath handles no drive or directory");
    _splitpath("a.b.c", drive, dir, fname, ext);
    Check(strcmp(fname, "a.b") == 0 && strcmp(ext, ".c") == 0,
          "_splitpath splits at the last dot");
    _splitpath("noext", drive, dir, fname, ext);
    Check(strcmp(fname, "noext") == 0 && ext[0] == '\0',
          "_splitpath handles no extension");
    _makepath(buf, "C", "\\dir\\", "file", ".txt");
    Check(strcmp(buf, "C:\\dir\\file.txt") == 0, "_makepath joins the path parts");
    _makepath(buf, "", "dir", "file", "txt");
    Check(strcmp(buf, "dir\\file.txt") == 0, "_makepath adds the separator and extension dot");

    // ---- Bit rotation and floating-point control stubs.
    Check(_rotl(0x12345678u, 4) == 0x23456781u, "_rotl rotates left");
    Check(_rotr(0x12345678u, 4) == 0x81234567u, "_rotr rotates right");
    Check(_rotl(0x12345678u, 32) == 0x12345678u && _rotl(0x12345678u, 0) == 0x12345678u,
          "_rotl masks shifts to 0..31");
    Check(_controlfp(0, 0) == _PC_53 && _control87(0, 0) == _PC_53 && _clearfp() == 0,
          "floating-point control reports 53-bit precision and no pending flags");

    // ---- Aligned allocation.
    void* block = _aligned_malloc(100, 64);
    Check(block != NULL && ((uintptr_t)block % 64) == 0 && _msize(block) >= 100,
          "_aligned_malloc aligns and _msize reports at least the requested size");
    _aligned_free(block);

    // ---- Secure wide-string copies and case-insensitive helpers.
    wchar_t to[8];
    Check(wcscpy_s(to, 4, L"abc") == 0 && to[0] == L'a' && to[3] == 0,
          "wcscpy_s copies when it fits");
    Check(wcscpy_s(to, 3, L"abc") == 34 && to[0] == 0,
          "wcscpy_s empties and reports ERANGE when too long");
    Check(wcscpy_s(to, 0, L"x") == 22,
          "wcscpy_s reports EINVAL for a zero size");
    wchar_t joined[8] = L"ab";
    Check(wcscat_s(joined, 8, L"cd") == 0 && wcscmp(joined, L"abcd") == 0,
          "wcscat_s appends when it fits");
    Check(wcscat_s(joined, 4, L"x") == 22 && wcscmp(joined, L"abcd") == 0,
          "wcscat_s reports EINVAL when the existing text fills the destination");
    Check(_wcsicmp(L"ABC", L"abc") == 0 && _wcsicmp(L"abc", L"abd") < 0,
          "_wcsicmp folds ASCII case");
    Check(_wtoi(L"  -42xyz") == -42, "_wtoi skips spaces and stops at the first non-digit");
    Check(iswdigit(L'5') && !iswdigit(L'a'), "iswdigit recognizes only decimal digits");

    return s_failures != 0;
}
