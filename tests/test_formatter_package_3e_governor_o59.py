#!/usr/bin/env python3
"""Source ownership contract for the standalone Governor O59 jewelry-gift reply."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "src/town/Governor.cpp").read_text(encoding="utf-8")
HARNESS = (ROOT / "linux/tests/formatter_package_3e_governor.cpp").read_text(encoding="utf-8")
CMAKE = (ROOT / "linux/tests/CMakeLists.txt").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def function_body(signature: str) -> str:
    start = SOURCE.index(signature)
    opening = SOURCE.index("{", start)
    depth = 0
    quote = None
    escaped = False
    line_comment = False
    block_comment = False
    i = opening
    while i < len(SOURCE):
        char = SOURCE[i]
        nxt = SOURCE[i + 1] if i + 1 < len(SOURCE) else ""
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
                return SOURCE[opening:i + 1]
        i += 1
    raise AssertionError(f"unterminated function: {signature}")


BUILDER = function_body("static void SetGovernorJewelryThanks()")
OWNER = function_body("static void ShowGovernorJewelryRequest(")

require("g_textFormatter.m_language == LANGUAGE_RUSSIAN && !g_bTalkLikeAPirateDay" in BUILDER,
        "O59 UTF-8 path must remain Russian-only and disabled on Pirate Day")
require("thanksText.SetLiteral(source, []" in BUILDER and
        "thanksText.Publish();" in BUILDER,
        "O59 must stage a standalone UTF-8 literal and publish it")
require("g_textFormatter.SetText(s_governorJewelryThanks);" in BUILDER,
        "O59 fallback and all legacy locales must retain the original SetText")
require("s_governorJewelryTestFailure == 7" in BUILDER and
        'source = "\\xC0";' in BUILDER,
        "O59 failure injection must be isolated from C08's six chain fragments")
require("thanksText.Wrap(" not in BUILDER and "WordWrap(" not in BUILDER,
        "O59 must not gain a new wrapping operation")

thanks_pos = OWNER.index("SetGovernorJewelryThanks();")
second_box_pos = OWNER.index("GovernorPackage3ECaptureJewelryBox(", thanks_pos)
second_cleanup_pos = OWNER.index("StopTownDialogSounds();", second_box_pos)
positions = [
    thanks_pos,
    OWNER.index("char jewelry = g_player.specialItems[IT_Jewelry];", thanks_pos),
    OWNER.index("town.romanceProgress++;", thanks_pos),
    OWNER.index("town.playerFavor++;", thanks_pos),
    OWNER.index("town.totalDanceScore += jewelry * s_daughterJewelryDanceScore;", thanks_pos),
    OWNER.index("g_player.specialItems[IT_Jewelry] = jewelry - 1;", thanks_pos),
    OWNER.index("PlayTownSceneAnimation(DAUGHTER_ANIM_JEWELRY_GIVEN);", thanks_pos),
    second_box_pos,
    second_cleanup_pos,
]
require(positions == sorted(positions),
        "O59 publication must precede the exactly-once gift state, second message box, and its cleanup")
require("void TestO59GiftReply(" in HARNESS and
        "TestO59GiftReplyFallback()" in HARNESS,
        "O59 must have a production-linked success/fallback harness")
for scenario in (
    "o59_russian_gift_reply",
    "o59_non_russian_legacy",
    "o59_pirate_day_legacy",
    "o59_fallback",
):
    require(scenario in HARNESS and scenario in CMAKE,
            f"O59 production-linked scenario is missing: {scenario}")
require("o59_source_contract" in CMAKE,
        "O59 source contract must be registered in CTest")

print("Governor O59 source contract passed")
