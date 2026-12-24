#pragma once

#include <string.h>

// Russian name resources are selected only by the Modern UTF-8 import path.
// Matching continues to construct the original <table>_ENU.txt path itself.
inline bool IsRussianNameTableRequest(bool isRussian, const char* tableName, const char* languageCode) {
    return isRussian && tableName != NULL && languageCode != NULL &&
        strcmp(languageCode, "_ENU") == 0 &&
        (strcmp(tableName, "CityNames") == 0 ||
         strcmp(tableName, "Location_Names") == 0 ||
         strcmp(tableName, "ShipNames") == 0 ||
         strcmp(tableName, "PirateNames") == 0);
}

inline const char* GetRussianNameTableResourcePath(
    bool isRussian,
    const char* tableName,
    const char* languageCode) {
#ifdef PIRATES_MODERN
    if (!IsRussianNameTableRequest(isRussian, tableName, languageCode)) return NULL;
    if (strcmp(tableName, "CityNames") == 0) return "CityNames_UTF8_ENU.txt";
    if (strcmp(tableName, "Location_Names") == 0) return "Location_Names_UTF8_ENU.txt";
    if (strcmp(tableName, "ShipNames") == 0) return "ShipNames_UTF8_ENU.txt";
    if (strcmp(tableName, "PirateNames") == 0) return "PirateNames_UTF8_ENU.txt";
#else
    (void)isRussian;
    (void)tableName;
    (void)languageCode;
#endif
    return NULL;
}

// The primary UTF-8 resource falls back to the original, checked-in CP1251
// resource. Its filename and bytes are not renamed or regenerated.
inline const char* GetRussianNameTableCp1251FallbackResourcePath(
    bool isRussian,
    const char* tableName,
    const char* languageCode) {
    if (!IsRussianNameTableRequest(isRussian, tableName, languageCode)) return NULL;
    if (strcmp(tableName, "CityNames") == 0) return "CityNames_ENU.txt";
    if (strcmp(tableName, "Location_Names") == 0) return "Location_Names_ENU.txt";
    if (strcmp(tableName, "ShipNames") == 0) return "ShipNames_ENU.txt";
    if (strcmp(tableName, "PirateNames") == 0) return "PirateNames_ENU.txt";
    return NULL;
}
