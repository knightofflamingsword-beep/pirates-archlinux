"""Behavioural tests for the game's String class (src/core/String.cpp).

String is the text foundation under the Russian localization: wrapping, searching
and the FPK/INI name scramble run through it. The class is CRT-only, so the test
compiles the real String.cpp with a small stdin/stdout driver, the production flags
PIRATES_BUGFIX/PIRATES_MODERN, and the real _strnset/_wtoi from linux/winshim/crt.cpp.
Only narrow (char) paths are exercised; wide paths route to winshim's 16-bit-wchar
implementations in production and are out of scope. Skipped without a C++ compiler.
"""

import random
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
#include <cwctype>
#include <cwchar>
static inline int HarnessVswprintf(wchar_t* b, const wchar_t* f, va_list a){ return vswprintf(b,4096,f,a); }
static inline int HarnessSwprintf(wchar_t* b, const wchar_t* f, ...){ va_list a; va_start(a,f); int n=HarnessVswprintf(b,f,a); va_end(a); return n; }
#define vswprintf HarnessVswprintf
#define swprintf HarnessSwprintf
extern "C" char* _strnset(char* text, int c, size_t count);
extern "C" int _wtoi(const wchar_t* text);
'''

DRIVER = r'''
#include "core/String.h"
#include <cstdio>
#include <string>
#include <vector>
static int HD(int c){ if(c>='0'&&c<='9')return c-'0'; if(c>='a'&&c<='f')return c-'a'+10; if(c>='A'&&c<='F')return c-'A'+10; return -1; }
static bool HX(const std::string& l, std::string* o){ if(l.size()%2)return false; o->clear();
    for(size_t i=0;i<l.size();i+=2){int h=HD(l[i]),k=HD(l[i+1]); if(h<0||k<0)return false; o->push_back((char)(h*16+k));} return true; }
static void PH(const String& s){ for(int i=0;i<s.Length();i++) std::printf("%02x",(unsigned char)s.m_chars[i]); }
static std::vector<std::string> SP(const std::string& l){ std::vector<std::string> p; std::string c;
    for(char ch:l){ if(ch=='\t'){p.push_back(c);c.clear();} else c.push_back(ch);} p.push_back(c); return p; }
static void CallFormatV(String& s,const char* format,...){ va_list args; va_start(args,format); s.FormatV(format,args); va_end(args); }
int main(){ std::string line; int ch;
    while(true){ line.clear(); while((ch=std::fgetc(stdin))!=EOF && ch!='\n'){ if(ch!='\r')line.push_back((char)ch);}
        if(line.empty()){ if(std::feof(stdin))break; continue; }
        std::vector<std::string> p=SP(line); const std::string& op=p[0]; std::string a,b,c;
        if(p.size()>1)HX(p[1],&a); if(p.size()>2)HX(p[2],&b); if(p.size()>3)HX(p[3],&c);
        if(op=="wrap"){ String s(a.c_str()); int n=s.WordWrap(std::stoi(p[2])); std::printf("%d\t",n); PH(s); std::printf("\n"); }
        else if(op=="find"){ String s(a.c_str()); std::printf("%d\n", s.Find(b.c_str(), p.size()>3?std::stoi(p[3]):0)); }
        else if(op=="findc"){ String s(a.c_str()); std::printf("%d\n", s.Find(b[0], p.size()>3?std::stoi(p[3]):0)); }
        else if(op=="oneof"){ String s(a.c_str()); std::printf("%d\n", s.FindOneOf(b.c_str(), p.size()>3?std::stoi(p[3]):0)); }
        else if(op=="rfind"){ String s(a.c_str()); std::printf("%d\n", s.ReverseFind(b[0], p.size()>3?std::stoi(p[3]):-1)); }
        else if(op=="count"){ String s(a.c_str()); std::printf("%d\n", s.Count(b[0], p.size()>3?std::stoi(p[3]):0)); }
        else if(op=="mid"){ String s(a.c_str()); String r=s.Mid(std::stoi(p[2]),std::stoi(p[3])); PH(r); std::printf("\n"); }
        else if(op=="left"){ String s(a.c_str()); String r=s.Left(std::stoi(p[2])); PH(r); std::printf("\n"); }
        else if(op=="right"){ String s(a.c_str()); String r=s.Right(std::stoi(p[2])); PH(r); std::printf("\n"); }
        else if(op=="crypt"){ String s(a.c_str()); s.Encrypt(); PH(s); std::printf("\t"); s.Decrypt(); PH(s); std::printf("\n"); }
        else if(op=="parseint"){ String s(a.c_str()); std::printf("%d\n", s.ParseInt(std::stoi(p[2]))); }
        else if(op=="ext"){ String s(a.c_str()); String r=s.Extension(); PH(r); std::printf("\n"); }
        else if(op=="unescape"){ String s(a.c_str()); s.Unescape(); PH(s); std::printf("\n"); }
        else if(op=="cap"){ std::printf("%d\n", String::CapacityFor(std::stoi(p[1]))); }
        else if(op=="construct"){ String sized(a.c_str(),std::stoi(p[2])); String repeated((char)std::stoi(p[3]),std::stoi(p[4])); PH(sized); std::printf("\t%d\t",sized.Length()); PH(repeated); std::printf("\t%d\n",repeated.Length()); }
        else if(op=="concat"){ String lhs(a.c_str()),rhs(b.c_str()); String joined=lhs+rhs; String withChar=lhs+'!'; PH(joined); std::printf("\t"); PH(withChar); std::printf("\n"); }
        else if(op=="long"){ String s(a.c_str()); std::printf("%d\t%d\t%d\t",s.Length(),s.Capacity(),s.m_chars[s.Length()]==0); PH(s); std::printf("\n"); }
        else if(op=="life"){ String s(a.c_str()); String copy(s); String assigned; assigned=copy; assigned+=b.c_str(); assigned.AppendChar('!'); std::printf("%d\t%d\t%d\t",assigned.Length(),assigned.Capacity(),assigned.m_chars[assigned.Length()]==0); PH(copy); std::printf("\t"); PH(assigned); std::printf("\t"); assigned.Clear(); assigned.AppendChar('R'); std::printf("%d\t",assigned.Length()); PH(assigned); std::printf("\n"); }
        else if(op=="insertc"){ String s(a.c_str()); s.Insert(std::stoi(p[2]),(char)std::stoi(p[3])); PH(s); std::printf("\n"); }
        else if(op=="inserts"){ String s(a.c_str()); s.Insert(std::stoi(p[2]),c.c_str()); PH(s); std::printf("\n"); }
        else if(op=="delete"){ String s(a.c_str()); s.Delete(std::stoi(p[2]),std::stoi(p[3])); PH(s); std::printf("\n"); }
        else if(op=="erase"){ String s(a.c_str()); s.EraseAll(b.c_str()); PH(s); std::printf("\n"); }
        else if(op=="replacec"){ String s(a.c_str()); int n=s.Replace((char)std::stoi(p[2]),(char)std::stoi(p[3])); std::printf("%d\t",n); PH(s); std::printf("\n"); }
        else if(op=="replaces"){ String s(a.c_str()); int n=s.Replace(b.c_str(),c.c_str()); std::printf("%d\t",n); PH(s); std::printf("\n"); }
        else if(op=="collapse"){ String s(a.c_str()); int n=s.CollapseRuns((char)std::stoi(p[2])); std::printf("%d\t",n); PH(s); std::printf("\n"); }
        else if(op=="trimspace"){ String s(a.c_str()); s.TrimStart(); s.TrimEnd(); PH(s); std::printf("\n"); }
        else if(op=="trim"){ String s(a.c_str()); s.Trim((char)std::stoi(p[2])); PH(s); std::printf("\n"); }
        else if(op=="trimset"){ String s(a.c_str()); s.TrimStart(b.c_str()); s.TrimEnd(c.c_str()); PH(s); std::printf("\n"); }
        else if(op=="token"){ String s(a.c_str()); int pos=0; bool first=true; while(pos>=0){ String part=s.Tokenize(&pos,(char)std::stoi(p[2])); if(!first)std::printf("\t"); first=false; PH(part); } std::printf("\n"); }
        else if(op=="between"){ String s(a.c_str()); int pos=0; String part=s.Between(&pos,(char)std::stoi(p[2]),(char)std::stoi(p[3])); std::printf("%d\t",pos); PH(part); std::printf("\n"); }
        else if(op=="formatv"){ String s; CallFormatV(s,"%s:%02d","v",42); PH(s); std::printf("\t"); String init; init.InitFormat("%s:%d","init",7); PH(init); std::printf("\n"); }
        else if(op=="format"){ String s; s.Format("%s|%c|%d|%u|%x|%02d|%.2f|%%","txt",'Q',-7,9u,255u,4,1.25); PH(s); std::printf("\n"); }
        else if(op=="wide"){ WideString s(L"wide"); s+=L"!"; WideString copy(s); WideString f; f.Format(L"%ls:%d",L"ok",7); std::printf("%d\t%d\t",copy.Length(),copy.m_chars[copy.Length()]==0); for(int i=0;i<f.Length();i++)std::printf("%08x",(unsigned int)f.m_chars[i]); std::printf("\n"); }
        else std::printf("ERR\n");
        std::fflush(stdout);
    } return 0; }
'''


class StringClassTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = next((shutil.which(n) for n in ("c++", "g++", "clang++") if shutil.which(n)), None)
        if compiler is None:
            raise unittest.SkipTest("no C++ compiler available")
        crt = (ROOT / "linux/winshim/crt.cpp").read_text(encoding="utf-8")
        strnset = re.search(r'extern "C" char\* _strnset\(.*?\n\}', crt, re.S)
        wtoi = re.search(r'extern "C" int PiratesWtoi\(.*?\n\}', crt, re.S)
        if not strnset or not wtoi:
            raise AssertionError("_strnset/PiratesWtoi not found in crt.cpp; update the extraction")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        d = Path(cls.temp.name)
        (d / "shim.h").write_text(SHIM, encoding="utf-8")
        (d / "crt_excerpt.cpp").write_text(
            strnset.group(0) + "\n\n" + wtoi.group(0).replace("PiratesWtoi", "_wtoi") + "\n", encoding="utf-8")
        (d / "driver.cpp").write_text(DRIVER, encoding="utf-8")
        cls.exe = d / "string_harness"
        build = subprocess.run(
            [compiler, "-std=gnu++17", "-fno-rtti", "-fno-exceptions", "-w", "-O0",
             "-DPIRATES_BUGFIX", "-DPIRATES_MODERN", "-I", str(ROOT / "src"),
             "-include", str(d / "shim.h"), str(d / "driver.cpp"),
             str(ROOT / "src/core/String.cpp"), str(d / "crt_excerpt.cpp"), "-o", str(cls.exe)],
            capture_output=True, text=True, timeout=180)
        if build.returncode != 0:
            raise AssertionError("failed to compile the String harness:\n" + build.stderr)

    def run_ops(self, lines):
        data = ("\n".join(lines) + "\n").encode("utf-8")
        r = subprocess.run([str(self.exe)], input=data, capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        return r.stdout.decode("ascii").split("\n")[:-1]

    def op(self, line):
        return self.run_ops([line])[0]

    @staticmethod
    def hx(b):
        return b.hex()

    def test_encrypt_matches_fpk_scramble_and_round_trips(self):
        # The FPK/INI name scramble: each byte +1, 0xFF wraps to 1 (skips the terminator).
        corpus = [bytes([b]) for b in range(1, 256)]
        corpus += ["Привет", "яЯ", "CityNames_ENU.txt", "a" * 300]
        corpus = [s.encode("cp1251") if isinstance(s, str) else s for s in corpus]
        lines = ["crypt\t" + self.hx(s) for s in corpus]
        for raw, out in zip(corpus, self.run_ops(lines)):
            enc, dec = out.split("\t")
            expected = bytes(1 if b == 0xFF else b + 1 for b in raw)
            self.assertEqual(bytes.fromhex(enc), expected, raw)
            self.assertEqual(bytes.fromhex(dec), raw, raw)

    def test_word_wrap_invariant_and_basics(self):
        self.assertEqual(self.op("wrap\t\t0"), "0\t")            # empty -> 0 lines
        rng = random.Random(56)
        words = ["aa", "bbbb", "c", "dddddd", "ee", "fff", "ggggg"]
        for _ in range(60):
            text = " ".join(rng.choice(words) for _ in range(rng.randint(1, 12)))
            text = text.replace(" ", rng.choice([" ", "  ", "\t"]))
            width = rng.randint(1, 12)
            out = self.op("wrap\t" + self.hx(text.encode("cp1251")) + "\t" + str(width))
            n, hexed = out.split("\t")
            result = bytes.fromhex(hexed)
            norm = re.sub(" +", " ", text.replace("\t", " ").strip(" "))
            # Breaks only replace spaces; the non-space content is preserved in order.
            self.assertEqual(result.replace(b"\n", b" "), norm.replace("\n", " ").encode("cp1251"))
            self.assertEqual(int(n), result.count(b"\n") + 1 if result else 0)

    def test_word_wrap_russian(self):
        out = self.op("wrap\t" + self.hx("Привет мир".encode("cp1251")) + "\t8")
        n, hexed = out.split("\t")
        self.assertEqual(int(n), 2)
        self.assertEqual(bytes.fromhex(hexed), "Привет\nмир".encode("cp1251"))

    def test_mid_left_right_clamp(self):
        s = self.hx(b"abcdef")
        self.assertEqual(self.op(f"mid\t{s}\t2\t3"), b"cde".hex())
        self.assertEqual(self.op(f"mid\t{s}\t-5\t3"), b"abc".hex())
        self.assertEqual(self.op(f"mid\t{s}\t4\t99"), b"ef".hex())
        self.assertEqual(self.op(f"mid\t{s}\t99\t3"), b"".hex())
        self.assertEqual(self.op(f"left\t{s}\t3"), b"abc".hex())
        self.assertEqual(self.op(f"right\t{s}\t3"), b"def".hex())

    def test_find_family_and_reverse_find_bound(self):
        s = self.hx(b"abcabc")
        self.assertEqual(self.op(f"find\t{s}\t{self.hx(b'bc')}\t0"), "1")
        self.assertEqual(self.op(f"find\t{s}\t{self.hx(b'bc')}\t2"), "4")
        self.assertEqual(self.op(f"find\t{s}\t{self.hx(b'zz')}\t0"), "-1")
        self.assertEqual(self.op(f"oneof\t{s}\t{self.hx(b'cb')}\t0"), "1")
        self.assertEqual(self.op(f"count\t{s}\t{self.hx(b'a')}\t0"), "2")
        # ReverseFind's default bound is exclusive: the last character is not searched.
        self.assertEqual(self.op(f"rfind\t{self.hx(b'cat')}\t{self.hx(b't')}"), "-1")
        self.assertEqual(self.op(f"rfind\t{self.hx(b'abcabc')}\t{self.hx(b'a')}\t5"), "3")

    def test_parse_int(self):
        self.assertEqual(self.op(f"parseint\t{self.hx(b'42')}\t10"), "42")
        self.assertEqual(self.op(f"parseint\t{self.hx(b'-10')}\t10"), "-10")
        self.assertEqual(self.op(f"parseint\t{self.hx(b'+42')}\t10"), "42")
        self.assertEqual(self.op(f"parseint\t{self.hx(b'ff')}\t16"), "255")
        self.assertEqual(self.op(f"parseint\t{self.hx(b'')}\t10"), "0")
        self.assertEqual(self.op(f"parseint\t{self.hx(b'10')}\t1"), "0")
        self.assertEqual(self.op(f"parseint\t{self.hx(b'10')}\t37"), "0")

    def test_extension(self):
        self.assertEqual(self.op(f"ext\t{self.hx(b'dir/file.txt')}"), b".txt".hex())
        self.assertEqual(self.op(f"ext\t{self.hx(b'dir\\file.txt')}"), b".txt".hex())
        self.assertEqual(self.op(f"ext\t{self.hx(b'dir.txt\\file')}"), b"".hex())
        self.assertEqual(self.op(f"ext\t{self.hx(b'file')}"), b"".hex())

    def test_unescape(self):
        self.assertEqual(self.op(f"unescape\t{self.hx(b'a\\nb')}"), b"a\nb".hex())
        self.assertEqual(self.op(f"unescape\t{self.hx(b'\\x41')}"), b"A".hex())
        self.assertEqual(self.op(f"unescape\t{self.hx(b'\\101')}"), b"A".hex())
        self.assertEqual(self.op(f"unescape\t{self.hx(b'\\q')}"), b"\\q".hex())

    def test_capacity_for_blocks(self):
        # Whole 32-byte blocks, less the terminator.
        for length in (0, 1, 30, 31, 32, 100):
            expected = ((((length + 1) + 31) & ~31)) - 1
            self.assertEqual(self.op(f"cap\t{length}"), str(expected))


    def test_lifecycle_copy_append_clear_and_terminator(self):
        out = self.op("life\t" + self.hx(b"base") + "\t" + self.hx(b"+tail"))
        length, capacity, terminated, copied, assigned, cleared_length, reused = out.split("\t")
        self.assertEqual(bytes.fromhex(copied), b"base")
        self.assertEqual(bytes.fromhex(assigned), b"base+tail!")
        self.assertEqual(int(length), len(b"base+tail!"))
        self.assertGreaterEqual(int(capacity), int(length))
        self.assertEqual(terminated, "1")
        self.assertEqual(cleared_length, "1")
        self.assertEqual(bytes.fromhex(reused), b"R")

    def test_legacy_utf8_indices_are_byte_offsets(self):
        raw = "AéB".encode("utf-8")
        self.assertEqual(self.op(f"find\t{self.hx(raw)}\t{self.hx(b'B')}\t0"), "3")
        self.assertEqual(self.op(f"mid\t{self.hx(raw)}\t1\t2"), self.hx("é".encode("utf-8")))
        self.assertEqual(self.op(f"mid\t{self.hx(raw)}\t1\t1"), self.hx("é".encode("utf-8")[:1]))
        self.assertEqual(self.op(f"left\t{self.hx(raw)}\t2"), self.hx(raw[:2]))
        self.assertEqual(self.op(f"right\t{self.hx(raw)}\t2"), self.hx(raw[-2:]))

    def test_legacy_utf8_multibyte_samples_are_opaque_bytes(self):
        samples = ["é", "Я", "€", "中", "🦜", "é", "Hello, мир! 中文"]
        for value in samples:
            raw = value.encode("utf-8")
            self.assertEqual(self.op(f"mid\t{self.hx(raw)}\t0\t{len(raw)}"), self.hx(raw))
            self.assertEqual(self.op(f"mid\t{self.hx(raw)}\t0\t{len(raw)-1}"), self.hx(raw[:-1]))
        for raw in (b"\xc0\xaf", b"\x80", b"\xe2\x82"):
            self.assertEqual(self.op(f"mid\t{self.hx(raw)}\t0\t{len(raw)}"), self.hx(raw))

    def test_insert_and_delete_boundaries(self):
        source = self.hx(b"abcd")
        self.assertEqual(self.op(f"insertc\t{source}\t-2\t88"), self.hx(b"Xabcd"))
        self.assertEqual(self.op(f"insertc\t{source}\t2\t88"), self.hx(b"abXcd"))
        self.assertEqual(self.op(f"insertc\t{source}\t99\t88"), self.hx(b"abcdX"))
        self.assertEqual(self.op(f"inserts\t{source}\t2\t{self.hx(b'XY')}"), self.hx(b"abXYcd"))
        self.assertEqual(self.op(f"delete\t{source}\t-2\t2"), self.hx(b"cd"))
        self.assertEqual(self.op(f"delete\t{source}\t2\t99"), self.hx(b"ab"))
        self.assertEqual(self.op(f"delete\t{source}\t99\t2"), self.hx(b"abcd"))

    def test_erase_replace_and_collapse_runs(self):
        self.assertEqual(self.op(f"erase\t{self.hx(b'one--two--three')}\t{self.hx(b'--')}"), self.hx(b'onetwothree'))
        out = self.op(f"replacec\t{self.hx(b'banana')}\t97\t111")
        count, result = out.split("\t")
        self.assertEqual(count, "3")
        self.assertEqual(bytes.fromhex(result), b"bonono")
        out = self.op(f"replaces\t{self.hx(b'aaaa--aaaa')}\t{self.hx(b'aa')}\t{self.hx(b'x')}")
        count, result = out.split("\t")
        self.assertEqual(count, "4")
        self.assertEqual(bytes.fromhex(result), b"xx--xx")
        out = self.op(f"collapse\t{self.hx(b'aa///bb////cc')}\t47")
        removed, result = out.split("\t")
        self.assertEqual(bytes.fromhex(result), b"aa/bb/cc")
        self.assertEqual(int(removed), 5)

    def test_trim_tokenize_and_between(self):
        self.assertEqual(self.op(f"trim\t{self.hx(b'...text...')}\t46"), self.hx(b"text"))
        self.assertEqual(self.op(f"trimset\t{self.hx(b'***value!!!')}\t{self.hx(b'*')}\t{self.hx(b'!')}"), self.hx(b"value"))
        tokens = self.op(f"token\t{self.hx(b'a,b,c')}\t44").split("\t")
        self.assertEqual([bytes.fromhex(x) for x in tokens], [b"a", b"b", b"c"])
        out = self.op(f"between\t{self.hx(b'x[inside]y')}\t91\t93")
        pos, value = out.split("\t")
        self.assertEqual(int(pos), 9)
        self.assertEqual(bytes.fromhex(value), b"inside")

    def test_printf_formatting_basics(self):
        self.assertEqual(bytes.fromhex(self.op("format")), b"txt|Q|-7|9|ff|04|1.25|%")

    def test_wide_string_copy_append_and_format(self):
        # wchar_t width and locale-sensitive narrow/wide conversions are platform-specific.
        out = self.op("wide")
        length, terminated, formatted = out.split("\t")
        self.assertEqual(int(length), 5)
        self.assertEqual(terminated, "1")
        self.assertEqual(formatted, "0000006f0000006b0000003a00000037")


    def test_length_and_repeated_character_constructors(self):
        out = self.op(f"construct\t{self.hx(b'abcdef')}\t3\t90\t5")
        sized, sized_length, repeated, repeated_length = out.split("\t")
        self.assertEqual(bytes.fromhex(sized), b"abc")
        self.assertEqual(sized_length, "3")
        self.assertEqual(bytes.fromhex(repeated), b"ZZZZZ")
        self.assertEqual(repeated_length, "5")

    def test_concatenation_operators(self):
        joined, with_char = self.op(f"concat\t{self.hx(b'left')}\t{self.hx(b'right')}").split("\t")
        self.assertEqual(bytes.fromhex(joined), b"leftright")
        self.assertEqual(bytes.fromhex(with_char), b"left!")

    def test_long_string_growth_and_high_byte_copy(self):
        raw = (b"A\xc3\xa9\xff" * 100)
        length, capacity, terminated, value = self.op(f"long\t{self.hx(raw)}").split("\t")
        self.assertEqual(int(length), len(raw))
        self.assertGreaterEqual(int(capacity), len(raw))
        self.assertEqual(terminated, "1")
        self.assertEqual(bytes.fromhex(value), raw)

    def test_word_wrap_legacy_utf8_bytes_tabs_and_existing_newlines(self):
        raw = "é B".encode("utf-8")
        count, wrapped = self.op(f"wrap\t{self.hx(raw)}\t3").split("\t")
        self.assertEqual(int(count), 2)
        self.assertEqual(bytes.fromhex(wrapped), "é\nB".encode("utf-8"))
        tabs = self.op(f"wrap\t{self.hx(b'a\t\tb')}\t2").split("\t")
        self.assertEqual(int(tabs[0]), 2)
        self.assertEqual(bytes.fromhex(tabs[1]), b"a\nb")
        existing = self.op(f"wrap\t{self.hx(b'aa\nbb')}\t2").split("\t")
        self.assertEqual(int(existing[0]), 2)
        self.assertEqual(bytes.fromhex(existing[1]), b"aa\nbb")

    def test_zero_length_and_empty_edit_operations(self):
        source = self.hx(b"abc")
        self.assertEqual(self.op(f"delete\t{source}\t1\t0"), source)
        self.assertEqual(self.op(f"inserts\t{source}\t1\t{self.hx(b'')}"), source)
        self.assertEqual(self.op(f"erase\t{source}\t{self.hx(b'')}"), source)
        self.assertEqual(self.op(f"replacec\t{source}\t97\t97").split("\t")[0], "0")


    def test_formatv_and_initformat(self):
        formatted, initialized = self.op("formatv").split("\t")
        self.assertEqual(bytes.fromhex(formatted), b"v:42")
        self.assertEqual(bytes.fromhex(initialized), b"init:7")



    def test_findoneof_count_and_reversefind_use_utf8_byte_positions(self):
        raw = "éB".encode("utf-8")
        self.assertEqual(self.op(f"oneof\t{self.hx(raw)}\t{self.hx(raw[1:2])}\t0"), "1")
        self.assertEqual(self.op(f"count\t{self.hx(raw)}\t{self.hx(raw[:1])}\t0"), "1")
        self.assertEqual(self.op(f"rfind\t{self.hx(raw)}\t{self.hx(raw[1:2])}\t2"), "1")

    def test_default_trim_and_trailing_empty_token(self):
        self.assertEqual(self.op(f"trimspace\t{self.hx(b' \tvalue \t')}"), self.hx(b"value"))
        tokens = self.op(f"token\t{self.hx(b'a,b,')}\t44").split("\t")
        self.assertEqual([bytes.fromhex(x) for x in tokens], [b"a", b"b", b""])


if __name__ == "__main__":
    unittest.main()
