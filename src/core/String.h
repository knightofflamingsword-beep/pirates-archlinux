#ifndef CORE_STRING_H
#define CORE_STRING_H

#include <ctype.h>
#include <locale.h>
#include <stdarg.h>
#include <string.h>
#include <wchar.h>

// What every string block starts with; the stored code units follow it.
struct string {
    int capacity;
    int length;
};

// The shared empty string: a header and the (empty, zero) characters right after it, in one object, so that the
// characters are where every String expects them, just past the header. Narrow and wide strings share it.
struct EmptyStringBlock {
    string header;
    char chars[4];
};
extern EmptyStringBlock g_emptyStringBlock;

// The game's string: a pointer to stored code units, preceded by a {capacity, length} header. String (char) stores
// UTF-8 bytes, so its lengths and indexes are byte offsets, not Unicode character counts. WideString stores UTF-16
// code units. Every string without its own block points at the shared, never-freed empty block.
template <class T>
class BasicString {
public:
    T* m_chars;

    BasicString() : m_chars(EmptyChars()) {}
    BasicString(const T* text);
    __declspec(noinline) BasicString(const BasicString& other) : m_chars(EmptyChars()) {
        Assign(other.m_chars, other.Length());
    }
    BasicString(const T* src, int count);
    // count copies of c.
    BasicString(T c, int count);
    ~BasicString() {
        string* header = Header();
        if (header != NULL && header != &g_emptyStringBlock.header) {
            delete[] reinterpret_cast<char*>(header);
        }
        m_chars = EmptyChars();
    }

    // Inline at most of their callers in the original; String.cpp also instantiates them out of line.
    BasicString& operator=(const BasicString& other) {
        Assign(other.m_chars, other.Length());
        return *this;
    }
    BasicString& operator=(const T* text) {
        if (text != NULL) {
            Assign(text, TextLength(text));
        }
        return *this;
    }
    BasicString& operator+=(const BasicString& other);
    BasicString& operator+=(const T* text);
    bool operator==(const BasicString& other) const;
    bool operator!=(const BasicString& other) const;

    string* Header() const { return reinterpret_cast<string*>(m_chars) - 1; }
    int Length() const { return Header()->length; }
    int Capacity() const { return Header()->capacity; }

    void Reallocate(int capacity);
    void SetLength(int length);
    // SetLength's body, for the members the original has it inlined into (SetLength itself stays out of line).
    __forceinline void SetLengthInline(int length) {
        if (length == 0) {
            if (Length() != 0) {
                m_chars[0] = 0;
                Header()->length = 0;
            }
        } else if (length > 0) {
            if (length > Capacity()) {
                Reallocate(CapacityFor(length));
            }
            Header()->length = length;
        }
    }
    void Clear() {
        if (Length() != 0) {
            m_chars[0] = 0;
            Header()->length = 0;
        }
    }
    // Clear, never inlined: the original inlines Clear where it is called directly but calls it from the inlined
    // Assign (operator=), whose callers would otherwise stop inlining it. One function with Clear in the original.
    __declspec(noinline) void ClearOutOfLine() {
        Clear();
    }
    // Gives the block back; the string is empty afterwards.
    void Free();

    __forceinline void Assign(const T* src, int count) {
        if (count >= 0 && src != NULL && src != m_chars) {
            if (count != 0) {
                SetLength(count);
                memmove(m_chars, src, count * sizeof(T));
                m_chars[Length()] = 0;
            } else {
                ClearOutOfLine();
            }
        }
    }
    void AssignSub(const T* src, int start, int count);
    __forceinline void Append(const T* src, int count) {
        int length = Length();
        if (count > 0 && length >= 0 && src != NULL) {
            if (length < length + count) {
                SetLength(length + count);
                m_chars[Length()] = 0;
            }
            memmove(m_chars + length, src, count * sizeof(T));
        }
    }
    BasicString& AppendChar(T c) {
        Append(&c, c != 0);
        return *this;
    }

    // The buffer for writing at least minLength characters; ReleaseBuffer then sets the length, by default to the
    // terminated text written.
    T* GetBuffer(int minLength) {
        if (minLength > Capacity()) {
            int length = Length();
            SetLengthInline(minLength);
            Header()->length = length;
        }
        return m_chars;
    }
    void ReleaseBuffer(int length = -1) {
        if (length == -1) {
            Header()->length = TextLength(m_chars);
            return;
        }
        Header()->length = length;
        if (length > 0) {
            m_chars[length] = 0;
        }
    }

    // A string whose capacity is negative (a locked buffer) is emptied and given its length back.
    void Unlock() {
        int length = Length();
        if (Capacity() < 0) {
            if (length != 0) {
                m_chars[0] = 0;
                Header()->length = 0;
            }
            Header()->length = length;
        }
    }

    int Delete(int index, int count);
    BasicString Mid(int first, int count) const;
    BasicString Left(int count) const;
    BasicString Right(int count) const { return Mid(Length() - count, count); }

    // Text operations (String.cpp). The ones without T in their signature exist for one of String and WideString
    // only: AssignNarrow for WideString, the rest for String.
    void Format(const T* format, ...);
    void FormatV(const T* format, va_list args);
    // Constructs the string over uninitialised storage (the old characters are not freed) and formats into it.
    BasicString& InitFormat(const char* format, ...);
    // The one character (empty for '\0').
    BasicString& AssignChar(char c);
    BasicString& AssignWide(const wchar_t* src);
    void AssignWide(const wchar_t* src, int start, int count);
    BasicString& AssignNarrow(const char* src);
    void AssignNarrow(const char* src, int start, int count);
    BasicString Tokenize(int* pos, char separator) const;
    BasicString Between(int* pos, char open, char close) const;
    BasicString Extension() const;
    void TrimEnd();
    void TrimEnd(char c);
    void TrimEnd(const T* set);
    void TrimStart();
    void TrimStart(char c);
    void TrimStart(const T* set);
    // Both ends.
    void Trim(char c);
    int EraseAll(const char* text);
    int Insert(int index, char c);
    int Insert(int index, const char* text);
    int CollapseRuns(char c);
    int Replace(char from, char to);
    int Replace(const char* from, const char* to);
    int WordWrap(int width);
    int Count(char c, int start) const;
    int FindWord(const char* word, int start) const;
    void Unescape();
    int ParseInt(int radix) const;
    // The .pse scramble: every character one up, wrapping past 0 (IniFile).
    void Encrypt();
    void Decrypt();

    // Positions are indexes into the characters, -1 for none. ReverseFind looks before `before` only (the whole
    // string for -1).
    int Find(char c, int start = 0) const {
        if (start < Length() && start >= 0) {
            const char* found = strchr(m_chars + start, c);
            if (found != NULL) {
                return (int)(found - m_chars);
            }
        }
        return -1;
    }
    int Find(const char* text, int start = 0) const {
        if (start < Length() && start >= 0) {
            const char* found = strstr(m_chars + start, text);
            if (found != NULL) {
                return (int)(found - m_chars);
            }
        }
        return -1;
    }
    int FindOneOf(const char* set, int start = 0) const {
        if (start < Length() && start >= 0) {
            const char* found = strpbrk(m_chars + start, set);
            if (found != NULL) {
                return (int)(found - m_chars);
            }
        }
        return -1;
    }
    int ReverseFind(char c, int before = -1) const {
        if (before == -1) {
            before = Length() - 1;
        }
        if (before < Length() && before >= 0) {
            char saved = m_chars[before];
            m_chars[before] = '\0';
            const char* found = strrchr(m_chars, c);
            m_chars[before] = saved;
            if (found != NULL) {
                return (int)(found - m_chars);
            }
        }
        return -1;
    }

    // Narrow strings are UTF-8: this is their byte length, not their Unicode scalar count.
    static int TextLength(const char* text) { return (int)strlen(text); }
    static int TextLength(const wchar_t* text) { return (int)wcslen(text); }

    static T* EmptyChars() { return reinterpret_cast<T*>(g_emptyStringBlock.chars); }

    // Room for length characters and the terminator, in whole 32-byte blocks, less the terminator.
    static int CapacityFor(int length) {
        return (int)(((((unsigned int)length + 1) * sizeof(T) + 31) & ~31u) / sizeof(T)) - 1;
    }
};

typedef BasicString<char> String;
typedef BasicString<wchar_t> WideString;

// isalnum for a char of either signedness.
inline bool IsAlnumChar(int c) {
    return c >= -128 && c < 256 && isalnum((unsigned char)c) != 0;
}

// isprint for a char of either signedness.
inline bool IsPrintChar(int c) {
    return c >= -128 && c < 256 && isprint((unsigned char)c) != 0;
}

// isdigit for a char of either signedness.
inline bool IsDigitChar(int c) {
    return c >= -128 && c < 256 && isdigit((unsigned char)c) != 0;
}

// _tolower (an upper-case letter's lower case, nothing checked) for a char of either signedness; 0 out of range.
inline int ToLowerChar(int c) {
    return c >= -128 && c < 256 ? _tolower((unsigned char)c) : 0;
}

template <> String::BasicString(const char* src, int count);
template <> String::BasicString(char c, int count);

String operator+(const char* lhs, const String& rhs);
String operator+(const String& lhs, const char* rhs);
String operator+(const String& lhs, const String& rhs);
String operator+(const String& lhs, char rhs);
String operator+(char lhs, const String& rhs);

template <> void String::Format(const char* format, ...);
template <> void String::FormatV(const char* format, va_list args);
template <> String& String::InitFormat(const char* format, ...);
template <> String& String::AssignChar(char c);
template <> String& String::AssignWide(const wchar_t* src);
template <> void String::AssignWide(const wchar_t* src, int start, int count);
template <> String String::Tokenize(int* pos, char separator) const;
template <> String String::Between(int* pos, char open, char close) const;
template <> String String::Extension() const;
template <> void String::TrimEnd();
template <> void String::TrimEnd(char c);
template <> void String::TrimEnd(const char* set);
template <> void String::TrimStart();
template <> void String::TrimStart(char c);
template <> void String::TrimStart(const char* set);
template <> void String::Trim(char c);
template <> int String::EraseAll(const char* text);
template <> int String::Insert(int index, char c);
template <> int String::Insert(int index, const char* text);
template <> int String::CollapseRuns(char c);
template <> int String::Replace(char from, char to);
template <> int String::Replace(const char* from, const char* to);
template <> int String::WordWrap(int width);
template <> int String::Count(char c, int start) const;
template <> int String::FindWord(const char* word, int start) const;
template <> void String::Unescape();
template <> int String::ParseInt(int radix) const;
template <> void String::Encrypt();
template <> void String::Decrypt();
template <> void WideString::Format(const wchar_t* format, ...);
template <> void WideString::FormatV(const wchar_t* format, va_list args);
template <> WideString& WideString::AssignNarrow(const char* src);
template <> void WideString::AssignNarrow(const char* src, int start, int count);
template <> void WideString::TrimEnd(const wchar_t* set);
template <> void WideString::TrimStart(const wchar_t* set);

// Restores a locale category on destruction (setlocale's own string is overwritten by the next call, so the old
// name is copied).
class LocaleSwitch {
public:
    LocaleSwitch(int category, const char* locale);
    ~LocaleSwitch() {
        setlocale(m_category, m_saved);
        if (m_saved != NULL) {
            delete[] m_saved;
        }
    }

    int m_category;
    char* m_saved;
};

#endif
