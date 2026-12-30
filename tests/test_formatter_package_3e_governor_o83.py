#!/usr/bin/env python3
"""Source and CTest registration contract for Governor O83 farewell."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOVERNOR = (ROOT / "src/town/Governor.cpp").read_text(encoding="utf-8")
HARNESS = (ROOT / "linux/tests/formatter_package_3e_governor.cpp").read_text(
    encoding="utf-8"
)
CMAKE = (ROOT / "linux/tests/CMakeLists.txt").read_text(encoding="utf-8")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


expected_templates = (
    'static const char s_governorFarewellSpanish[] = "Good Bye, @RANK @PCNAME.\\n";',
    'static const char s_governorFarewellFrench[] = "Au revoir, @RANK @PCNAME.\\n";',
    'static const char s_governorFarewellDutch[] = "\'Till next time, @RANK @PCNAME.\\n";',
    'static const char s_governorFarewellDefault[] = "Good day @RANK @PCNAME.\\n";',
)
for template in expected_templates:
    require(template in GOVERNOR, f"missing original O83 nation template: {template}")

helper_start = GOVERNOR.index("static void FormatGovernorFarewell(int nation)")
helper_end = GOVERNOR.index("static const char s_governorWeddingPronouncement[]", helper_start)
helper = GOVERNOR[helper_start:helper_end]
for required in (
    "RankWith(nation)",
    "Utf8FormatName::TryCreate(playerNameSnapshot)",
    "TownUtf8Chain::Argument::Name",
    "text.SetTokens(source, {rankArgument, playerNameArgument}",
    "g_textFormatter.SetText(format, rankSnapshot, playerNameSnapshot)",
    "g_textFormatter.m_language == LANGUAGE_RUSSIAN && !g_bTalkLikeAPirateDay",
):
    require(required in helper, f"O83 formatter is missing required typed behavior: {required}")
for forbidden in (
    "WordWrap(",
    ".Wrap(",
    "ShowGovernorBox",
    "PlayTownSceneAnimation",
    "StopTownDialogSounds",
    "EndTownScene",
    "StopMansionSounds",
    "g_gameFlags",
):
    require(forbidden not in helper, f"O83 formatting helper must not contain {forbidden}")

farewell_start = GOVERNOR.index("sayFarewell:\n")
farewell_end = GOVERNOR.index("\n    }\n}", farewell_start)
farewell = GOVERNOR[farewell_start:farewell_end]
require("FormatGovernorFarewell(stats.nation);" in farewell, "SpeakToLeader must call the O83 formatter")
require("GOVERNOR_FAREWELL_DAUGHTER" in farewell and
        "GOVERNOR_FAREWELL_ALONE" in farewell,
        "the original distinct farewell branches must remain")
for required in (
    "PlayTownSceneAnimation(GOVERNOR_ANIM_EXIT_DAUGHTER)",
    "PlayTownSceneAnimation(GOVERNOR_ANIM_EXIT)",
    "ShowGovernorBox(g_hudWidth / 4, g_hudHeight / 12, s_governorWaitTimeout)",
    "g_sceneEndsBoxWait = 0;",
    "EndTownScene();",
    "g_gameFlags &= ~GF_InTownScene;",
    "StopMansionSounds(false);",
):
    require(required in farewell, f"original O83 scene cleanup is missing: {required}")
require(farewell.count("ShowGovernorBox(") == 2,
        "only DAUGHTER and ALONE may show the O83 farewell box")

for required in (
    "GovernorTestRunSpeakToLeaderFarewell",
    "TestGovernorO83NationTemplates",
    "TestGovernorO83RussianAndFallback",
    "TestGovernorO83LegacyModesAndFarewellStates",
):
    require(required in HARNESS, f"missing production-linked O83 test: {required}")

cases = (
    "g3e_o83_nation_templates",
    "g3e_o83_russian_fallback",
    "g3e_o83_legacy_and_farewell_states",
)
for case in cases:
    require(case in CMAKE, f"O83 production scenario is not registered in CTest: {case}")
require(
    "game.formatter_package_3e.governor.g3e_o83_source_contract" in CMAKE
    and "\${ROOT}/tests/test_formatter_package_3e_governor_o83.py" in CMAKE,
    "O83 Python source contract is not registered in CTest",
)

print("Governor O83 typed UTF-8 source and CTest contract: OK")
