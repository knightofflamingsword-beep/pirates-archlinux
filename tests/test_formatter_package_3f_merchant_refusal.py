#!/usr/bin/env python3
"""Source-level contract for the narrowly scoped VisitMerchant refusal migration."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TOWN_MENU = (ROOT / "src/town/TownMenu.cpp").read_text(encoding="utf-8")
CHALLENGE = (ROOT / "src/game/Challenge.cpp").read_text(encoding="utf-8")
HARNESS = (ROOT / "linux/tests/townmenu_visit_utf8.cpp").read_text(encoding="utf-8")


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

publish = "PublishMerchantRefusalText(refusal, sizeof(g_strBuffer));"
wrap = "WordWrap(48, 0);"
box = "ShowMessageBox(g_hudWidth / 16, g_hudHeight / 16, \"\", 0, MESSAGE_BOX_NO_TIMEOUT, NULL, UpdateLeaderScene,"
require(publish in visit, "the selected refusal must use the new production publication helper")
require(visit.index(publish) < visit.index(wrap) < visit.index(box),
        "refusal publication, wrapping and MessageBox order must remain unchanged")

generic = "PublishMerchantNationalityRefusal((int)g_player.allegiance, sizeof(g_strBuffer));"
require(visit.count(generic) == 2,
        "both generic NATIONALITY call sites must use the shared typed publication helper")

generic_helper_start = TOWN_MENU.index("static bool PublishMerchantNationalityRefusal(")
generic_helper_end = TOWN_MENU.index("#ifndef PIRATES_TOWNMENU_VISIT_TESTING", generic_helper_start)
generic_helper = TOWN_MENU[generic_helper_start:generic_helper_end]
require("g_textFormatter.m_language == LANGUAGE_RUSSIAN" in generic_helper,
        "generic NATIONALITY UTF-8 formatting must remain Russian-only")
require("!g_bTalkLikeAPirateDay" in generic_helper,
        "generic NATIONALITY must preserve Pirate-Day legacy formatting")
require("TryFormatUtf8TokensToBuffer(" in generic_helper and
        "Utf8FormatArgument::ListIndex(static_cast<size_t>(allegiance))" in generic_helper,
        "generic NATIONALITY must use the typed LIST_INDEX UTF-8 formatter")
require("g_textFormatter.SetText(s_merchantGenericNationalityRefusal, allegiance);" in generic_helper,
        "generic NATIONALITY failure must replay the original legacy SetText")
require("TestRussianMerchantNationalityCatalogueLookup" in HARNESS and
        "m_utf8Translations[hash]" in HARNESS,
        "Russian NATIONALITY coverage must check the expanded sentence's catalogue hash")
require("TestRussianMerchantNationalitySubstitution" in HARNESS and
        "TestMerchantNationalityPublicationFailure" in HARNESS,
        "Russian NATIONALITY substitution and publication failure must be covered")
require("TestRussianMerchantNationalityFormattingFallback" in HARNESS and
        "TestNonRussianMerchantNationalityLegacy" in HARNESS and
        "TestPirateDayMerchantNationalityLegacy" in HARNESS,
        "generic NATIONALITY formatting fallback and legacy paths must be covered")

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


# Package 3F DivideLoot migration contract. Formatter helpers and a forced-retirement
# control-flow scenario are production-linked in the focused town-menu harness.
divide_helpers_start = TOWN_MENU.index("static bool AppendDivideLootUtf8Fragment(")
divide_helpers_end = TOWN_MENU.index("#if !defined(PIRATES_TOWNMENU_VISIT_TESTING) || defined(PIRATES_DIVIDE_LOOT_TESTING)\nbool DivideLoot()", divide_helpers_start)
divide_helpers = TOWN_MENU[divide_helpers_start:divide_helpers_end]

require(divide_helpers.count("g_textFormatter.SetText(") == 6,
        "DivideLoot must retain all six exact legacy SetText fallback operations")
require(divide_helpers.count("g_textFormatter.AppendText(") == 14,
        "DivideLoot must retain all fourteen exact legacy AppendText fallback operations")
require(divide_helpers.count("AppendDivideLootUtf8Fragment(") == 21,
        "all twenty original DivideLoot formatter call sites must have independent UTF-8 fragment operations")
require("Your health is @HEALTH" in divide_helpers
        and "Though your health is @HEALTH" in divide_helpers,
        "both original health SetText branches must remain separately formatted")
require("g_textFormatter.m_language == LANGUAGE_RUSSIAN" in divide_helpers,
        "DivideLoot UTF-8 formatting must remain Russian-only")
require("!g_bTalkLikeAPirateDay" in divide_helpers,
        "Pirate-Day DivideLoot formatting must retain legacy OnTextFormatted behavior")
require("g_textFormatter.m_output != g_strBuffer" in divide_helpers
        and "g_textFormatter.m_outputSize != static_cast<int>(sizeof(g_strBuffer))" in divide_helpers,
        "DivideLoot UTF-8 publication must require the exact legacy output-buffer mirror and capacity")
require("Utf8FormatName::TryCreate(g_playerShipNames[0])" in divide_helpers,
        "the flagship name must be converted through the typed UTF-8 name adapter")
require("Utf8FormatArgument::Number(crewShare)" in divide_helpers
        and "Utf8FormatArgument::Number(playerShare)" in divide_helpers
        and "Utf8FormatArgument::Number(elapsedYears)" in divide_helpers,
        "all DivideLoot numeric tokens must use typed number arguments")
require("Utf8FormatArgument::ListIndex(static_cast<std::size_t>(age))" in divide_helpers
        and "Utf8FormatArgument::ListIndex(static_cast<std::size_t>(month))" in divide_helpers,
        "HEALTH and MONTH must use typed list-index arguments")
require("FormatUtf8Literal" not in divide_helpers,
        "tokenized DivideLoot messages must not use the literal-only formatter")
require("rand(" not in divide_helpers and "GetAgeLevel(" not in divide_helpers
        and "SetDivisionMorale(" not in divide_helpers,
        "formatter helpers must not repeat gameplay, age, morale or RNG side effects")

divide_start = TOWN_MENU.index("bool DivideLoot()")
divide_end = TOWN_MENU.index("void BuildTownCardScene", divide_start)
divide = TOWN_MENU[divide_start:divide_end]
require("BeginDivideLootOffer(offerStaging);" in divide
        and "AppendDivideLootOfferShare(offerStaging, shareText, crewShare);" in divide
        and "FinishDivideLootOffer(offerStaging, shareText, crewShare, g_difficulty, playerShare);" in divide,
        "the offer must preserve the original SetText/share/morale/append ordering")
require(divide.index("BeginDivideLootOffer(offerStaging);")
        < divide.index("GetReformedShareStep()")
        < divide.index("AppendDivideLootOfferShare(offerStaging, shareText, crewShare);")
        < divide.index("SetDivisionMorale();")
        < divide.index("FinishDivideLootOffer(offerStaging, shareText, crewShare, g_difficulty, playerShare);"),
        "the offer's fragment order and morale side-effect boundary changed")
require(divide.count("GetAgeLevel()") == 1,
        "DivideLoot must compute age exactly once")
require("playerShare = sharePercents[g_difficulty] * g_player.stock[GT_Gold] / 100;" in divide
        and "crewShare = (g_player.stock[GT_Gold] - playerShare) / g_player.crew;" in divide
        and "crewShare = 0;" in divide,
        "the original player/crew share arithmetic and zero-crew branch must remain unchanged")
require("IsFixEnabled(FIX_DivideLootMorale)" in divide
        and "bool moraleDivided = false;" in divide
        and "moraleDivided = true;" in divide,
        "both DivideLoot morale-fix branches and their once-only guard must remain unchanged")
require("choice = !twoChoices + 1;" in divide,
        "forced retirement choice remapping must remain unchanged")
require("if (age == s_plunderAgeRetired)" in divide,
        "the age-based forced-retirement branch must remain unchanged")
require("for (int month = 0; month < rand() % s_plunderMonthsSpread + s_plunderMinMonths; ++month)" in divide,
        "the original RNG-in-loop condition and final condition draw must remain unchanged")
require("PublishDivideLootCareer(age, g_difficulty, g_elapsedYears, choiceText, age == s_plunderAgeRetired);" in divide
        and "PublishDivideLootRetirementConfirmation();" in divide
        and "PublishDivideLootMonth(g_elapsedGameTicks / TICKS_PER_MONTH % s_monthsPerYear," in divide,
        "career, confirmation and monthly messages must route through the migrated helpers")
require("TownMenuTestPublishDivideLootOffer" in TOWN_MENU
        and "TownMenuTestPublishDivideLootCareer" in TOWN_MENU
        and "TownMenuTestPublishDivideLootMonth" in TOWN_MENU,
        "production formatting helpers must be exposed only through narrow test wrappers")
require("#if !defined(PIRATES_TOWNMENU_VISIT_TESTING) || defined(PIRATES_DIVIDE_LOOT_TESTING)" in TOWN_MENU,
        "the focused harness must compile the real DivideLoot body for control-flow coverage")

print("Package 3F TownMenu refusal/DivideLoot source contract passed")
