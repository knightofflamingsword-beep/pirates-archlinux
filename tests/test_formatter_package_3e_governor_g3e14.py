#!/usr/bin/env python3
"""Source scope and ordering contract for Governor nearest-enemy messages O37/O38/O39 (G3E-14)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "src/town/Governor.cpp").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def body_after(signature: str, end_signature: str) -> str:
    start = SOURCE.index(signature)
    end = SOURCE.index(end_signature, start)
    return SOURCE[start:end]


NOTICE = body_after(
    "static void FormatGovernorNearestEnemyNotice",
    "static void FormatGovernorNearestEnemyRouteLabel",
)
ROUTE = body_after(
    "static void FormatGovernorNearestEnemyRouteLabel",
    "template <typename GetDistance, typename GetRelation>",
)
SELECT = body_after(
    "template <typename GetDistance, typename GetRelation>",
    "static void ShowGovernorNearestEnemyMapNotice",
)
DISPLAY = body_after(
    "static void ShowGovernorNearestEnemyMapNotice",
    "#ifdef PIRATES_FORMATTER_PACKAGE_3E_GOVERNOR_TESTING\nbool GovernorTestRunNearestEnemyMap",
)
TEST_SEAM = body_after(
    "bool GovernorTestRunNearestEnemyMap",
    "#endif\n\n\nstatic const char s_governorWeddingPronouncement[]",
)
SPEAK = SOURCE[SOURCE.index("void SpeakToLeader(int cityIndex)") :]

SHORT_PREFIX = '"As this map will show, the nearest enemy city is the @NATIONALITY city of @CITYNAME, "'
SHORT_SUFFIX = '"which lies a short distance to the @DIRECTION.\\n";'
LONG_SUFFIX = '"which lies a long distance to the @DIRECTION.\\n";'

# Exact adjacent C++ literals and separate consumer roles. Each source string is split
# across two C++ string literals, so check both pieces rather than a synthetic joined line.
require("s_governorNearestEnemyShortNotice[]" in SOURCE and SHORT_PREFIX in SOURCE and SHORT_SUFFIX in SOURCE,
        "O37 short-distance source text must remain exact")
require("s_governorNearestEnemyLongNotice[]" in SOURCE and SHORT_PREFIX in SOURCE and LONG_SUFFIX in SOURCE,
        "O38 long-distance source text must remain exact")
require('static const char s_governorNearestEnemyRouteLabel[] = "Nearest Enemy City: @CITYNAME";' in SOURCE,
        "O39 route-label source must remain a separate CITYNAME format")
require("O37/O38/O39" in SOURCE and "O39 is a route title, not a governor message box" in DISPLAY,
        "nearest-enemy message and route-label ownership must remain distinct")

# O37/O38 argument order, typed domains, NameRecord validation, and atomic fallback.
require("GovernorNationalityArgument(nationalityIndex)" in NOTICE,
        "O37/O38 NATIONALITY must use the validated nationality list-index domain")
require("TownUtf8Chain::Argument::Name(cityName)" in NOTICE,
        "O37/O38 CITYNAME must use the validated NameRecord bridge")
require("GovernorDirectionArgument(direction)" in NOTICE,
        "O37/O38 DIRECTION must use the validated eight-entry list-index domain")
require("notice.SetTokens(source, {nationality, name, directionArgument}," in NOTICE,
        "O37/O38 typed argument order must remain NATIONALITY, CITYNAME, DIRECTION")
require("g_textFormatter.SetText(source, nationalityIndex, cityName, direction);" in NOTICE,
        "O37/O38 complete legacy SetText fallback inputs must remain original")
require("notice.Wrap(48, 0);" in NOTICE and "notice.Publish();" in NOTICE,
        "O37/O38 must wrap and atomically publish the complete notice")
require(NOTICE.index("notice.Wrap(48, 0);") < NOTICE.index("notice.Publish();"),
        "O37/O38 WordWrap(48, 0) must be inside the complete atomic chain")
require("FormatUtf8Literal" not in NOTICE,
        "O37/O38 token-bearing literals must use FormatUtf8, never FormatUtf8Literal")
require("g_textFormatter.m_language == LANGUAGE_RUSSIAN && !g_bTalkLikeAPirateDay" in NOTICE,
        "O37/O38 UTF-8 path must be Russian Modern only and disabled on Pirate Day")
require("WordWrap(48, 0);" in NOTICE and "g_textFormatter.SetText(source, nationalityIndex, cityName, direction);" in NOTICE,
        "O37/O38 non-Russian/Pirate-Day/Matching legacy path must preserve SetText and WordWrap")

# O39 is its own unwrapped, independently atomic route-label operation.
require("TownUtf8Chain::Argument::Name(cityName)" in ROUTE,
        "O39 CITYNAME must use the validated NameRecord bridge")
require("routeLabel.SetTokens(s_governorNearestEnemyRouteLabel, {name}," in ROUTE,
        "O39 must be formatted independently of the O37/O38 notice")
require("g_textFormatter.SetText(s_governorNearestEnemyRouteLabel, cityName);" in ROUTE,
        "O39 fallback must use the original single route-label SetText")
require("routeLabel.Publish();" in ROUTE and ".Wrap(" not in ROUTE and "WordWrap(" not in ROUTE,
        "O39 must publish the exact unwrapped label without running the notice wrapper")
require("g_textFormatter.m_language == LANGUAGE_RUSSIAN && !g_bTalkLikeAPirateDay" in ROUTE,
        "O39 UTF-8 path must be Russian Modern only and disabled on Pirate Day")
require("FormatUtf8Literal" not in ROUTE,
        "O39 CITYNAME token must not use FormatUtf8Literal")

# The production selector retains the original scan, filter order, strict comparison and tie behavior.
require("enemyCity = -1;" in SELECT and "enemyDistance = ANY_DISTANCE;" in SELECT,
        "selection must initialize the exact original sentinel values")
require("for (int other = 0; other < MAJOR_CITY_COUNT; ++other)" in SELECT,
        "selection must scan major cities in ascending original order")
require("if (!(g_cityStats[other].flags & (CF_Invisible | CF_NoHarbour)))" in SELECT,
        "invisible and no-harbour city filtering must remain before distance lookup")
require("int distance = getDistance(cityIndex, other);" in SELECT,
        "distance query must occur at the original point in the selection loop")
require("distance < enemyDistance && getRelation(nation, g_cityStats[other].nation) == WP_War &&" in SELECT,
        "selection must use strict closer-than comparison before war and port predicates")
require("(g_cityStats[other].flags & CF_HasPort)" in SELECT,
        "a selected enemy must still have CF_HasPort")
require(SELECT.index("distance < enemyDistance") < SELECT.index("getRelation(") <
        SELECT.index("CF_HasPort"),
        "the audited relation/port predicate order must remain unchanged")
require("GetRoughDistanceBetweenCities(fromCity, toCity)" in SPEAK and
        "RelationOf(nation, other)" in SPEAK,
        "SpeakToLeader must supply the original production distance and relation functions")
require("SelectGovernorNearestEnemy(" in SPEAK,
        "SpeakToLeader must route selection through the tested production selector")

# Rank/map-reach gates and map/notice/route action order are unchanged.
gate = "if (enemyCity != -1 && RankWith(stats.nation) == R_LetterOfMarque && enemyDistance < s_governorMapReach)"
require(gate in SPEAK, "original enemy/rank/map-reach gate must stay strict and in place")
require("ShowGovernorNearestEnemyMapNotice(cityIndex, enemyCity, enemyDistance);" in SPEAK,
        "the original gated map display must use the shared production consumer")
order = [
    "PlayTownSceneAnimation(GOVERNOR_ANIM_MAP);",
    "FormatGovernorNearestEnemyNotice(",
    "GovernorPackage3ECaptureNearestEnemyBox(",
    "StopTownDialogSounds();",
    "FormatGovernorNearestEnemyRouteLabel(",
    "ShowCityRouteOnMap(g_strBuffer, cityIndex, enemyCity);",
    "Sleep(s_governorMapWaitMs);",
    "FlushInput();",
]
cursor = 0
for operation in order:
    position = DISPLAY.find(operation, cursor)
    require(position >= 0, f"nearest-enemy display operation missing or out of order: {operation}")
    cursor = position + len(operation)
require("GovernorPackage3ECaptureCityRoute(g_strBuffer, cityIndex, enemyCity);" in DISPLAY,
        "test seam must capture the exact final O39 g_strBuffer at the route-call boundary")
require("GovernorPackage3ERecordNearestEnemySleep(s_governorMapWaitMs);" in DISPLAY and
        "GovernorPackage3ERecordNearestEnemyFlushInput();" in DISPLAY,
        "test-only route boundary must preserve the production wait/flush order")

# Failure injection is formatter-only: the formatter builders cannot own game/route actions.
require("s_governorNearestEnemyTestFailure == 1" in NOTICE and
        "s_governorNearestEnemyTestFailure == 2" in ROUTE,
        "O37/O38 and O39 must have independent formatter-failure injection points")
require("PlayTownSceneAnimation" not in NOTICE and "ShowCityRouteOnMap" not in NOTICE and
        "Sleep(" not in NOTICE and "FlushInput" not in NOTICE,
        "notice fallback must not replay map actions")
require("PlayTownSceneAnimation" not in ROUTE and "ShowCityRouteOnMap" not in ROUTE and
        "Sleep(" not in ROUTE and "FlushInput" not in ROUTE,
        "route fallback must not replay map actions")

# G3E-15 now owns the adjacent O40/O41 path, invoked at the original eligibility boundary.
require("static bool ShowGovernorBlockadeTraderOffer(" in SOURCE and
        "ShowGovernorBlockadeTraderOffer(cityIndex, enemyCity, stats)" in SPEAK,
        "O40/O41 must remain owned by the migrated helper at the original Governor boundary")

print("Governor G3E-14 nearest-enemy source contract passed")