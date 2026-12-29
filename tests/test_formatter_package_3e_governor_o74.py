#!/usr/bin/env python3
"""Source ownership/order contract for Governor O74 wedding pronouncement."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "src/town/Governor.cpp").read_text(encoding="utf-8")
HARNESS = (ROOT / "linux/tests/formatter_package_3e_governor.cpp").read_text(encoding="utf-8")
CMAKE = (ROOT / "linux/tests/CMakeLists.txt").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def function_body(source: str, signature: str) -> str:
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 0
    quote = None
    escaped = False
    line_comment = False
    block_comment = False
    i = opening
    while i < len(source):
        char = source[i]
        nxt = source[i + 1] if i + 1 < len(source) else ""
        if line_comment:
            if char == "\n":
                line_comment = False
            i += 1
            continue
        if block_comment:
            if char == "*" and nxt == "/":
                block_comment = False
                i += 2
            else:
                i += 1
            continue
        if quote is not None:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            i += 1
            continue
        if char == "/" and nxt == "/":
            line_comment = True
            i += 2
            continue
        if char == "/" and nxt == "*":
            block_comment = True
            i += 2
            continue
        if char in ("'", '"'):
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[opening:i + 1]
        i += 1
    raise AssertionError(f"unterminated function: {signature}")


HELPER = function_body(SOURCE, "static void SetGovernorWeddingPronouncement()")
speak_start = SOURCE.index("void SpeakToLeader(int cityIndex)")
speak_end = SOURCE.index("DescribeNearbyDeliveryMission(cityIndex", speak_start)
OWNER = SOURCE[speak_start:speak_end]

require("g_textFormatter.m_language == LANGUAGE_RUSSIAN && !g_bTalkLikeAPirateDay" in HELPER,
        "O74 UTF-8 path must remain Russian-only and disabled on Pirate Day")
require("weddingText.SetLiteral(source," in HELPER and
        "weddingText.Wrap(40, 0);" in HELPER and
        "weddingText.Publish();" in HELPER,
        "O74 must stage the literal, preserve WordWrap(40, 0), then publish")
require("g_textFormatter.SetText(s_governorWeddingPronouncement);" in HELPER and
        "WordWrap(40, 0);" in HELPER,
        "O74 fallback and legacy route must replay the original SetText + WordWrap pair")
require("s_governorWeddingPronouncementTestFailure == 1" in HELPER and
        'source = "\\xC0";' in HELPER,
        "O74 failure injection must invalidate only the wedding-pronouncement literal")

start = OWNER.index("if (romance == RP_GotRescueReward && !(g_gameFlags & GF_Married))")
branch = OWNER[start:]
expected_order = [
    "SetGovernorWeddingPronouncement();",
    "g_sceneEndsBoxWait = 0;",
    "PlayWeddingScene(g_lastCityVisited, 0, 0);",
    "QueuePlayMusic(S2D_Carib_Town_Main_Music",
    "g_gameFlags |= GF_Married;",
    "town.romanceProgress++;",
    "stats.flags = (eCityFlags)(stats.flags | CF_MarriedDaughter);",
    "AddLogEvent(LE_PlayerMarried, cityIndex, 0, 0);",
]
positions = [branch.index(item) for item in expected_order]
require(positions == sorted(positions),
        "O74 publication must remain before the original wedding scene and unchanged marriage effects")
require(branch.count("SetGovernorWeddingPronouncement();") == 1,
        "the accepted wedding branch must invoke the O74 owner exactly once")
require("WordWrap(40, 0);" not in branch,
        "the direct O74 wrap must be owned by the new atomic text helper")

require("void TestO74WeddingPronouncement(" in HARNESS and
        "TestO74AtomicFallback()" in HARNESS,
        "O74 must have production-linked UTF-8 and fallback tests")
for scenario in (
    "o74_russian_wedding_pronouncement",
    "o74_non_russian_legacy",
    "o74_pirate_day_legacy",
    "o74_fallback",
):
    require(scenario in HARNESS and scenario in CMAKE,
            f"O74 production-linked scenario is missing: {scenario}")
require("o74_source_contract" in CMAKE,
        "O74 source contract must be registered in CTest")

print("Governor O74 source contract passed")
