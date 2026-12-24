#pragma once

#include <cctype>
#include <cstddef>
#include <string>
#include <utility>
#include <vector>

namespace NameTableStructure {

enum class Kind { City, Location, Ship, Pirate };

struct Record {
    std::string text;
    int gender = 0;
    int plural = 0;
};

struct ParsedTable {
    std::vector<std::vector<Record>> sections;
};

inline std::string Trim(const std::string& value) {
    std::size_t first = 0, last = value.size();
    while (first < last && (value[first] == ' ' || value[first] == '\t')) ++first;
    while (last > first && (value[last - 1] == ' ' || value[last - 1] == '\t')) --last;
    return value.substr(first, last - first);
}

inline bool ParseRecord(const std::string& line, bool requireMetadata, Record& output,
                        std::string& error) {
    Record parsed;
    if (requireMetadata) {
        const std::size_t comma = line.rfind(',');
        if (comma == std::string::npos) { error = "missing metadata separator"; return false; }
        parsed.text = Trim(line.substr(0, comma));
        const std::string marks = Trim(line.substr(comma + 1));
        std::string normalized;
        for (unsigned char c : marks) {
            if (c != ' ' && c != '\t' && c != ',' && c != ';')
                normalized.push_back(static_cast<char>(std::toupper(c)));
        }
        if (parsed.text.empty() || normalized.empty() || normalized.size() > 2 ||
            (normalized[0] != 'M' && normalized[0] != 'F' && normalized[0] != 'N') ||
            (normalized.size() == 2 && normalized[1] != 'S' && normalized[1] != 'P')) {
            error = "invalid name metadata; expected M/F/N with optional S/P";
            return false;
        }
        parsed.gender = normalized[0] == 'M' ? 0 : normalized[0] == 'F' ? 1 : 2;
        parsed.plural = normalized.size() == 2 && normalized[1] == 'P' ? 1 : 0;
    } else {
        parsed.text = Trim(line);
        if (parsed.text.empty()) { error = "empty name"; return false; }
    }
    output = std::move(parsed);
    return true;
}

inline bool Parse(Kind kind, const std::vector<std::string>& lines,
                  ParsedTable& output, std::string& error) {
    static const char* const cityH[] = {"#CITY_NAMES"};
    static const std::size_t cityN[] = {47};
    static const char* const locationH[] = {
        "#SPANISH VILLAGE NAMES", "#ENGLISH VILLAGE NAMES", "#FRENCH VILLAGE NAMES",
        "#DUTCH VILLAGE NAMES", "#PIRATE HAVEN NAMES", "#INDIAN VILLAGE NAMES",
        "#MISSION NAMES", "#END INDIAN VILLAGE NAMES"};
    static const std::size_t locationN[] = {20,20,20,20,20,20,20,0};
    static const char* const shipH[] = {
        "#SPANISH MERCHANT SHIPS", "#SPANISH WARSHIPS", "#SPANISH PIRATES",
        "#ENGLISH MERCHANT SHIPS", "#ENGLISH WARSHIPS", "#ENGLISH PIRATES",
        "#FRENCH MERCHANT SHIPS", "#FRENCH WARSHIPS", "#FRENCH PIRATES",
        "#DUTCH MERCHANT SHIPS", "#DUTCH WARSHIPS", "#DUTCH PIRATES",
        "#PIRATE MERCHANT SHIPS", "#PIRATE WARSHIPS", "#PIRATE PIRATES",
        "#END ENGLISH SHIP NAMES"};
    static const std::size_t shipN[] = {40,40,40,43,43,43,40,40,40,40,40,40,43,43,43,0};
    static const char* const pirateH[] = {
        "#TOP10", "#SPANISH_PIRATES", "#ENGLISH_PIRATES", "#FRENCH_PIRATES",
        "#DUTCH_PIRATES", "#EVILNAME", "#NPCNAME"};
    static const std::size_t pirateN[] = {10,16,16,16,16,3,5};

    const char* const* headers = cityH;
    const std::size_t* counts = cityN;
    std::size_t headerCount = 1;
    bool metadata = true;
    switch (kind) {
        case Kind::City: break;
        case Kind::Location:
            headers = locationH; counts = locationN;
            headerCount = sizeof(locationH) / sizeof(locationH[0]); break;
        case Kind::Ship:
            headers = shipH; counts = shipN;
            headerCount = sizeof(shipH) / sizeof(shipH[0]); break;
        case Kind::Pirate:
            headers = pirateH; counts = pirateN;
            headerCount = sizeof(pirateH) / sizeof(pirateH[0]); metadata = false; break;
    }

    ParsedTable parsed;
    parsed.sections.resize(headerCount);
    std::size_t nextHeader = 0;
    std::size_t current = headerCount;
    for (std::size_t i = 0; i < lines.size(); ++i) {
        const std::string line = Trim(lines[i]);
        if (line.empty() || line[0] == ';') continue;
        if (line[0] == '#') {
            if (nextHeader >= headerCount) {
                error = "unexpected section header at line " + std::to_string(i + 1);
                return false;
            }
            if (current < headerCount && parsed.sections[current].size() != counts[current]) {
                error = "wrong record count before section " + line;
                return false;
            }
            if (line != headers[nextHeader]) {
                error = "section header/order mismatch at line " + std::to_string(i + 1) +
                    ": expected '" + headers[nextHeader] + "', got '" + line + "'";
                return false;
            }
            current = nextHeader++;
            continue;
        }
        if (current >= headerCount) {
            error = "record appeared before first section at line " + std::to_string(i + 1);
            return false;
        }
        if (parsed.sections[current].size() >= counts[current]) {
            error = "too many records in section " + std::string(headers[current]);
            return false;
        }
        Record record;
        if (!ParseRecord(line, metadata, record, error)) {
            error = std::string(headers[current]) + ": " + error;
            return false;
        }
        parsed.sections[current].push_back(std::move(record));
    }
    if (nextHeader != headerCount) {
        error = "missing section header " + std::string(headers[nextHeader]);
        return false;
    }
    for (std::size_t i = 0; i < headerCount; ++i) {
        if (parsed.sections[i].size() != counts[i]) {
            error = "section " + std::string(headers[i]) + " has " +
                std::to_string(parsed.sections[i].size()) + " records; expected " +
                std::to_string(counts[i]);
            return false;
        }
    }
    output = std::move(parsed);
    error.clear();
    return true;
}

} // namespace NameTableStructure
