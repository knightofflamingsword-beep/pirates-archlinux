#!/usr/bin/env python3
"""Source ownership/order contract for Governor suitor dialogue chains C10 and C11."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "src/town/Governor.cpp").read_text(encoding="utf-8")
HARNESS = (ROOT / "linux/tests/formatter_package_3e_governor.cpp").read_text(encoding="utf-8")
CMAKE = (ROOT / "linux/tests/CMakeLists.txt").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def body_after(signature: str, end_signature: str) -> str:
    start = SOURCE.index(signature)
    end = SOURCE.index(end_signature, start)
    return SOURCE[start:end]


C10_BUILD = body_after(
    "static void BuildGovernorSuitorInvitationText",
    "static void BuildGovernorSuitorLossText",
)
C10_OWNER = body_after(
    "static int ShowGovernorSuitorInvitation",
    "static bool HandleGovernorSuitorDuelResult",
)
C10_CHOICE = body_after(
    "static bool HandleGovernorSuitorInvitationChoice",
    "#ifdef PIRATES_FORMATTER_PACKAGE_3E_GOVERNOR_TESTING\nvoid GovernorPackage3ERecordSuitorPushTownScreenState",
)
C11_BUILD = body_after(
    "static void BuildGovernorSuitorLossText",
    "#endif\n\n#ifdef PIRATES_FORMATTER_PACKAGE_3E_GOVERNOR_TESTING\nint GovernorPackage3ECaptureSuitorBox",
)
C11_OWNER = SOURCE[SOURCE.index("static bool HandleGovernorSuitorDuelResult"):]
RUN_SUITOR = body_after(
    "static bool RunGovernorSuitorDuel",
    "#ifdef PIRATES_FORMATTER_PACKAGE_3E_GOVERNOR_TESTING\nbool GovernorTestRunSuitorDuel",
)
C10_BRANCH = body_after(
    "} else if (romance == RP_WonDuel) {",
    "} else if (romance == RP_Kidnapped) {",
)

for fragment in (
    "s_governorSuitorOpening",
    "s_governorSuitorFountain",
    "s_governorSuitorInjury",
    "s_governorSuitorFight",
    "s_governorSuitorForgotSword",
):
    require(fragment in C10_BUILD, f"C10 is missing source fragment {fragment}")

ordered_c10 = [
    "text.SetTokens(opening,",
    "text.AppendLiteral(fountain,",
    "text.AppendLiteral(injury,",
    "text.AppendLiteral(fight,",
    "text.AppendLiteral(sword,",
]
cursor = 0
for operation in ordered_c10:
    position = C10_BUILD.find(operation, cursor)
    require(position >= 0, f"missing or reordered C10 typed operation: {operation}")
    cursor = position + len(operation)
require(C10_BUILD.count("text.AppendLiteral(") == 4,
        "C10 must retain four distinct append operations after O64")
require("GovernorRankArgument(rankIndex), TownUtf8Chain::Argument::Name(g_playerName)" in C10_BUILD,
        "C10 O64 must use typed RANK followed by validated PCNAME")
for legacy in (
    "SetText(s_governorSuitorOpening, rankIndex, g_playerName)",
    "AppendText(s_governorSuitorFountain)",
    "AppendText(s_governorSuitorInjury)",
    "AppendText(s_governorSuitorFight)",
    "AppendText(s_governorSuitorForgotSword)",
):
    require(legacy in C10_BUILD, f"C10 atomic legacy replay is missing {legacy}")
require("FormatUtf8Literal" not in C10_BUILD,
        "token-bearing C10 O64 must not use FormatUtf8Literal")
require("PlayTownSceneAnimation" not in C10_BUILD and "ShowGovernorBox" not in C10_BUILD,
        "C10 formatter builder must not own animation or message-box side effects")

require("g_textFormatter.m_language == LANGUAGE_RUSSIAN && !g_bTalkLikeAPirateDay" in C10_OWNER,
        "C10 must use UTF-8 only for Russian outside Pirate Day")
require(C10_OWNER.index("suitorText.Wrap(56, 0);") <
        C10_OWNER.index("suitorText.Publish();") <
        C10_OWNER.index("PlayTownSceneAnimation(DAUGHTER_ANIM_DUEL);"),
        "C10 must wrap and publish the full five-operation chain before animation")
require("GovernorPackage3ECaptureSuitorBox(" in C10_OWNER and
        "MESSAGE_BOX_NO_TIMEOUT" in C10_OWNER,
        "C10 must preserve the daughter choice box and no-timeout setting")
require("if (choice == SUITOR_CHOICE_FIGHT)" in C10_CHOICE and
        "return false;" in C10_CHOICE and
        "PlayTownSceneAnimation(DAUGHTER_ANIM_DUEL_REFUSED);" in C10_CHOICE,
        "C10 must retain the fight choice mapping and original refusal animation")
require("g_sceneEndsBoxWait = 1;" in C10_CHOICE and
        "g_sceneEndsBoxWait = 0;" in C10_CHOICE and
        "s_governorWaitTimeout" in C10_CHOICE,
        "C10 refusal must preserve the wait-box state and timeout")

require("text.SetTokens(opening," in C11_BUILD and
        "text.AppendLiteral(farewell," in C11_BUILD,
        "C11 must preserve O70 and O71 as separate typed chain operations")
require("GovernorRankArgument(rankIndex), TownUtf8Chain::Argument::Name(g_playerName)" in C11_BUILD,
        "C11 O70 must use typed RANK followed by validated PCNAME")
require("SetText(s_governorSuitorLossOpening, rankIndex, g_playerName)" in C11_BUILD and
        "AppendText(s_governorSuitorLossFarewell)" in C11_BUILD,
        "C11 atomic legacy replay must retain both original formatter calls")
require("FormatUtf8Literal" not in C11_BUILD,
        "token-bearing C11 O70 must not use FormatUtf8Literal")
require("AddLogEvent(LE_PlayerDueledSuitor, cityIndex, 0, 0);" in C11_OWNER,
        "the suitor duel result must be logged exactly once outside formatter fallback")
require(C11_OWNER.index("suitorLossText.Wrap(48, 0);") <
        C11_OWNER.index("suitorLossText.Publish();") <
        C11_OWNER.index("PlayTownSceneAnimation(DAUGHTER_ANIM_DUEL);"),
        "C11 must wrap and publish before animation and daughter box")
require("town.romanceProgress = RP_None;" in C11_OWNER and
        "town.totalDanceScore = 0;" in C11_OWNER,
        "C11 must preserve the original romance and score reset")
require("return true;" in C11_OWNER,
        "C11 loss path must signal the original GOVERNOR_FAREWELL_NONE transition to its caller")

require("PlayTownSceneAnimation(DAUGHTER_ANIM_DUEL_ACCEPTED);" in RUN_SUITOR and
        "PopScreenState();" in RUN_SUITOR and
        "s_governorLandscapeStreamingInterval" in RUN_SUITOR and
        "StopMansionSounds(true);" in RUN_SUITOR and
        "PopCamera();" in RUN_SUITOR,
        "C10 accepted path must retain its original scene, streaming, sound and camera operations")
require(RUN_SUITOR.count("*Duel(") == 1 and
        "HandleGovernorSuitorDuelResult(cityIndex, stats, town, outcome)" in RUN_SUITOR,
        "C10 must enter exactly one production duel and hand its result to C11")
require("if (useUtf8DuelLabel)" in RUN_SUITOR and
        "TownUtf8Chain fianceDuelLabel;" in RUN_SUITOR,
        "O69 must use a separate typed UTF-8 label only for Russian non-Pirate-Day")
require('fianceDuelLabel.SetLiteral(labelSource, [] { g_textFormatter.SetText("Fiance"); });' in RUN_SUITOR and
        "fianceDuelLabel.Publish();" in RUN_SUITOR,
        "O69 must publish one literal and retain only the original SetText operation for fallback")
require('g_textFormatter.SetText("Fiance");' in RUN_SUITOR,
        "O69 must preserve the original SetText operation for non-Russian, Pirate-Day and fallback paths")
require("s_governorSuitorDuelLabelTestFailure == 1" in RUN_SUITOR and
        'labelSource = "\\xC0";' in RUN_SUITOR,
        "O69 failure injection must invalidate only its typed label source")
require(RUN_SUITOR.index("fianceDuelLabel.Publish();") < RUN_SUITOR.index("*Duel(") and
        RUN_SUITOR.count("*Duel(") == 1,
        "O69 must publish immediately before the unchanged single production Duel call")
require("void TestO69DuelLabel" in HARNESS and '"Жених"' in HARNESS and
        "TestO69AtomicFallback" in HARNESS,
        "O69 must have production-linked Russian text and isolated fallback scenarios")
for scenario in (
    "o69_russian_label",
    "o69_non_russian_legacy",
    "o69_pirate_day_legacy",
    "o69_fallback",
):
    require(scenario in HARNESS and f"    {scenario}" in CMAKE,
            f"O69 production-linked CTest scenario is missing: {scenario}")
require("town.romanceProgress++;" in RUN_SUITOR and
        "town.playerFavor++;" in RUN_SUITOR,
        "a won C10 duel must preserve the original romance and favor increments")

require("RunGovernorSuitorDuel(cityIndex, stats, town, beauty)" in C10_BRANCH and
        "HandleGovernorSuitorInvitationChoice" not in C10_BRANCH,
        "SpeakToLeader must route the original RP_WonDuel branch through the tested production state machine")

print("Governor C10/C11 source contract passed")
