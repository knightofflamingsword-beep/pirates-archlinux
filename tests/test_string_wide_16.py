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

static inline int HarnessVswprintf(wchar_t* output, const wchar_t* format, va_list args) {
    if (format[0] == L'%' && format[1] == L'S' && format[2] == 0) {
        const char* input = va_arg(args, const char*);
        int length = 0;
        if (input != NULL) {
            while (input[length] != 0) {
                output[length] = static_cast<unsigned char>(input[length]);
                ++length;
            }
        }
        output[length] = 0;
        return length;
    }
    output[0] = 0;
    return -1;
}
static inline int HarnessSwprintf(wchar_t* output, const wchar_t* format, ...) {
    va_list args;
    va_start(args, format);
    int length = HarnessVswprintf(output, format, args);
    va_end(args);
    return length;
}
static inline int HarnessVsprintf(char* output, const char* format, va_list args) {
    if (std::strcmp(format, "%S") == 0) {
        const wchar_t* input = va_arg(args, const wchar_t*);
        int length = 0;
        if (input != NULL) {
            while (input[length] != 0) {
                if (input[length] > 0x7f) return -1;
                output[length] = static_cast<char>(input[length]);
                ++length;
            }
        }
        output[length] = 0;
        return length;
    }
    if (std::strcmp(format, "%I64d|%S|%hs") == 0) {
        long long number = va_arg(args, long long);
        const wchar_t* wide = va_arg(args, const wchar_t*);
        const char* narrow = va_arg(args, const char*);
        char numberText[64];
        int numberLength = std::snprintf(numberText, sizeof(numberText), "%lld", number);
        if (numberLength < 0) return -1;
        std::memcpy(output, numberText, static_cast<size_t>(numberLength));
        int length = numberLength;
        output[length++] = '|';
        if (wide != NULL) {
            while (*wide != 0) {
                if (*wide > 0x7f) return -1;
                output[length++] = static_cast<char>(*wide++);
            }
        }
        output[length++] = '|';
        if (narrow != NULL) {
            while (*narrow != 0) output[length++] = *narrow++;
        }
        output[length] = 0;
        return length;
    }
    return std::vsnprintf(output, 8192, format, args);
}
#define vswprintf HarnessVswprintf
#define swprintf HarnessSwprintf
#define vsprintf HarnessVsprintf
extern "C" char* _strnset(char* text, int c, size_t count);
extern "C" int _wtoi(const wchar_t* text);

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

    String formatted;
    formatted.Format("%I64d|%S|%hs", static_cast<__int64>(1234567890123LL), L"Hi", "ok");

    std::printf("%zu\\t", sizeof(wchar_t));
    PrintNarrow(narrowed);
    std::printf("\\t");
    PrintWide(widened);
    std::printf("\\t");
    PrintNarrow(formatted);
    std::printf("\\n");
    return 0;
}
"""


class StringWide16Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = next((shutil.which(name) for name in ("c++", "g++", "clang++") if shutil.which(name)), None)
        if compiler is None:
            raise unittest.SkipTest("no C++ compiler available")

        crt = (ROOT / "linux/winshim/crt.cpp").read_text(encoding="utf-8")
        strnset = re.search(r'extern "C" char\* _strnset\(.*?\n\}', crt, re.S)
        wtoi = re.search(r'extern "C" int PiratesWtoi\(.*?\n\}', crt, re.S)
        if strnset is None or wtoi is None:
            raise AssertionError("_strnset/PiratesWtoi not found in crt.cpp")

        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        directory = Path(cls.temp.name)
        (directory / "shim.h").write_text(SHIM, encoding="utf-8")
        (directory / "driver.cpp").write_text(DRIVER, encoding="utf-8")
        (directory / "crt_excerpt.cpp").write_text(
            strnset.group(0) + "\n\n" + wtoi.group(0).replace("PiratesWtoi", "_wtoi") + "\n",
            encoding="utf-8",
        )
        cls.executable = directory / "string-wide-16"
        build = subprocess.run(
            [
                compiler, "-std=gnu++17", "-fshort-wchar", "-fno-rtti", "-fno-exceptions",
                "-w", "-O0", "-DPIRATES_BUGFIX", "-DPIRATES_MODERN", "-I", str(ROOT / "src"),
                "-include", str(directory / "shim.h"), str(directory / "driver.cpp"),
                str(ROOT / "src/core/String.cpp"), str(directory / "crt_excerpt.cpp"),
                "-o", str(cls.executable),
            ],
            capture_output=True, text=True, timeout=180,
        )
        if build.returncode != 0:
            raise AssertionError("failed to compile the 16-bit String harness:\n" + build.stderr)

    def test_assignwide_assignnarrow_and_format_modifiers_in_production_string(self):
        result = subprocess.run([str(self.executable)], capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        wchar_size, narrow_hex, wide_hex, formatted_hex = result.stdout.decode("ascii").strip().split("\t")
        self.assertEqual(int(wchar_size), 2)
        self.assertEqual(bytes.fromhex(narrow_hex), b"Hi")
        self.assertEqual(wide_hex, "004f004b")
        self.assertEqual(bytes.fromhex(formatted_hex), b"1234567890123|Hi|ok")


if __name__ == "__main__":
    unittest.main()
