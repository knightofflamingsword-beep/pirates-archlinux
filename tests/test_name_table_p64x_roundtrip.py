"""Exercise the production name-table parser, legacy bridge and P64X codec, name store and P64X codec."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DRIVER = r"""
#include "core/Utf8NamesCodec.h"
#include "game/NameTableText.h"
#include "game/NameTableStructure.h"
#include "game/P64XSaveExtension.h"
#include "game/Utf8NamesStore.h"

#include <algorithm>
#include <array>
#include <cstring>
#include <fstream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

class MemoryStream final : public P64XSaveExtension::Stream {
public:
    std::size_t Read(void* destination, std::size_t size) override {
        const std::size_t count = std::min(size, bytes.size() - position);
        if (count) {
            std::memcpy(destination, bytes.data() + position, count);
            position += count;
        }
        return count;
    }
    std::size_t Write(const void* source, std::size_t size) override {
        if (size == 0) return 0;
        const auto* begin = static_cast<const std::uint8_t*>(source);
        bytes.insert(bytes.end(), begin, begin + size);
        position += size;
        return size;
    }
    std::uint64_t Position() override { return position; }
    std::uint64_t Length() override { return bytes.size(); }
    std::vector<std::uint8_t> bytes;
    std::size_t position = 0;
};

static void Require(bool value, const char* message) {
    if (!value) throw std::runtime_error(message);
}

static bool Equal(const Utf8NamesCodec::Names& a, const Utf8NamesCodec::Names& b) {
    return a.playerName == b.playerName && a.cityNames == b.cityNames &&
           a.playerShipNames == b.playerShipNames;
}

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    std::ifstream input(argv[1], std::ios::binary);
    if (!input) return 3;
    const std::string document((std::istreambuf_iterator<char>(input)),
                               std::istreambuf_iterator<char>());
    // Use the same production structure validator called by LoadCityNames().
    std::vector<std::string> projectedLines;
    Require(NameTableText::DecodeUtf8Lines(document, projectedLines),
            "UTF-8 city table projection failed");
    NameTableStructure::ParsedTable parsed;
    std::string structureError;
    Require(NameTableStructure::Parse(NameTableStructure::Kind::City, projectedLines,
                                      parsed, structureError),
            structureError.c_str());
    Require(parsed.sections.size() == 1 && parsed.sections[0].size() == 47,
            "validated city record count changed");

    std::array<std::string, Utf8NamesCodec::CITY_NAME_COUNT> legacyStorage{};
    std::array<std::string, Utf8NamesCodec::CITY_NAME_COUNT> expectedUtf8{};
    const std::size_t cityCount = parsed.sections[0].size();
    Require(cityCount == 47, "city count changed");
    for (std::size_t city = 0; city < cityCount; ++city) {
        legacyStorage[city] = parsed.sections[0][city].text;
        Require(NameTableText::LegacyToUtf8(legacyStorage[city], expectedUtf8[city]),
                "validated legacy name could not be returned to UTF-8");
        Require(parsed.sections[0][city].gender >= 0 && parsed.sections[0][city].gender <= 2,
                "city gender metadata was not preserved");
    }

    Utf8NamesStore::CityLegacyNames cities{};
    Utf8NamesStore::ShipLegacyNames ships{};
    for (std::size_t i = 0; i < cities.size(); ++i) cities[i] = legacyStorage[i];
    std::string playerLegacy;
    Require(NameTableText::Utf8ToLegacy("Ёжик", playerLegacy), "player CP1251 bridge failed");

    Utf8NamesStore store(Utf8NamesStore::LegacyEncoding::Windows1251);
    Require(store.ResetFromLegacy(playerLegacy, cities, ships), "legacy-to-UTF-8 name-store reset failed");
    const auto& initialStore = store.Get();
    Require(initialStore.playerName == "Ёжик", "player UTF-8 value changed");
    for (std::size_t i = 0; i < cityCount; ++i) {
        Require(initialStore.cityNames[i] == expectedUtf8[i], "city UTF-8 value changed before P64X");
    }

    // Unchanged legacy snapshots must not overwrite a newer UTF-8-only edit.
    std::string playerSnapshot = playerLegacy;
    Utf8NamesStore::CitySnapshots citySnapshots{};
    Utf8NamesStore::ShipSnapshots shipSnapshots{};
    for (std::size_t i = 0; i < cities.size(); ++i) citySnapshots[i] = std::string(cities[i]);
    for (std::size_t i = 0; i < ships.size(); ++i) shipSnapshots[i] = std::string(ships[i]);
    Utf8NamesCodec::Names edited = store.Get();
    edited.cityNames[0] += " — UTF8";
    Require(store.Replace(edited), "could not install newer UTF-8 city value");
    Require(store.ReconcileFromLegacy(playerLegacy, cities, ships,
                                      playerSnapshot, citySnapshots, shipSnapshots),
            "legacy reconciliation failed");
    Require(store.Get().cityNames[0] == edited.cityNames[0],
            "stale legacy city bytes overwrote a valid UTF-8 edit");

    const auto& stored = store.Get();
    MemoryStream stream;
    const std::array<std::uint8_t, 4> population = {1, 2, 3, 4};
    const std::array<std::uint8_t, 8> ironManName{};
    const std::array<std::uint8_t, 7> ironManFight{};
    Require(P64XSaveExtension::Write(
        stream, population.data(), population.size(), false,
        ironManName.data(), ironManName.size(), ironManFight.data(), ironManFight.size(), &stored),
        "P64X write failed");

    stream.position = 0;
    Utf8NamesCodec::Names restored;
    bool hasNames = false;
    const auto result = P64XSaveExtension::Read(stream, nullptr, nullptr, restored, hasNames);
    Require(result == P64XSaveExtension::ReadResult::Complete && hasNames,
            "P64X read did not restore the UTF-8 names chunk");
    Require(Equal(stored, restored), "P64X round trip changed UTF-8 name bytes");
    for (std::size_t i = 0; i < cityCount; ++i) {
        const std::string& expected = (i == 0) ? edited.cityNames[0] : expectedUtf8[i];
        Require(restored.cityNames[i] == expected, "P64X city name differs from expected UTF-8");
    }
    return 0;
}
"""


class NameTableP64XRoundTripTests(unittest.TestCase):
    def test_real_city_table_names_round_trip_exactly_through_production_p64x(self) -> None:
        compiler = next((shutil.which(name) for name in ("c++", "g++", "clang++") if shutil.which(name)), None)
        if compiler is None:
            self.skipTest("no C++ compiler available")

        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source = directory / "driver.cpp"
            executable = directory / "name-table-p64x"
            source.write_text(DRIVER, encoding="utf-8")
            command = [
                compiler, "-std=c++17", "-Wall", "-Wextra",
                "-I", str(ROOT / "src"), str(source),
                str(ROOT / "src/core/Utf8.cpp"),
                str(ROOT / "src/core/Utf8NamesCodec.cpp"),
                str(ROOT / "src/game/Utf8NamesStore.cpp"),
                str(ROOT / "src/game/P64XSaveExtension.cpp"),
                "-o", str(executable),
            ]
            build = subprocess.run(command, capture_output=True, text=True, timeout=180)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            result = subprocess.run(
                [str(executable), str(ROOT / "localization/ru/CityNames_UTF8_ENU.txt")],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
