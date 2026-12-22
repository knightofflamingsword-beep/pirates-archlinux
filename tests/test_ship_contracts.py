"""Golden-master checks for the legacy ship data contracts.

These are deliberately source-level tests: the data is currently defined as C++
aggregate initializers. The tests pin the exact initializer values and the
numeric IDs without linking the entire game executable.
"""
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TYPES = (ROOT / "src/game/GameTypes.h").read_text(encoding="utf-8")
GLOBALS = (ROOT / "src/game/GameGlobals.cpp").read_text(encoding="utf-8")
MODELS = (ROOT / "src/sailing/GameModels.cpp").read_text(encoding="utf-8")


SHIP_NAMES = [
    "ST_WarCanoe", "ST_Sloop", "ST_Brigantine", "ST_CoastalBarque",
    "ST_Fluyt", "ST_Merchantman", "ST_Frigate", "ST_FastGalleon",
    "ST_TradeGalleon", "ST_Pinnace", "ST_SloopOfWar", "ST_Brig",
    "ST_Barque", "ST_LargeFluyt", "ST_LargeMerchantman",
    "ST_LargeFrigate", "ST_WarGalleon", "ST_RoyalGalleon",
    "ST_MailRunner", "ST_RoyalSloop", "ST_BrigOfWar", "ST_OceanBarque",
    "ST_WestIndiaman", "ST_EastIndiaman", "ST_ShipOfTheLine",
    "ST_FlagGalleon", "ST_TreasureGalleon",
]

SHIP_TYPES = [
    [3, 2, 0, 50, 8, 20, -128, 144, 640, 623, 0, 8, 270, 100, 100, 100, 100],
    [4, 4, 2, 75, 12, 40, -128, 230, 750, 809, 0, 43, 320, 100, 100, 100, 100],
    [6, 5, 1, 125, 20, 60, -128, 300, 965, 1060, 0, 36, 419, 100, 100, 100, 100],
    [5, 6, 0, 75, 12, 60, -128, 340, 1325, 1350, 0, -21, 575, 100, 100, 100, 100],
    [6, 8, 0, 50, 8, 80, -128, 340, 1222, 1350, 0, 224, 536, 100, 100, 100, 100],
    [8, 10, 0, 125, 16, 100, -128, 430, 1350, 1265, 0, 37, 547, 100, 100, 100, 100],
    [8, 7, 1, 200, 32, 80, -128, 320, 1300, 1467, 0, -19, 573, 100, 100, 100, 100],
    [8, 7, 1, 160, 24, 80, -128, 500, 1550, 1896, 0, 6, 796, 100, 100, 100, 100],
    [8, 12, 0, 100, 20, 120, -128, 580, 1608, 1876, 0, 29, 700, 100, 100, 100, 100],
    [3, 2, 0, 60, 10, 25, -128, 300, 1067, 1071, 0, 73, 411, 100, 100, 100, 100],
    [4, 4, 1, 100, 16, 50, -128, 240, 700, 1020, 0, 43, 320, 100, 100, 100, 100],
    [6, 6, 1, 150, 24, 70, -128, 300, 940, 1120, 0, 36, 419, 100, 100, 100, 100],
    [5, 6, 0, 100, 16, 70, -128, 320, 1350, 1400, 0, -21, 575, 100, 100, 100, 100],
    [6, 9, 0, 75, 12, 100, -128, 340, 1300, 1560, 0, 224, 536, 100, 100, 100, 100],
    [8, 10, 0, 125, 20, 120, -128, 340, 1360, 1200, 0, 37, 547, 100, 100, 100, 100],
    [8, 7, 1, 250, 40, 90, -128, 320, 1300, 1700, 0, -19, 573, 100, 100, 100, 100],
    [8, 7, 1, 200, 32, 90, -128, 500, 1600, 2220, 0, 6, 796, 100, 100, 100, 100],
    [8, 12, 0, 150, 32, 130, -128, 580, 1580, 2230, 0, 29, 700, 100, 100, 100, 100],
    [3, 2, 1, 80, 12, 30, -128, 300, 1200, 1216, 0, 8, 270, 100, 100, 100, 100],
    [4, 4, 1, 125, 20, 60, -128, 240, 700, 1020, 0, 43, 320, 100, 100, 100, 100],
    [6, 6, 1, 200, 32, 80, -128, 300, 940, 1120, 0, 36, 419, 100, 100, 100, 100],
    [5, 6, 0, 125, 16, 80, -128, 320, 1350, 1400, 0, -21, 575, 100, 100, 100, 100],
    [6, 10, 0, 100, 16, 120, -128, 340, 1300, 1560, 0, 224, 536, 100, 100, 100, 100],
    [8, 10, 0, 150, 20, 140, -128, 340, 1360, 1200, 0, 37, 547, 100, 100, 100, 100],
    [8, 8, 1, 300, 48, 100, -128, 320, 1300, 1700, 0, -19, 573, 100, 100, 100, 100],
    [8, 8, 1, 250, 40, 100, -128, 500, 1600, 2220, 0, 6, 796, 100, 100, 100, 100],
    [8, 12, 0, 200, 40, 140, -128, 580, 1580, 2230, 0, 29, 700, 100, 100, 100, 100],
]

POINTS_OF_SAIL = [
    [-1, 2, 4, 5, 7, 8, 7, 6, 4, 6, 7, 8, 7, 5, 4, 2],
    [-1, -1, 3, 4, 6, 7, 7, 6, 5, 6, 7, 7, 6, 4, 3, -1],
    [-1, -1, 2, 4, 5, 6, 6, 6, 6, 6, 6, 6, 5, 4, 2, -1],
    [-1, -1, 2, 3, 4, 6, 6, 5, 5, 5, 6, 6, 4, 3, 2, -1],
    [-2, -1, -1, 2, 3, 4, 5, 6, 6, 6, 5, 4, 3, 2, -1, -1],
    [-1, -1, 2, 3, 4, 5, 6, 6, 6, 6, 6, 5, 4, 3, 2, -1],
    [-1, -1, 2, 3, 5, 6, 7, 7, 7, 7, 7, 7, 5, 3, 2, -1],
    [-1, -1, 1, 2, 4, 5, 6, 6, 6, 6, 6, 5, 4, 2, 1, -1],
    [-2, -1, -1, 2, 3, 4, 5, 6, 6, 6, 5, 4, 3, 2, -1, -1],
]

TRADER_SHIP_TYPES = [
    7, 11, 10, 1, 3, 1, 4, 9,
    8, 12, 23, 2, 5, 12, 4, 1,
    11, 1, 2, 1, 3, 1, 4, 1,
    8, 12, 5, 2, 5, 12, 13, 4,
]

NATION_WARSHIP_TYPES_INITIALIZERS = [
    10, 19, 7, 16, 25, 2, 20, 6, 15, 24,
    1, 10, 11, 6, 24, 9, 1, 10, 11, 6,
    24, 1, 10, 11, 6, 15,
]
NATION_WARSHIP_TYPES = NATION_WARSHIP_TYPES_INITIALIZERS + [0, 0, 0, 0]

SHIP_EXPLOSION_SIZES = [40, 24, 28, 40, 40, 40, 32, 40, 40]

WORLD_MODELS = [
    "tartane.kfm", "sloop1.kfm", "ship_brigantine.kfm", "barque.kfm",
    "fluyt.kfm", "ship_merman.kfm", "frigate.kfm", "FastGalleon.kfm",
    "treasure_galleon.kfm",
]
LOW_DETAIL_MODELS = [
    "tartane-lowend.kfm", "sloop1-lowend.kfm", "ship_brigantine-lowend.kfm",
    "barque-lowend.kfm", "Fluyt-lowend.kfm", "ship_merman-lowend.kfm",
    "frigate-lowend.kfm", "FastGalleon-lowend.kfm", "treasure_galleon-lowend.kfm",
]
BATTLE_MODELS = [name.removesuffix(".kfm") + "-battle.kfm" for name in WORLD_MODELS]


def strip_comments(source):
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.DOTALL)
    return re.sub(r"//[^\n]*", "", source)


def initializer_body(source, declaration):
    match = re.search(re.escape(declaration) + r"\s*=\s*\{", source)
    if not match:
        raise AssertionError("initializer not found: " + declaration)
    opening = source.find("{", match.start(), match.end())
    depth = 1
    i = opening + 1
    while i < len(source) and depth:
        if source.startswith("//", i):
            newline = source.find("\n", i)
            i = len(source) if newline == -1 else newline + 1
            continue
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            if end == -1:
                raise AssertionError("unterminated block comment")
            i = end + 2
            continue
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
        i += 1
    if depth:
        raise AssertionError("unterminated initializer: " + declaration)
    return source[opening + 1:i - 1]


def numbers(source):
    return [int(value) for value in re.findall(r"(?<![\w.])-?\d+", strip_comments(source))]


def braced_rows(body):
    return [numbers(row) for row in re.findall(r"\{([^{}]*)\}", strip_comments(body))]


def enum_members(source, enum_name):
    match = re.search(r"\benum\s+" + re.escape(enum_name) + r"\s*\{([^}]*)\}", source, re.DOTALL)
    if not match:
        raise AssertionError("enum not found: " + enum_name)
    return [(name, int(value)) for name, value in
            re.findall(r"\b([A-Za-z_]\w*)\s*=\s*(-?\d+)", strip_comments(match.group(1)))]


def indexed_model_loads(source, expression):
    matches = re.findall(
        re.escape(expression) + r"\[(\d+)\]\.Load\(\"([^\"]+)\"", source
    )
    return [(int(index), filename) for index, filename in matches]


class ShipContractTests(unittest.TestCase):
    def test_ship_type_ids_are_legacy_compatible(self):
        members = enum_members(TYPES, "eShipType")
        self.assertEqual(members, list(zip(SHIP_NAMES, range(27))) + [("ST_None", -1)])

    def test_ship_type_count_and_tier_grouping_are_unchanged(self):
        self.assertRegex(TYPES, r"SHIP_COUNT\s*=\s*256\b")
        self.assertRegex(TYPES, r"FLEET_SIZE\s*=\s*8\b")
        self.assertRegex(TYPES, r"SHIP_TYPE_COUNT\s*=\s*ST_TreasureGalleon\s*\+\s*1")
        self.assertRegex(TYPES, r"SHIP_KINDS\s*=\s*ST_Pinnace\s*-\s*ST_WarCanoe")
        self.assertRegex(TYPES, r"SHIP_TIERS\s*=\s*SHIP_TYPE_COUNT\s*/\s*SHIP_KINDS")
        self.assertEqual(len(SHIP_NAMES), 27)
        self.assertEqual(27 // 9, 3)
        self.assertEqual([i % 9 for i in range(27)], list(range(9)) * 3)
        self.assertEqual([i // 9 for i in range(27)], [0] * 9 + [1] * 9 + [2] * 9)

    def test_ship_binary_layout_is_pinned(self):
        self.assertIn("typedef char _check_size_ShipType[sizeof(ShipType) == 68 ? 1 : -1];", TYPES)
        self.assertIn("typedef char _check_size_Ship[sizeof(Ship) == 1116 ? 1 : -1];", TYPES)
        self.assertRegex(TYPES, r"struct Ship\s*\{\s*short type;")
        self.assertIn("char reserved98[964];", TYPES)

    def test_all_27_ship_definitions_match_the_baseline(self):
        actual = braced_rows(initializer_body(GLOBALS, "g_shipTypes[SHIP_TYPE_COUNT]"))
        self.assertEqual(len(actual), 27)
        self.assertTrue(all(len(row) == 17 for row in actual))
        self.assertEqual(actual, SHIP_TYPES)

    def test_sailing_performance_table_matches_the_baseline(self):
        actual = braced_rows(initializer_body(GLOBALS, "g_pointsOfSail[9][16]"))
        self.assertEqual(len(actual), 9)
        self.assertTrue(all(len(row) == 16 for row in actual))
        self.assertEqual(actual, POINTS_OF_SAIL)

    def test_trader_and_nation_warship_selection_tables_match(self):
        traders = numbers(initializer_body(GLOBALS, "g_traderShipTypes[32]"))
        warships = numbers(initializer_body(GLOBALS, "g_nationWarshipTypes[6][5]"))
        self.assertEqual(traders, TRADER_SHIP_TYPES)
        self.assertEqual(len(traders), 32)
        self.assertEqual(warships, NATION_WARSHIP_TYPES_INITIALIZERS)
        self.assertEqual(len(warships), 26)
        self.assertRegex(GLOBALS, r"g_nationWarshipTypes\\s*\\[6\\]\\s*\\[5\\]")
        self.assertEqual(warships + [0] * 4, NATION_WARSHIP_TYPES)

    def test_ship_explosion_sizes_match_the_baseline(self):
        actual = numbers(initializer_body(GLOBALS, "g_shipExplosionSizes[SHIP_KINDS]"))
        self.assertEqual(actual, SHIP_EXPLOSION_SIZES)

    def test_wake_depths_preserve_the_original_zero_filled_tail(self):
        declaration = re.search(
            r"float\s+g_sideFrothDepths\s*\[\s*SHIP_KINDS\s*\]\s*=\s*\{([^}]*)\}",
            GLOBALS,
            re.DOTALL,
        )
        self.assertIsNotNone(declaration)
        explicit_values = numbers(declaration.group(1))
        self.assertEqual(explicit_values, [15, 10, 0, 5])
        self.assertEqual(explicit_values + [0] * 5, [15, 10, 0, 5, 0, 0, 0, 0, 0])

    def test_world_low_detail_and_battle_models_keep_family_order(self):
        self.assertEqual(indexed_model_loads(MODELS, "g_shipTypeModels"), list(enumerate(WORLD_MODELS)))
        low_detail = re.findall(
            r"g_shipTypeModels\[(\d+)\]\.SetLowDetailModel\(\"([^\"]+)\"",
            MODELS,
        )
        self.assertEqual([(int(i), name) for i, name in low_detail], list(enumerate(LOW_DETAIL_MODELS)))
        self.assertEqual(indexed_model_loads(MODELS, "g_shipBattleModels"), list(enumerate(BATTLE_MODELS)))


if __name__ == "__main__":
    unittest.main()
