"""Production String/WideString contracts in the game's 16-bit wchar_t configuration."""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SHIM = r'''
#pragma once
#define __forceinline inline __attribute__((always_inline))
#define __declspec(x)
#define _alloca __builtin_alloca
typedef long long __int64;
#include <cstddef>
#include <cstdlib>
#include <cstring>
#include <cstdio>
#include <string>
#include <cstdarg>
#include <cctype>
#include <cwctype>
#include <cwchar>
#include <climits>

static inline size_t HarnessWcslen(const wchar_t* text) {
    size_t length = 0;
    while (text[length] != 0) ++length;
    return length;
}
static inline int HarnessWcscmp(const wchar_t* left, const wchar_t* right) {
    while (*left != 0 && *left == *right) { ++left; ++right; }
    return (int)*left - (int)*right;
}
static inline int HarnessWcsncmp(const wchar_t* left, const wchar_t* right, size_t count) {
    for (size_t i = 0; i < count; ++i) {
        if (left[i] != right[i] || left[i] == 0) return (int)left[i] - (int)right[i];
    }
    return 0;
}
static inline const wchar_t* HarnessWcschr(const wchar_t* text, wchar_t value) {
    for (;; ++text) {
        if (*text == value) return text;
        if (*text == 0) return NULL;
    }
}
static inline wchar_t* HarnessWcschr(wchar_t* text, wchar_t value) {
    return const_cast<wchar_t*>(HarnessWcschr(static_cast<const wchar_t*>(text), value));
}
static inline int HarnessIswdigit(wint_t value) { return value >= L'0' && value <= L'9'; }
#define wcslen HarnessWcslen
#define wcscmp HarnessWcscmp
#define wcsncmp HarnessWcsncmp
#define wcschr HarnessWcschr
#define iswdigit HarnessIswdigit
extern "C" int PiratesVsprintf(char*, const char*, va_list);
extern "C" int PiratesVsnprintf(char*, size_t, const char*, va_list);
extern "C" int PiratesVswprintf(wchar_t*, const wchar_t*, va_list);
extern "C" int PiratesSwprintf(wchar_t*, const wchar_t*, ...);
#define vsprintf PiratesVsprintf
#define vsnprintf PiratesVsnprintf
#define vswprintf PiratesVswprintf
#define swprintf PiratesSwprintf
extern "C" char* _strnset(char*, int, size_t);
extern "C" int _wtoi(const wchar_t*);
'''

DRIVER = r"""
#include <cstdio>
#include "core/String.h"

static void PrintNarrow(const String& text) {
    for (int i = 0; i < text.Length(); ++i)
        std::printf("%02x", static_cast<unsigned char>(text.m_chars[i]));
}
static void PrintWide(const WideString& text) {
    for (int i = 0; i < text.Length(); ++i)
        std::printf("%04x", static_cast<unsigned int>(text.m_chars[i]));
}
int main() {
    if (sizeof(wchar_t) != 2) return 2;
    String narrowed;
    narrowed.AssignWide(L"Hi");
    WideString widened;
    widened.AssignNarrow("OK");

    WideString original(L"wide");
    WideString copied(original);
    copied += L":";
    WideString suffix(L"ok");
    copied += suffix;
    WideString assigned;
    assigned = copied;
    int copyTerminated = assigned.m_chars[assigned.Length()] == 0;

    String formatted;
    formatted.Format("%I64d|%S|%hs", static_cast<__int64>(1234567890123LL), L"Hi", "ok");
    WideString wideFormatted;
    wideFormatted.Format(L"%I64d|%s", static_cast<__int64>(42), L"wide");

    std::printf("%zu\t", sizeof(wchar_t));
    PrintNarrow(narrowed);
    std::printf("\t");
    PrintWide(widened);
    std::printf("\t%d\t%d\t", assigned.Length(), copyTerminated);
    PrintWide(assigned);
    std::printf("\t");
    PrintNarrow(formatted);
    std::printf("\t");
    PrintWide(wideFormatted);
    std::printf("\t%d\t%d\n", wideFormatted.Length(),
                wideFormatted.m_chars[wideFormatted.Length()] == 0 ? 1 : 0);
    return 0;
}
"""

def extract_cpp_definition(source: str, marker: str) -> str:
    """Extract one complete production C++ definition."""
    start = source.find(marker)
    if start < 0:
        raise AssertionError(f"production definition not found: {marker}")
    opening = source.find("{", start)
    if opening < 0:
        raise AssertionError(f"opening brace not found: {marker}")
    depth, state, escaped, i = 0, "code", False, opening
    while i < len(source):
        c = source[i]
        n = source[i + 1] if i + 1 < len(source) else ""
        if state == "line":
            if c == "\n": state = "code"
        elif state == "block":
            if c == "*" and n == "/": state = "code"; i += 1
        elif state in ("string", "char"):
            if escaped: escaped = False
            elif c == "\\": escaped = True
            elif (state == "string" and c == '"') or (state == "char" and c == "'"): state = "code"
        else:
            if c == "/" and n == "/": state = "line"; i += 1
            elif c == "/" and n == "*": state = "block"; i += 1
            elif c == '"': state = "string"
            elif c == "'": state = "char"
            elif c == "{": depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0: return source[start:i + 1]
        i += 1
    raise AssertionError(f"unterminated production definition: {marker}")


class StringWide16Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = next((shutil.which(n) for n in ("c++", "g++", "clang++") if shutil.which(n)), None)
        if compiler is None:
            raise unittest.SkipTest("no C++ compiler available")
        crt = (ROOT / "linux/winshim/crt.cpp").read_text(encoding="utf-8")
        extract = lambda marker: extract_cpp_definition(crt, marker)
        max_formatted_output = re.search(
            r"static const size_t kMaxFormattedOutput\s*=\s*[^;]+;", crt
        )
        if max_formatted_output is None:
            raise AssertionError("kMaxFormattedOutput declaration not found in crt.cpp")
        output = extract("struct Output {") + ";"
        format_one = extract("static bool FormatOne(std::string* output, const char* format, ...) {")
        formatter_impl = extract("static int FormatMicrosoftImpl(char* buffer, size_t size, const char* format, va_list args) {")
        formatter = extract("static int FormatMicrosoft(char* buffer, size_t size, const char* format, va_list args) {")
        wcslen = extract('extern "C" size_t PiratesWcslen(const wchar_t* text) {')
        vswprintf = extract('extern "C" int PiratesVswprintf(wchar_t* buffer, const wchar_t* format, va_list args) {')
        swprintf = extract('extern "C" int PiratesSwprintf(wchar_t* buffer, const wchar_t* format, ...) {')
        vsprintf = extract('extern "C" int PiratesVsprintf(char* buffer, const char* format, va_list args) {')
        vsnprintf = extract('extern "C" int PiratesVsnprintf(char* buffer, size_t size, const char* format, va_list args) {')
        strnset = extract('extern "C" char* _strnset(char* text, int c, size_t count) {')
        wtoi = extract('extern "C" int PiratesWtoi(const wchar_t* text) {')

        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        d = Path(cls.temp.name)
        (d / "shim.h").write_text(SHIM, encoding="utf-8")
        (d / "driver.cpp").write_text(DRIVER, encoding="utf-8")
        # These fixtures are ASCII, so only the code-page mapping edge is stubbed.
        # The formatter bodies and the vsprintf/vswprintf entry points are extracted from production crt.cpp.
        crt_adapter = r"""
#include <cstddef>
#include <cstdint>
#include <climits>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <cstring>
#include <string>
#undef vsnprintf
char WideToWindows1251(unsigned int value) {
    return value <= 0x7f ? static_cast<char>(value) : '?';
}
unsigned int Windows1251ToWide(unsigned char value) { return value; }
""" + "\n\n".join((max_formatted_output.group(0), output, format_one, formatter_impl, formatter, wcslen, vswprintf, swprintf, vsnprintf, vsprintf,
                   strnset, wtoi.replace("PiratesWtoi", "_wtoi"))) + "\n"
        (d / "crt_excerpt.cpp").write_text(crt_adapter, encoding="utf-8")
        cls.exe = d / "string-wide-16"
        build = subprocess.run(
            [compiler, "-std=gnu++17", "-fshort-wchar", "-fno-rtti", "-fno-exceptions",
             "-w", "-O0", "-DPIRATES_BUGFIX", "-DPIRATES_MODERN", "-I", str(ROOT / "src"),
             "-include", str(d / "shim.h"), str(d / "driver.cpp"),
             str(ROOT / "src/core/String.cpp"), str(d / "crt_excerpt.cpp"), "-o", str(cls.exe)],
            capture_output=True, text=True, timeout=180,
        )
        if build.returncode:
            raise AssertionError("failed to compile the production String/winshim harness:\n" + build.stderr)

    def test_widestring_copy_append_length_and_terminator(self):
        result = subprocess.run([str(self.exe)], capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        fields = result.stdout.decode("ascii").strip().split("\t")
        wchar_size, narrow, wide, length, terminated, copied = fields[:6]
        self.assertEqual(int(wchar_size), 2)
        self.assertEqual((int(length), terminated), (7, "1"))
        self.assertEqual(copied, "0077006900640065003a006f006b")
        self.assertEqual(bytes.fromhex(narrow), b"Hi")
        self.assertEqual(wide, "004f004b")

    def test_format_uses_production_winshim_crt_for_narrow_and_wide_strings(self):
        result = subprocess.run([str(self.exe)], capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        fields = result.stdout.decode("ascii").strip().split("\t")
        narrow_format, wide_format, wide_length, wide_terminated = fields[6:]
        self.assertEqual(bytes.fromhex(narrow_format), b"1234567890123|Hi|ok")
        self.assertEqual(wide_format, "00340032007c0077006900640065")
        self.assertEqual((int(wide_length), wide_terminated), (7, "1"))


if __name__ == "__main__":
    unittest.main()
