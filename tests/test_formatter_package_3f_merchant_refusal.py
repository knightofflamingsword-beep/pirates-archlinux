#!/usr/bin/env python3
"""Source-level contract for the narrowly scoped VisitMerchant refusal migration."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TOWN_MENU = (ROOT / "src/town/TownMenu.cpp").read_text(encoding="utf-8")
CHALLENGE = (ROOT / "src/game/Challenge.cpp").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


helper_start = TOWN_MENU.index("static bool PublishMerchantRefusalText(")
helper_end = TOWN_MENU.index("#ifndef PIRATES_TOWNMENU_VISIT_TESTING", helper_start)
helper = TOWN_MENU[helper_start:helper_end]

require("g_textFormatter.m_language == LANGUAGE_RUSSIAN" in helper,
        "the UTF-8 refusal path must remain Russian-only")
require("!g_bTalkLikeAPirateDay" in helper,
        "Pirate-Day text must continue through legacy OnTextFormatted")
require("TryFormatUtf8LiteralToBuffer(" in helper,
        "the selected refusal must be published through the existing literal buffer adapter")
require("g_textFormatter.SetText(refusal);" in helper,
        "UTF-8 failure must replay the already selected refusal through the legacy formatter")

visit_start = TOWN_MENU.index("void VisitMerchant(int cityIndex)")
visit_end = TOWN_MENU.index("void VisitShipwright(int cityIndex)", visit_start)
visit = TOWN_MENU[visit_start:visit_end]

for selected in (
    "g_player.specialItems[IT_IndianArtifact] == 0 ? g_textIndianNoHelp : g_textIndianCruel",
    "g_textPirateHunter",
    "g_textCaptainGrudge",
    "enemy ? g_textMerchantEnemy : g_textMerchantVillain",
):
    require(selected in visit, f"VisitMerchant refusal selection changed or disappeared: {selected}")
require("g_textIndianNoRisk" not in visit,
        "IndianNoRisk belongs to TownLeaders and must not be added to VisitMerchant")
require("if (g_bIndianRelations && g_cityStats[cityIndex].nation == NAT_Indian)" in visit,
        "the Indian-relations refusal guard must remain unchanged")
require("else if (g_bPirateHavenRelations && g_cityStats[cityIndex].nation == NAT_Pirate)" in visit,
        "the pirate-haven refusal guard must remain unchanged")
require("g_player.favorWithNations[NAT_Pirate] < HAVEN_HOSTILE_FAVOR_BELOW" in visit,
        "PirateHunter must retain priority below the existing hostile-favour threshold")
require("else if (g_bEnemyMerchantsRefuse && g_cityStats[cityIndex].nation >= NAT_Spanish" in visit,
        "the enemy-merchant refusal guard must remain unchanged")
require("g_warPeace[nation * NATION_SLOTS + g_player.allegiance] == WP_War" in visit,
        "the enemy-merchant war relation must remain unchanged")

publish = "PublishMerchantRefusalText(refusal, sizeof(g_strBuffer), false);"
wrap = "WordWrap(48, 0);"
box = "ShowMessageBox(g_hudWidth / 16, g_hudHeight / 16, \"\", 0, MESSAGE_BOX_NO_TIMEOUT, NULL, UpdateLeaderScene,"
require(publish in visit, "the selected refusal must use the new production publication helper")
require(visit.index(publish) < visit.index(wrap) < visit.index(box),
        "refusal publication, wrapping and MessageBox order must remain unchanged")

generic = 'g_textFormatter.SetText("We do not trade with @NATIONALITY heretics.\\n", (int)g_player.allegiance);'
require(generic in visit,
        "the independent NATIONALITY fallback must preserve the player's allegiance argument")
require("ShowMessageBox(g_hudWidth / 4, g_hudHeight / 12" in visit,
        "the generic NATIONALITY fallback must retain its original geometry")
require(visit.index("BeginLeaderScene(cityIndex, true);") < visit.index("TownMenuFadeOutScene();")
        < visit.index("EndLeaderScene();"),
        "leader-scene setup and cleanup order must remain unchanged")

for name, literal in (
    ("g_textIndianNoHelp", "'Your people have shown no understanding of ours, only cruelty. Why should I help you?'"),
    ("g_textIndianCruel", "'You may understand our ways, but you are no less cruel to us than your ignorant countrymen.'"),
    ("g_textPirateHunter", "'You're a filthy pirate-hunter! Get out of here!'"),
    ("g_textCaptainGrudge", "'Get out of here! The cap'n 'll have me neck if I'm caught helpin' you!'"),
    ("g_textMerchantEnemy", "'I'll not sell a single biscuit to the enemies of my King. Be off with you!'"),
    ("g_textMerchantVillain", "'Trade with villainous scum like you? Out of my shop before I call the guard, you black-hearted cutthroat!'"),
):
    require(name in visit, f"VisitMerchant no longer selects {name}")
    require(literal in CHALLENGE, f"the original source literal for {name} changed")

print("VisitMerchant refusal source contract passed")
