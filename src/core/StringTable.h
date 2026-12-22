#ifndef CORE_STRINGTABLE_H
#define CORE_STRINGTABLE_H

#include <NiTArray.h>
#include <NiTMap.h>

#include <string>
#include <unordered_map>

#include "core/AssetIndex.h"
#include "core/String.h"
#include "game/GameTypes.h"

// A slot of the string table's recently-used cache: a string and the tick it was last read.
struct StringCacheSlot {
    StringCacheSlot(String text = String(), DWORD lastUsed = 0);

    bool operator==(const StringCacheSlot& other) const;
    bool operator!=(const StringCacheSlot& other) const {
        return !(*this == other);
    }

    String text;
    DWORD lastUsed;
};

// What the cache does with the string of an evicted slot.
enum eCacheOwnership {
    CO_NONE = 0,
    CO_DELETE = 1,
    CO_DELETE_ARRAY = 2,
    CO_EMPTY = 3,
};

enum {
    STRING_TABLE_CACHE_SIZE = 50,
};

// The string table's cache of recently read strings, keyed by entry index.
struct StringTableCache {
    explicit StringTableCache(int ownership);
    ~StringTableCache() {
        Clear();
    }

    // Evicts every slot.
    void Clear();
    bool Find(unsigned int index, String* out);
    void Insert(unsigned int index, const String* text);
    // When the cache is full, frees the slot read longest ago and returns it; else returns the next unused slot.
    unsigned int EvictOldest();

    int ownership;  // eCacheOwnership
    NiTArray<StringCacheSlot> slots;
    NiTMap<unsigned int, unsigned int> indexToSlot;
};

// What StringTable::Open and its helpers return.
enum eStringTableError {
    STE_OK = 0,
    STE_BAD_MAGIC = 2,
    STE_NO_PATH = 3,
    STE_OPEN_FAILED = 9,
    STE_NO_MEMORY = 10,
    STE_INDEX_READ_FAILED = 11,
    STE_READ_FAILED = 12,
    STE_BAD_FORMAT = 13,
    STE_BAD_ENCODING = 14,
    STE_BAD_HASH = 15,
    STE_DUPLICATE_HASH = 16,
};

// A localization lookup table. UTF-8 catalogues are kept in UTF-8; original packed STBL tables retain their native format.
class StringTable {
public:
    StringTable();
    ~StringTable();

    // Three slots, empty and called by nothing in src/.
    virtual void UnusedSlot0(int) {}
    virtual void UnusedSlot1(int) {}
    virtual void UnusedSlot2(int, int) {}

    int Open(const String* path, bool useBlockCache, bool makeCurrent);
    int ReadHeader();
    int ReadIndex();
    void Close();
    bool Lookup(unsigned int keyHash, String* out);
    bool LookupLegacy(unsigned int keyHash, String* out);
    bool ReadEntry(unsigned int index, String* out);
    bool GetFromBlock(unsigned int index, String* out);
    bool FillBlock(unsigned int index);

    int m_version;
    int m_wideChars;  // the entries are 16-bit characters
    int m_language;  // the header's third word: 9 (LANG_ENGLISH) in str_enc.str, 6 when closed; never read
    StringTableCache m_cache;
    AssetStream m_file;
    String m_path;
    NiTArray<String>* m_block;  // the block of entries around the last one read, or NULL
    NiTMap<unsigned int, unsigned int>* m_keys;  // key hash -> entry index, or NULL
    unsigned int m_indexSize;  // bytes of the key index in the file
    unsigned int m_count;
    unsigned int m_entrySize;  // bytes of an entry's characters, not counting its length word
    unsigned int m_blockFirst;
    unsigned int m_dataOffset;
    bool m_isUtf8Catalogue;
    std::unordered_map<unsigned int, std::string> m_translations;
    std::unordered_map<unsigned int, std::string> m_legacyTranslations;
};

// Close every string table's file, and reopen them (a file copy may replace them in between).
void SuspendStringTables();
void ResumeStringTables();

#endif
