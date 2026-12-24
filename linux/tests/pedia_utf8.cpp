#include "pedia/PediaUtf8.h"
#include <stdexcept>
#include <string>
#include <string_view>
namespace {
void Require(bool condition, const char* message) { if (!condition) throw std::runtime_error(message); }
void TestValidation() {
    Utf8Text text;
    Require(PediaUtf8::TryCreateDocument("\xEF\xBB\xBF" "Привет", text), "BOM document rejected");
    Require(text.Bytes() == "Привет", "BOM not removed");
    Require(PediaUtf8::TryCreateDocument("Пират", text), "UTF-8 without BOM rejected");
    const std::string legacy1252 = "Caf\xE9 " "\xFC" "ber \x80";
    Require(PediaUtf8::TryCreateDocument(legacy1252, text), "Windows-1252 fallback failed");
    Require(text.Bytes() == "Café über €", "Windows-1252 bytes decoded incorrectly");
    const std::string legacy1251 = "\\xA8\\xE6";
    Require(PediaUtf8::TryCreateDocument(legacy1251, text, true), "Russian CP1251 fallback failed");
    Require(text.Bytes() == "Ёж", "Russian CP1251 bytes were not decoded as CP1251");
    Require(!PediaUtf8::TryCreateDocument(std::string("a\0b", 3), text), "embedded NUL accepted");
    Require(!PediaUtf8::TryCreateDocument(std::string("\xEF\xBB\xBF" "\xC3", 4), text),
            "malformed BOM-marked UTF-8 was reinterpreted as Windows-1252");
}

void TestLines() {
    const std::string document = "Заголовок\r\n\r\nТекст без LF";
    std::size_t p = 0; std::string_view line;
    Require(PediaUtf8::ReadLine(document, p, line) && line == "Заголовок", "CRLF line failed");
    Require(PediaUtf8::ReadLine(document, p, line) && line.empty(), "blank line lost");
    Require(PediaUtf8::ReadLine(document, p, line) && line == "Текст без LF", "final line failed");
    Require(!PediaUtf8::ReadLine(document, p, line), "reader advanced past EOF");
    p = 0; Require(!PediaUtf8::ReadLine({}, p, line), "empty document had a phantom line");
}
void TestUnicodeOperations() {
    const std::string title = "Ёжик";
    Require(PediaUtf8::CodePointCount(title) == 4, "count used bytes");
    Require(PediaUtf8::At(title, 0) == "Ё" && PediaUtf8::At(title, 1) == "ж", "code point slicing failed");
    Require(PediaUtf8::CaseEqual("ЁЖИК", "ёжик"), "Cyrillic case folding failed");
    Require(!PediaUtf8::CaseEqual("ЁЖИК", "ежик"), "Ё title identity was folded into Е");
    Require(PediaUtf8::CaseCompare("Антигуа", "Барбадос") < 0, "Cyrillic sort failed");
    Require(PediaUtf8::CaseCompare("Енот", "Ёжик") < 0, "Ё must sort after Е");
    Require(PediaUtf8::CaseCompare("Ёжик", "Жаба") < 0, "Ё must sort before Ж");
    Require(PediaUtf8::IndexOf("АБВГДЕЖЗ", "д") == 4, "alphabet lookup failed");
    Require(PediaUtf8::IndexOf("АБВГДЕЖЗ", "Ё") == 5, "Ё index bucket failed");
    std::string shortened = title;
    Require(PediaUtf8::PopBack(shortened) && shortened == "Ёжи", "UTF-8 truncation failed");
    Require(PediaUtf8::UpperFirst("антигуа") == "Антигуа", "uppercase-first failed");
}
void TestCp1251Alphabet() {
    const std::string cp1251 = "\xC0\xC1\xC2\xC3\xC4\xC5\xC6";
    Require(PediaUtf8::DecodeCp1251(cp1251) == "АБВГДЕЖ", "CP1251 conversion failed");
    Require(PediaUtf8::FromCp1251(0xE5) == "е", "single byte conversion failed");
}
}
int main() { TestValidation(); TestLines(); TestUnicodeOperations(); TestCp1251Alphabet(); return 0; }
