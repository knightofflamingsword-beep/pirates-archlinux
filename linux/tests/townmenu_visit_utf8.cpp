#include "townmenu_visit_test_support.h"

#include <algorithm>
#include <cstring>
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

#include "audio/AudioScripts.h"
#include "audio/GameAudio.h"
#include "core/TextFormat.h"
#include "core/TextWrap.h"
#include "core/StringTable.h"
#include "core/Utf8FormatName.h"
#include "core/Utf8Text.h"
#include "game/CrewAllocation.h"
#include "game/GameGlobals.h"
#include "game/GameState.h"
#include "game/GameTypes.h"
#include "game/Challenge.h"
#include "scene/PlunderScene.h"
#include "ui/MessageBox.h"
#include "town/TownMenu.h"

bool TownMenuTestPublishMerchantRefusal(const char* refusal, std::size_t outputCapacity, bool forceUtf8Failure);
bool TownMenuTestPublishMerchantNationalityRefusal(int allegiance, std::size_t outputCapacity, bool forceUtf8Failure);
bool TownMenuTestPublishDivideLootOffer(int shareStep, int crewShare, int difficulty, int playerShare,
                                        bool forceUtf8Failure, int failFragment = 0);
bool TownMenuTestPublishDivideLootCareer(int age, int difficulty, int elapsedYears, int choiceText,
                                         bool retired, bool forceUtf8Failure, int failFragment = 0);
bool TownMenuTestPublishDivideLootRetirement(bool forceUtf8Failure);
bool TownMenuTestPublishDivideLootMonth(int month, int year, bool forceUtf8Failure);

namespace {

void Require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

void Require(bool condition, const std::string& message) {
    if (!condition) throw std::runtime_error(message);
}

std::string NormalizeWrappedText(std::string_view text) {
    std::string normalized;
    normalized.reserve(text.size());
    bool pendingSpace = false;
    for (unsigned char byte : text) {
        if (byte == ' ' || byte == '\t' || byte == '\n' || byte == '\r' || byte == '\f' || byte == '\v') {
            pendingSpace = !normalized.empty();
            continue;
        }
        if (pendingSpace) normalized.push_back(' ');
        normalized.push_back(static_cast<char>(byte));
        pendingSpace = false;
    }
    return normalized;
}

bool ContainsWrappedText(std::string_view text, std::string_view fragment) {
    return NormalizeWrappedText(text).find(NormalizeWrappedText(fragment)) != std::string::npos;
}

void SetName(NameRecord& record, const char* legacyText, int gender, int plural) {
    record.gender = gender;
    record.plural = plural;
    record.text = legacyText;
}

void AddToken(const char* name, eTextTokenKind kind, const std::vector<std::string>& values = {}) {
    TextVariable* variable = new TextVariable;
    variable->name = name;
    variable->kind = kind;
#if defined(PIRATES_MODERN)
    variable->valuesAreUtf8 = false;
#endif
    for (const std::string& value : values) {
        String item;
        item = value.c_str();
        TextVariable_AddValue(variable, &item);
    }
    g_textFormatter.m_variables.Add(variable);
}

void AddUtf8ListToken(const char* name, const std::vector<std::string>& values) {
    TextVariable* variable = new TextVariable;
    variable->name = name;
    variable->kind = TTK_LIST;
#if defined(PIRATES_MODERN)
    variable->valuesAreUtf8 = true;
#endif
    for (const std::string& value : values) {
        String item;
        item = value.c_str();
        TextVariable_AddValue(variable, &item);
    }
    g_textFormatter.m_variables.Add(variable);
}

void InitializeFormatter() {
    AddToken("NATIONALITY", TTK_LIST,
             {"Spanish", "English", "French", "Dutch", "Pirate", "Indian", "Jesuit"});
    AddToken("CITYTYPE", TTK_LIST,
             {"Capital", "Town", "Port", "Colony", "Trading Post", "Stronghold", "Village", "Outpost"});
    AddToken("RANK", TTK_LIST,
             {"None", "Letter of Marque", "Captain", "Major", "Colonel", "Admiral",
              "Baron", "Count", "Marquis", "Duke"});
    std::vector<std::string> uniques(64, " unique");
    AddToken("UNIQUES", TTK_LIST, uniques);
    AddToken("CITYNAME", TTK_PERSON);
    AddToken("TOP10", TTK_MALE);
    AddToken("PCNAME", TTK_MALE);
    AddToken("NUM", TTK_NUMBER);
    AddUtf8ListToken("HEALTH", {"отличное", "в норме", "хорошее", "удовлетворительное",
                                "плохое", "плохое", "критическое", "критическое"});
    AddUtf8ListToken("DIFFICULTY", {"Ученик", "Подмастерье", "Искатель приключений",
                                   "Разбойник", "Фехтовальщик"});
    AddUtf8ListToken("SHARE", {"5", "10", "20", "30", "50"});
    AddUtf8ListToken("MONTH", {"Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
                              "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"});
    AddToken("SHIPNAME", TTK_PERSON);

    g_textFormatter.m_language = LANGUAGE_RUSSIAN;
    g_textFormatter.m_tokenPrefix = '@';
    g_textFormatter.m_stringTable = nullptr;
    // The production game binds legacy formatter output to the shared UI buffer.
    // FormatV only publishes there when both fields are configured.
    g_textFormatter.m_output = g_strBuffer;
    g_textFormatter.m_outputSize = sizeof(g_strBuffer);
    StringTable closedTable;
    Utf8Text missing;
    Require(!closedTable.LookupUtf8(0x12345678, &missing),
            "production StringTable must reject lookups when no catalogue is open");
}

void ResetWorld() {
    TownMenuVisitTest::Reset();
    srand(0);
    std::memset(g_strBuffer, 0, sizeof(g_strBuffer));
    std::memset(g_curCityPrices, 0, sizeof(g_curCityPrices));
    std::memset(g_curCityPrevStock, 0, sizeof(g_curCityPrevStock));
    std::memset(g_curCityStock, 0, sizeof(g_curCityStock));

    g_cityStats[0] = CityStats{};
    g_cities[0] = City{};
    g_player = PlayerData{};
    g_ships[0] = Ship{};
    g_ships[1] = Ship{};
    g_topPirates[0] = TopPirate{};
    g_topPirates[1] = TopPirate{};
    g_shipTypes[0] = ShipType{};

    g_cityStats[0].nation = NAT_English;
    g_cityStats[0].type = CT_EnglishCity;
    g_cityStats[0].wealthLevel = 80;
    g_cityStats[0].populationLevel = 11;
    g_cityStats[0].flags = CF_None;

    g_cities[0].playerFavor = 300;
    g_cities[0].baseShopGold = 600;
    g_cities[0].baseRecruitableMen = 0;
    for (int good = 0; good < GOOD_TYPE_COUNT; ++good) {
        g_cities[0].goodPrices[good] = 2;
        g_cities[0].shopGoods[good] = 100;
    }

    g_player.crew = 80;
    g_player.monthsAtSea = 3;
    g_player.allegiance = NAT_English;
    g_player.favorWithNations[NAT_English] = 300;
    g_player.stock[GT_Gold] = 5000;
    g_shipTypes[0].maxCrew = 90;
    g_ships[0].type = 0;
    g_ships[0].crewCount = 0;
    g_topPirates[0].ordinal = 1;

    SetName(g_cityNames[0], "\xCF\xEE\xF0\xF2", NG_FEMALE, 1);          // Порт
    SetName(g_topPirateNames[1], "\xCF\xE8\xF0\xE0\xF2", NG_MALE, 0);   // Пират
    SetName(g_playerName, "\xCA\xE0\xEF\xE8\xF2\xE0\xED", NG_MALE, 0); // Капитан

    g_difficulty = DIF_Journeyman;
    g_elapsedGameTicks = 4 * TICKS_PER_MONTH;
    g_sailingFrameCount = 0;
    g_lastCityVisited = -1;
    g_talkedToInTavern = 0;
    g_curRecruitableMen = 0;
    g_curSpecialItemOffered = 0;
    g_curUpgradeOffered = 0;
    g_tavernRecruitResult = 0;
    g_townMusicVariant = NAT_English;
    g_gameFlags = 0;
    g_pendingScreenFlash = 0.0f;
    g_screenId = 0;
    g_screenDepth = 0;
    std::memset(g_screenStack, 0, sizeof(g_screenStack));
    g_bQuitting = 0;
    g_bWeddingMusicPlaying = 0;

    g_textFormatter.m_language = LANGUAGE_RUSSIAN;
    g_textFormatter.m_stringTable = nullptr;
}

void SetTown(int type, int nation) {
    g_cityStats[0].type = static_cast<eCityType>(type);
    g_cityStats[0].nation = static_cast<char>(nation);
    g_townMusicVariant = nation;
}

const TownMenuVisitTest::CapturedCard& FirstWaitCard() {
    for (const auto& card : TownMenuVisitTest::Cards()) {
        if (card.timeout == TOWN_CARD_WAIT) return card;
    }
    throw std::runtime_error("VisitTown did not show a waiting town card");
}

std::vector<const TownMenuVisitTest::CapturedCard*> WaitCards() {
    std::vector<const TownMenuVisitTest::CapturedCard*> result;
    for (const auto& card : TownMenuVisitTest::Cards()) {
        if (card.timeout == TOWN_CARD_WAIT) result.push_back(&card);
    }
    return result;
}

void RunLeave(const std::vector<int>& choices = {TOWN_OPTION_STATUS + 1}) {
    TownMenuVisitTest::SetChoices(choices);
    Require(VisitTown(0), "VisitTown should complete successfully");
    Require(g_screenDepth == 0, "VisitTown must balance the pushed screen state");
    Require(TownMenuVisitTest::LandscapeAttached(), "landscape must be reattached on exit");
    Require(TownMenuVisitTest::WaterDetail() == 3, "water detail must be restored on exit");
}

void TestTownTypes() {
    struct TownCase {
        int type;
        int nation;
        const char* mustContain;
        const char* mustNotContain;
    };
    const TownCase cases[] = {
        {CT_PirateHaven, NAT_Pirate, "Talk to the Captain", "Talk to the Governor"},
        {CT_IndianVillage, NAT_Indian, "Talk to the Chief", "Visit the Tavern"},
        {CT_JesuitMission, NAT_Jesuit, "Talk to the Abbot", "Visit the Tavern"},
        {CT_Settlement, NAT_English, "Talk to the Mayor", "Talk to the Governor"},
        {CT_EnglishCity, NAT_English, "Talk to the Governor", "Talk to the Mayor"},
    };
    for (const TownCase& test : cases) {
        ResetWorld();
        SetTown(test.type, test.nation);
        RunLeave();
        const std::string text = FirstWaitCard().text;
        Require(text.find(test.mustContain) != std::string::npos, "town-type menu text is missing");
        Require(text.find(test.mustNotContain) == std::string::npos, "town-type menu contains the wrong branch");
        Require(Utf8Text::IsValid(text), "town card must be valid UTF-8");
        Require(text.find("\xD0\x9F\xD0\xBE\xD1\x80\xD1\x82") != std::string::npos,
                "town description must contain the converted UTF-8 city name");
    }
}

void TestWealthVariants() {
    const struct { int wealth; const char* phrase; } cases[] = {
        {0, "quiet and desolate"},
        {40, "baking in the sun"},
        {80, "bustling with activity"},
        {120, "clean and prosperous"},
        {160, "brimming with wealth"},
        {220, "(pop. 2200)."},
    };
    for (const auto& test : cases) {
        ResetWorld();
        g_cityStats[0].wealthLevel = test.wealth;
        RunLeave();
        Require(FirstWaitCard().text.find(test.phrase) != std::string::npos,
                "wealth-level description branch changed");
    }
}

void SetResidentPirate(int shipIndex, unsigned int shipFlags = 0) {
    g_topPirates[1].goldPlundered = 1;
    g_topPirates[1].baseCity = 0;
    g_topPirates[1].shipIndex = static_cast<short>(shipIndex);
    if (shipIndex >= 0) g_ships[shipIndex].flags = static_cast<eShipFlags>(shipFlags);
}

void TestPirateHavenBranches() {
    // No captain here: keep the original captain line.
    ResetWorld();
    SetTown(CT_PirateHaven, NAT_Pirate);
    RunLeave();
    Require(FirstWaitCard().text.find("Talk to the Captain") != std::string::npos,
            "empty haven must address its Captain");

    // A captain with ship == -1 is not an at-sea captain.
    ResetWorld();
    SetTown(CT_PirateHaven, NAT_Pirate);
    SetResidentPirate(-1);
    RunLeave();
    Require(FirstWaitCard().text.find("Talk to ") != std::string::npos,
            "a shipless resident pirate must have the ordinary talk line");
    Require(FirstWaitCard().text.find("(at sea)") == std::string::npos,
            "ship == -1 must not select the at-sea branch");

    // Docked ships use the ordinary talk line and get no return-home side effects.
    ResetWorld();
    SetTown(CT_PirateHaven, NAT_Pirate);
    SetResidentPirate(1, SF_Docked);
    RunLeave();
    Require((g_ships[1].flags & SF_ReturningHome) == 0, "docked pirate ship must not be sent home");
    Require((FirstWaitCard().disabledOptions & (1 << TOWN_OPTION_TALK)) == 0,
            "docked captain must remain talk-enabled");

    // A ship at sea is sent home and the Talk option is disabled.
    ResetWorld();
    SetTown(CT_PirateHaven, NAT_Pirate);
    SetResidentPirate(1, SF_None);
    RunLeave();
    Require((g_ships[1].flags & SF_ReturningHome) != 0, "at-sea ship must receive SF_ReturningHome");
    Require(g_ships[1].startingCity == 18, "at-sea ship must use GetCityNearShip as its starting city");
    Require((FirstWaitCard().disabledOptions & (1 << TOWN_OPTION_TALK)) != 0,
            "at-sea captain's Talk option must be disabled");
    Require(FirstWaitCard().text.find("(at sea)") != std::string::npos,
            "at-sea branch text must be retained");
}

void TestChoiceRemapping() {
    const int towns[] = {CT_IndianVillage, CT_JesuitMission};
    for (int type : towns) {
        for (int original = 0; original <= 3; ++original) {
            ResetWorld();
            const int nation = type == CT_IndianVillage ? NAT_Indian : NAT_Jesuit;
            SetTown(type, nation);
            RunLeave({original, TOWN_OPTION_STATUS + 1});
            switch (original) {
            case 0:
                Require(TownMenuVisitTest::LeaderVisits() == 1, "short-menu choice 0 must map to Talk");
                break;
            case 1:
                Require(TownMenuVisitTest::MerchantVisits() == 1, "short-menu choice 1 must map to Trade");
                break;
            case 2:
                Require(TownMenuVisitTest::StatusVisits() == 1, "short-menu choice 2 must map to Check Status");
                break;
            case 3:
                Require(TownMenuVisitTest::LeaderVisits() == 0 &&
                        TownMenuVisitTest::MerchantVisits() == 0 &&
                        TownMenuVisitTest::StatusVisits() == 0,
                        "short-menu choice 3 must map to Leave");
                break;
            }
        }
    }
}

void TestDivideThresholdsAndDisabledMasks() {
    ResetWorld();
    SetTown(CT_Settlement, NAT_English);
    g_player.monthsAtSea = 1;
    RunLeave();
    Require((FirstWaitCard().disabledOptions & (1 << TOWN_OPTION_DIVIDE_PLUNDER)) != 0,
            "settlement divide option must be disabled before its sea-month threshold");

    ResetWorld();
    SetTown(CT_Settlement, NAT_English);
    g_player.monthsAtSea = 2;
    RunLeave();
    Require((FirstWaitCard().disabledOptions & (1 << TOWN_OPTION_DIVIDE_PLUNDER)) == 0,
            "settlement divide option must be enabled at its threshold");

    ResetWorld();
    SetTown(CT_EnglishCity, NAT_English);
    g_elapsedGameTicks = TICKS_PER_MONTH;
    RunLeave();
    Require((FirstWaitCard().disabledOptions & (1 << TOWN_OPTION_DIVIDE_PLUNDER)) != 0,
            "colony divide option must use elapsed-game months");

    ResetWorld();
    SetTown(CT_EnglishCity, NAT_English);
    g_elapsedGameTicks = 2 * TICKS_PER_MONTH;
    g_cityStats[0].flags = CF_NoHarbour;
    RunLeave();
    Require((FirstWaitCard().disabledOptions & (1 << TOWN_OPTION_DIVIDE_PLUNDER)) == 0,
            "colony divide option must be enabled at its elapsed-month threshold");
    Require((FirstWaitCard().disabledOptions & (1 << TOWN_OPTION_SHIPWRIGHT)) != 0,
            "CF_NoHarbour must still disable Shipwright");
}

void TestLeaveText() {
    const struct { int type; int nation; const char* landing; } cases[] = {
        {CT_PirateHaven, NAT_Pirate, "Leave Pirate Haven"},
        {CT_IndianVillage, NAT_Indian, "Leave Village"},
        {CT_JesuitMission, NAT_Jesuit, "Leave Mission"},
        {CT_Settlement, NAT_English, "Leave Town"},
        {CT_EnglishCity, NAT_English, "Leave Town"},
    };
    for (const auto& test : cases) {
        ResetWorld();
        SetTown(test.type, test.nation);
        g_gameFlags |= GF_InLandingParty;
        RunLeave();
        Require(FirstWaitCard().text.find(test.landing) != std::string::npos,
                "landing-party leave text variant is wrong");
        Require(FirstWaitCard().text.find("Sail away") == std::string::npos,
                "landing-party menu must not offer Sail away");

        ResetWorld();
        SetTown(test.type, test.nation);
        RunLeave();
        Require(FirstWaitCard().text.find("Sail away") != std::string::npos,
                "non-landing-party leave text must be Sail away");
    }
}

void TestRecruitNotification() {
    ResetWorld();
    SetTown(CT_EnglishCity, NAT_English);
    g_difficulty = DIF_Apprentice;
    g_cities[0].baseRecruitableMen = 100;
    g_player.promotions[NAT_English] = R_None;
    g_ships[0].crewCount = 0;
    TownMenuVisitTest::SetCrewHappiness(3);
    RunLeave({TOWN_OPTION_STATUS + 1, 1});
    const auto cards = WaitCards();
    Require(cards.size() >= 2, "recruit notification should show a second waiting card");
    Require(ContainsWrappedText(cards[1]->text, "group of"),
            "recruit notification's first fragment is missing");
    Require(ContainsWrappedText(cards[1]->text, "Let's sign them up."),
            "recruit notification's append fragment is missing");
    Require(Utf8Text::IsValid(cards[1]->text), "recruit notification must be valid UTF-8");
}

void TestGovernorNotification() {
    ResetWorld();
    SetTown(CT_EnglishCity, NAT_English);
    g_difficulty = DIF_Apprentice;
    g_cities[0].baseRecruitableMen = 0;
    g_player.promotions[NAT_English] = R_Captain;
    g_player.favorWithNations[NAT_English] = 300;
    g_cities[0].playerFavor = 300;
    RunLeave({TOWN_OPTION_STATUS + 1, 1});
    const auto cards = WaitCards();
    Require(cards.size() >= 2, "governor notification should show a second waiting card");
    Require(ContainsWrappedText(cards[1]->text, "governor requests"),
            "governor notification's formatted first fragment is missing");
    Require(ContainsWrappedText(cards[1]->text, "tell him I'm coming."),
            "governor notification's append fragment is missing");
    Require(Utf8Text::IsValid(cards[1]->text), "governor notification must be valid UTF-8");
}

void TestMerchantNotification() {
    ResetWorld();
    SetTown(CT_EnglishCity, NAT_English);
    g_difficulty = DIF_Apprentice;
    g_cities[0].baseRecruitableMen = 0;
    g_player.stock[GT_Luxuries] = 100;
    g_player.promotions[NAT_English] = R_None;
    RunLeave({TOWN_OPTION_STATUS + 1, 1});
    const auto cards = WaitCards();
    Require(cards.size() >= 2, "merchant notification should show a second waiting card");
    Require(ContainsWrappedText(cards[1]->text, "merchant will offer a good price"),
            "merchant notification's first fragment is missing");
    Require(ContainsWrappedText(cards[1]->text, "Let's sell them then."),
            "merchant notification's append fragment is missing");
    Require(Utf8Text::IsValid(cards[1]->text), "merchant notification must be valid UTF-8");
}

void TestMutinyNotification(bool singular) {
    ResetWorld();
    SetTown(CT_EnglishCity, NAT_English);
    g_difficulty = DIF_Journeyman;
    g_player.crew = 100;
    g_player.monthsAtSea = 7;
    if (singular) g_player.specialists |= SP_Quartermaster;
    TownMenuVisitTest::SetCrewHappiness(0);

    // In this city branch rand() is consumed three times by restocking before
    // the mutiny roll. Select a deterministic seed that also covers 1 deserter.
    unsigned int seed = 0;
    int expectedDeserters = 0;
    for (; seed < 100000; ++seed) {
        srand(seed);
        (void)rand();
        (void)rand();
        (void)rand();
        expectedDeserters = rand() % 25 + 2;
        if (singular) {
            expectedDeserters /= 2;
            if (expectedDeserters == 1) break;
        } else if (expectedDeserters >= 2) {
            break;
        }
    }
    Require(seed < 100000, "could not find deterministic mutiny seed");
    srand(seed);
    RunLeave();

    const auto cards = WaitCards();
    Require(cards.size() >= 2, "mutiny notification must show a second waiting card");
    Require(ContainsWrappedText(cards[1]->text, "mutinous after 7 months"),
            "mutiny notification must format the months at sea");
    if (singular) {
        Require(ContainsWrappedText(cards[1]->text, "1 crewman has deserted"),
                "singular mutiny wording is wrong");
    } else {
        Require(ContainsWrappedText(cards[1]->text, std::to_string(expectedDeserters) + " crewmen have deserted"),
                "multiple-deserter mutiny wording is wrong");
    }
    Require(g_player.crew == 100 - expectedDeserters,
            "mutiny must subtract the actual random deserter count");
    Require(TownMenuVisitTest::AllocationCalls() == 1,
            "mutiny must call UpdateCrewAndCargoAllocation exactly once");
    Require(TownMenuVisitTest::CrewAtAllocation() == g_player.crew,
            "crew subtraction must occur before UpdateCrewAndCargoAllocation");
    Require(g_strBuffer[0] == '\0', "mutiny path must clear the shared text buffer");
}

void TestNotificationFailureFallsBack() {
    ResetWorld();
    SetTown(CT_EnglishCity, NAT_English);
    g_difficulty = DIF_Apprentice;
    g_cities[0].baseRecruitableMen = 0;
    g_player.promotions[NAT_English] = R_Captain;
    g_player.favorWithNations[NAT_English] = 300;
    g_cities[0].playerFavor = 300;

    // 0x98 is undefined in CP1251. The UTF-8 name bridge must reject it;
    // VisitTown must still display the full notification through the legacy formatter.
    SetName(g_playerName, "\x98", NG_MALE, 0);
    RunLeave({TOWN_OPTION_STATUS + 1, 1});
    const auto cards = WaitCards();
    Require(cards.size() >= 2, "failed UTF-8 name conversion must fall back rather than leave town");
    Require(ContainsWrappedText(cards[1]->text, "governor requests"),
            "legacy fallback must show the complete governor notification");
    Require(ContainsWrappedText(cards[1]->text, "tell him I'm coming."),
            "legacy fallback must include the notification's appended choice fragment");
    Require(!Utf8Text::IsValid(cards[1]->text),
            "legacy fallback must preserve the undefined CP1251 byte instead of publishing UTF-8");
}

void TestRealRussianCatalogueTownDescription() {
    ResetWorld();
    Require(g_textFormatter.LoadTokens("localization/ru/text.ini"),
            "production TextFormatter must load the checked-in Russian text.ini");

    String cataloguePath;
    cataloguePath = "localization/ru/strings.tsv";
    StringTable* catalogue = new StringTable;
    Require(catalogue->Open(&cataloguePath, false, true) == STE_OK,
            "production StringTable must load the checked-in Russian strings.tsv");
    g_textFormatter.m_stringTable = catalogue;
    g_textFormatter.m_language = LANGUAGE_RUSSIAN;

    SetTown(CT_EnglishCity, NAT_English);
    g_cityStats[0].wealthLevel = 80;
    RunLeave();

    const std::string& card = FirstWaitCard().text;
    Require(Utf8Text::IsValid(card), "catalogue-translated town description must be valid UTF-8");
    Require(ContainsWrappedText(
                card, "Порт - колония в землях Англии (население: 2200). Здесь кипит жизнь."),
            "VisitTown must resolve the real CITYNAME, NATIONALITY, CITYTYPE and NUM arguments "
            "through the matching Russian catalogue row");
    Require(!ContainsWrappedText(card, "bustling with activity"),
            "catalogue integration must not silently fall back to the English source description");
}

StringTable*& MerchantRefusalCatalogueStorage()
{
    // StringTable::Close() touches engine globals, so destroy this fixture from
    // main() while those globals are still alive rather than at static teardown.
    static StringTable* catalogue = NULL;
    return catalogue;
}

StringTable& MerchantRefusalCatalogue()
{
    StringTable*& catalogue = MerchantRefusalCatalogueStorage();
    if (catalogue == NULL) {
        catalogue = new StringTable;
    }
    static bool opened = false;
    if (!opened) {
        String path;
        path = "localization/ru/strings.tsv";
        Require(catalogue->Open(&path, false, true) == STE_OK,
                "the real Russian catalogue must open for merchant refusal tests");
        opened = true;
    }
    return *catalogue;
}

void DestroyMerchantRefusalCatalogue()
{
    StringTable*& catalogue = MerchantRefusalCatalogueStorage();
    if (catalogue != NULL) {
        if (g_textFormatter.m_stringTable == catalogue) {
            g_textFormatter.m_stringTable = NULL;
        }
        delete catalogue;
        catalogue = NULL;
    }
}

void InitializeMerchantRefusalFormatter()
{
    ResetWorld();
    g_bTalkLikeAPirateDay = false;
    g_bCanadian = 0;
    g_textFormatter.m_language = LANGUAGE_RUSSIAN;
    g_textFormatter.m_stringTable = &MerchantRefusalCatalogue();
    g_textFormatter.m_output = g_strBuffer;
    g_textFormatter.m_outputSize = sizeof(g_strBuffer);
}

unsigned int MerchantRefusalHash(const char* source)
{
    unsigned int hash = 0;
    for (const unsigned char* p = reinterpret_cast<const unsigned char*>(source); *p != 0; ++p) {
        hash = hash * 33u + *p;
    }
    return hash;
}

struct MerchantRefusalFixture
{
    const char* name;
    const char* source;
};

const MerchantRefusalFixture kMerchantRefusals[] = {
    {"IndianNoHelp", "'Your people have shown no understanding of ours, only cruelty. Why should I help you?'"},
    {"IndianCruel", "'You may understand our ways, but you are no less cruel to us than your ignorant countrymen.'"},
    {"PirateHunter", "'You're a filthy pirate-hunter! Get out of here!'"},
    {"CaptainGrudge", "'Get out of here! The cap'n 'll have me neck if I'm caught helpin' you!'"},
    {"MerchantEnemy", "'I'll not sell a single biscuit to the enemies of my King. Be off with you!'"},
    {"MerchantVillain",
     "'Trade with villainous scum like you? Out of my shop before I call the guard, you black-hearted cutthroat!'"},
};

std::string ExpectedWrappedMerchantRefusal(const char* source)
{
    char saved[sizeof(g_strBuffer)];
    std::memcpy(saved, g_strBuffer, sizeof(saved));
    const std::size_t length = std::strlen(source);
    Require(length < sizeof(g_strBuffer), "merchant refusal fixture must fit the text buffer");
    std::memcpy(g_strBuffer, source, length + 1);
    WordWrap(48, 0);
    const std::string wrapped(g_strBuffer);
    std::memcpy(g_strBuffer, saved, sizeof(saved));
    return wrapped;
}

void TestRussianMerchantRefusalLiterals()
{
    InitializeMerchantRefusalFormatter();
    StringTable& catalogue = MerchantRefusalCatalogue();
    for (const MerchantRefusalFixture& fixture : kMerchantRefusals) {
        Require(Utf8Text::IsValid(fixture.source),
                "each production merchant refusal source must be valid UTF-8");
        Utf8Text translation;
        Require(!catalogue.LookupUtf8(MerchantRefusalHash(fixture.source), &translation),
                "the migration must preserve the current English-source fallback without adding translations");

        const bool utf8Published =
            TownMenuTestPublishMerchantRefusal(fixture.source, sizeof(g_strBuffer), false);
        Require(utf8Published,
                "Russian merchant refusals must use the production UTF-8 literal path");
        Require(std::string(g_strBuffer) == fixture.source,
                std::string("the exact English-source fallback changed for ") + fixture.name);
        Require(Utf8Text::IsValid(g_strBuffer),
                std::string("the published result is not valid UTF-8 for ") + fixture.name);
    }
}

void TestRussianMerchantRefusalFormattingFallback()
{
    InitializeMerchantRefusalFormatter();
    const char* source = kMerchantRefusals[2].source;
    std::strcpy(g_strBuffer, "old-buffer");
    const bool utf8Published = TownMenuTestPublishMerchantRefusal(source, sizeof(g_strBuffer), true);
    Require(!utf8Published, "forced UTF-8 formatting failure must take the legacy route");
    Require(std::string(g_strBuffer) == source,
            "a failed Russian UTF-8 attempt must replay the selected refusal through the legacy formatter");
}

void TestRussianMerchantRefusalBufferCopyFallback()
{
    InitializeMerchantRefusalFormatter();
    const char* source = kMerchantRefusals[5].source;
    std::strcpy(g_strBuffer, "old-buffer");
    const bool utf8Published = TownMenuTestPublishMerchantRefusal(source, 1, false);
    Require(!utf8Published, "a deliberately undersized destination must reject UTF-8 publication");
    Require(std::string(g_strBuffer) == source,
            "a UTF-8 buffer-copy failure must replay the complete selected refusal through the legacy formatter");
}

void TestNonRussianMerchantRefusalLegacyPath()
{
    InitializeMerchantRefusalFormatter();
    g_textFormatter.m_language = LANGUAGE_ENGLISH_US;
    const char* source = kMerchantRefusals[4].source;
    const bool utf8Published = TownMenuTestPublishMerchantRefusal(source, sizeof(g_strBuffer), false);
    Require(!utf8Published, "non-Russian merchant refusal must not use the UTF-8 literal path");
    Require(std::string(g_strBuffer) == source,
            "non-Russian merchant refusal must retain the legacy source text");
}

void TestRussianMerchantRefusalPirateDayLegacyPath()
{
    InitializeMerchantRefusalFormatter();
    const char* source = kMerchantRefusals[5].source;
    g_bTalkLikeAPirateDay = true;
    g_textFormatter.SetText(source);
    const std::string expectedLegacy(g_strBuffer);
    Require(expectedLegacy != source,
            "the Pirate-Day fixture must exercise a visible legacy OnTextFormatted substitution");

    g_strBuffer[0] = '\0';
    const bool utf8Published = TownMenuTestPublishMerchantRefusal(source, sizeof(g_strBuffer), false);
    Require(!utf8Published, "Pirate-Day mode must retain the legacy formatter path");
    Require(std::string(g_strBuffer) == expectedLegacy,
            "Pirate-Day substitutions must be identical to the legacy formatter result");
}

void TestRussianMerchantRefusalWrappedBoundary()
{
    InitializeMerchantRefusalFormatter();
    const char* source = kMerchantRefusals[5].source;
    const std::string expected = ExpectedWrappedMerchantRefusal(source);
    const bool utf8Published = TownMenuTestPublishMerchantRefusal(source, sizeof(g_strBuffer), false);
    Require(utf8Published, "the long Russian-locale refusal must be published through UTF-8");
    WordWrap(48, 0);
    Require(std::string(g_strBuffer) == expected,
            "the wrapped text reaching the unchanged VisitMerchant MessageBox boundary must match the full refusal");
    Require(Utf8Text::IsValid(g_strBuffer),
            "WordWrap must leave the published merchant refusal valid UTF-8");
    Require(std::string(g_strBuffer).find('\n') != std::string::npos,
            "the long refusal fixture must exercise the existing 48-column wrap");
}

void AddUtf8NationalityToken()
{
    TextVariable* variable = new TextVariable;
    variable->name = "NATIONALITY";
    variable->kind = TTK_LIST;
    variable->valuesAreUtf8 = true;
    for (const char* value : {"Испания", "Англия", "Франция", "Голландия", "Пираты", "Индейцы", "Иезуиты"}) {
        String item;
        item = value;
        TextVariable_AddValue(variable, &item);
    }
    g_textFormatter.m_variables.Add(variable);
}

void InitializeGenericNationalityFormatter(bool russianTokenValues)
{
    InitializeMerchantRefusalFormatter();
    g_textFormatter.ClearVariables();
    if (russianTokenValues) {
        AddUtf8NationalityToken();
    } else {
        AddToken("NATIONALITY", TTK_LIST,
                 {"Spanish", "English", "French", "Dutch", "Pirate", "Indian", "Jesuit"});
    }
    g_textFormatter.m_stringTable = nullptr;
    g_textFormatter.m_output = g_strBuffer;
    g_textFormatter.m_outputSize = sizeof(g_strBuffer);
}

void TestRussianMerchantNationalitySubstitution()
{
    InitializeGenericNationalityFormatter(true);
    g_player.allegiance = NAT_English;
    const bool utf8Published =
        TownMenuTestPublishMerchantNationalityRefusal(g_player.allegiance, sizeof(g_strBuffer), false);
    Require(utf8Published, "Russian generic NATIONALITY refusal must use typed UTF-8 formatting");
    Require(std::string(g_strBuffer) == "We do not trade with Англия heretics.\n",
            "typed NATIONALITY must expand the supplied player-allegiance list index");
    Require(Utf8Text::IsValid(g_strBuffer),
            "Russian generic NATIONALITY output must be valid UTF-8");
}

void TestRussianMerchantNationalityCatalogueLookup()
{
    InitializeGenericNationalityFormatter(false);
    StringTable translatedTable;
    translatedTable.m_isUtf8Catalogue = true;
    const std::string expandedKey = "We do not trade with English heretics.\n";
    unsigned int hash = 0;
    for (unsigned char byte : expandedKey) hash = hash * 33 + byte;
    Utf8Text translation;
    Require(Utf8Text::TryCreate("Перевод для Англии.\n", translation),
            "translated NATIONALITY fixture must be valid UTF-8");
    translatedTable.m_utf8Translations[hash] = translation.Bytes();
    g_textFormatter.m_stringTable = &translatedTable;

    const bool utf8Published =
        TownMenuTestPublishMerchantNationalityRefusal(NAT_English, sizeof(g_strBuffer), false);
    g_textFormatter.m_stringTable = nullptr;
    Require(utf8Published, "Russian generic NATIONALITY catalogue lookup must use typed UTF-8 formatting");
    Require(std::string(g_strBuffer) == "Перевод для Англии.\n",
            "catalogue lookup must use the sentence after NATIONALITY token expansion");
    Require(Utf8Text::IsValid(g_strBuffer),
            "translated generic NATIONALITY output must be valid UTF-8");
}

void TestRussianMerchantNationalityFormattingFallback()
{
    InitializeGenericNationalityFormatter(false);
    g_textFormatter.SetText("We do not trade with @NATIONALITY heretics.\n", NAT_French);
    const std::string expectedLegacy(g_strBuffer);
    g_strBuffer[0] = '\0';
    const bool utf8Published =
        TownMenuTestPublishMerchantNationalityRefusal(NAT_French, sizeof(g_strBuffer), true);
    Require(!utf8Published, "forced generic NATIONALITY UTF-8 failure must take the legacy route");
    Require(std::string(g_strBuffer) == expectedLegacy,
            "generic fallback must replay the exact SetText with the same allegiance token");
    Require(!expectedLegacy.empty(),
            "legacy NATIONALITY fixture must produce the original formatted message");
}

void TestMerchantNationalityPublicationFailure()
{
    InitializeGenericNationalityFormatter(false);
    g_textFormatter.SetText("We do not trade with @NATIONALITY heretics.\n", NAT_Indian);
    const std::string expectedLegacy(g_strBuffer);
    g_strBuffer[0] = '\0';
    const bool utf8Published =
        TownMenuTestPublishMerchantNationalityRefusal(NAT_Indian, 1, false);
    Require(!utf8Published, "an undersized generic NATIONALITY destination must reject UTF-8 publication");
    Require(std::string(g_strBuffer) == expectedLegacy,
            "generic UTF-8 publication failure must replay the full legacy SetText with the same allegiance");
}

void TestNonRussianMerchantNationalityLegacy()
{
    InitializeGenericNationalityFormatter(false);
    g_textFormatter.m_language = LANGUAGE_ENGLISH_US;
    const bool utf8Published =
        TownMenuTestPublishMerchantNationalityRefusal(NAT_Spanish, sizeof(g_strBuffer), false);
    Require(!utf8Published, "non-Russian generic NATIONALITY must remain legacy");
    Require(std::string(g_strBuffer) == "We do not trade with Spanish heretics.\n",
            "non-Russian generic fallback must preserve the legacy token and source");
}

void TestPirateDayMerchantNationalityLegacy()
{
    InitializeGenericNationalityFormatter(false);
    g_bTalkLikeAPirateDay = true;
    g_textFormatter.SetText("We do not trade with @NATIONALITY heretics.\n", NAT_English);
    const std::string expectedLegacy(g_strBuffer);
    g_strBuffer[0] = '\0';
    const bool utf8Published =
        TownMenuTestPublishMerchantNationalityRefusal(NAT_English, sizeof(g_strBuffer), false);
    Require(!utf8Published, "Pirate Day generic NATIONALITY must remain legacy");
    Require(std::string(g_strBuffer) == expectedLegacy,
            "Pirate Day generic NATIONALITY must preserve legacy OnTextFormatted behavior");
}


void TestNonRussianLegacyPath() {
    ResetWorld();
    g_textFormatter.m_language = LANGUAGE_ENGLISH_US;
    RunLeave();
    Require(FirstWaitCard().text.find("Talk to the Governor") != std::string::npos,
            "non-Russian language must use the legacy town formatter");
}

void TestAtSeaSideEffectsAndControlFlow() {
    ResetWorld();
    SetTown(CT_PirateHaven, NAT_Pirate);
    SetResidentPirate(1, SF_None);
    RunLeave();
    Require(g_ships[1].startingCity == 18, "GetCityNearShip result must be stored");
    Require((g_ships[1].flags & SF_ReturningHome) != 0, "return-home flag is missing");
    Require((FirstWaitCard().disabledOptions & (1 << TOWN_OPTION_TALK)) != 0,
            "at-sea Talk option must be disabled");
    Require(TownMenuVisitTest::StreamingInterval() == 10,
            "streaming interval must be restored on the normal exit");
}


void TestDivideLootProductionForcedRetirement(bool moraleFixEnabled)
{
    ResetWorld();
    g_difficulty = DIF_Apprentice;
    g_player.stock[GT_Gold] = 20000;
    g_player.crew = 10;
    g_player.morale = 40;
    g_player.bankedGold = 25;
    g_bReformedCrewHappiness = false;
    std::memset(g_fixEnabled, 0, sizeof(g_fixEnabled));
    g_fixEnabled[FIX_DivideLootMorale] = moraleFixEnabled;
    g_bQuitting = 0;
    g_bAudioDuringQuit = 0;
    TownMenuVisitTest::SetDivideLootAgeLevel(7);
    TownMenuVisitTest::SetDivideLootChoices({0, MBR_CANCELLED});

    // With the fix enabled, morale changes after the player accepts the offer.
    // With the legacy policy, it changes when the offer is shown. By the forced-retirement
    // outcome both policies must have applied the same single division.
    const int expectedMorale = (20000 / 10 / 4 + 40) / 2;
    const int expectedPlayerShare = 20000 * 5 / 100;
    const int originalBankedGold = g_player.bankedGold;
    const bool startedNewVoyage = DivideLoot();

    Require(!startedNewVoyage,
            "forced retirement must return false rather than starting another voyage");
    Require(TownMenuVisitTest::DivideLootMessages().size() == 2,
            "real DivideLoot must show the offer box and the career-choice box exactly once each");
    Require(TownMenuVisitTest::DivideLootAgeLevelCalls() == 1,
            "the real forced-retirement path must query age exactly once");
    Require(TownMenuVisitTest::DivideLootScenes() == std::vector<int>{PS_DIVIDE_PLUNDER_ASK, PS_DIVIDE_PLUNDER},
            "the real path must create the ask and career plunder scenes in source order");
    Require(TownMenuVisitTest::DivideLootBeginCalls() == 2 &&
                TownMenuVisitTest::DivideLootEndCalls() == 2,
            "both production plunder scenes must be closed exactly once");
    Require(TownMenuVisitTest::DivideLootRetirementCalls() == 1,
            "age-retired MBR_CANCELLED must be remapped into the forced-retirement path");
    Require(g_player.bankedGold == originalBankedGold + expectedPlayerShare,
            "forced retirement must bank the player's original share exactly once");
    Require(g_player.morale == expectedMorale,
            "the selected DivideLoot morale policy must apply exactly one division by the forced-retirement outcome");
    Require(g_bQuitting == 1 && g_bAudioDuringQuit == 1,
            "the real retirement path must preserve the original quit/audio state transition");
    Require(TownMenuVisitTest::DivideLootMonthlyCalls() == 0 &&
                TownMenuVisitTest::DivideLootSoundCalls() == 0 &&
                TownMenuVisitTest::DivideLootPassTimeCalls() == 0 &&
                TownMenuVisitTest::DivideLootResetPlayerCalls() == 0 &&
                TownMenuVisitTest::AllocationCalls() == 0,
            "forced retirement must not enter new-voyage time, monthly, sound, reset or allocation side effects");
    Require(g_pendingScreenFlash != 0.0f,
            "the real DivideLoot prompt must preserve the pending screen flash");
}


void TestDivideLootProductionNewVoyageRng()
{
    ResetWorld();
    g_difficulty = DIF_Apprentice;
    g_player.stock[GT_Gold] = 20000;
    g_player.stock[GT_Food] = 17;
    g_player.crew = 10;
    g_player.morale = 40;
    g_player.bankedGold = 25;
    g_bReformedCrewHappiness = false;
    std::memset(g_fixEnabled, 0, sizeof(g_fixEnabled));
    g_fixEnabled[FIX_DivideLootMorale] = true;
    g_bQuitting = 0;
    g_bAudioDuringQuit = 0;
    TownMenuVisitTest::SetDivideLootAgeLevel(1);
    TownMenuVisitTest::SetDivideLootChoices({0, 1}); // ShowMessageBox returns the public choice index.

    srand(0);
    int expectedMonths = 0;
    for (int month = 0; month < rand() % 6 + 6; ++month) ++expectedMonths;
    const int expectedNextRng = rand();
    srand(0);

    const int initialTicks = g_elapsedGameTicks;
    const int originalBankedGold = g_player.bankedGold;
    const int expectedPlayerShare = 20000 * 5 / 100;
    const bool startedNewVoyage = DivideLoot();
    const int actualNextRng = rand();

    Require(startedNewVoyage,
            "the production career choice must start the new-voyage path");
    Require(TownMenuVisitTest::DivideLootAgeLevelCalls() == 1,
            "new-voyage path must query age exactly once");
    Require(TownMenuVisitTest::DivideLootMessages().size() ==
                static_cast<std::size_t>(expectedMonths + 2),
            "production DivideLoot must show both decision boxes and one box per elapsed month");
    Require(TownMenuVisitTest::DivideLootMonthlyCalls() == expectedMonths &&
                TownMenuVisitTest::DivideLootSoundCalls() == expectedMonths,
            "each production month must call OnNewMonth and the ship-bell sound exactly once");
    Require(TownMenuVisitTest::DivideLootLastSoundScript() == S2D_Generic_ShipBell,
            "the monthly loop must retain the original generic ship-bell script");
    Require(TownMenuVisitTest::DivideLootPassTimeCalls() == 1 &&
                TownMenuVisitTest::DivideLootLastPassTime() == 1500,
            "new-voyage path must preserve its single 1500 ms PassTime call");
    Require(g_elapsedGameTicks == initialTicks + expectedMonths * TICKS_PER_MONTH,
            "each elapsed month must advance game ticks exactly once");
    Require(actualNextRng == expectedNextRng,
            "monthly RNG must preserve the original loop-condition calls, including the final post-loop draw");
    Require(TownMenuVisitTest::DivideLootScenes() ==
                std::vector<int>{PS_DIVIDE_PLUNDER_ASK, PS_DIVIDE_PLUNDER},
            "new-voyage path must create ask and career scenes in their original order");
    Require(TownMenuVisitTest::DivideLootBeginCalls() == 2 &&
                TownMenuVisitTest::DivideLootEndCalls() == 2,
            "both production plunder scenes must be closed exactly once");
    Require(g_player.bankedGold == originalBankedGold + expectedPlayerShare,
            "new-voyage path must bank the player's calculated share exactly once");
    Require(g_player.stock[GT_Gold] == 1800 && g_player.stock[GT_Food] == 1000,
            "new voyage must retain the original gold-per-share and new-voyage food calculations");
    Require(g_difficulty == DIF_Journeyman,
            "the selected Advance option must change Apprentice to Journeyman exactly once");
    Require(g_player.morale == (20000 / 10 / 4 + 40) / 2,
            "enabled FIX_DivideLootMorale must set morale once after accepting the offer");
    Require(TownMenuVisitTest::DivideLootResetPlayerCalls() == 1 &&
                TownMenuVisitTest::AllocationCalls() == 1 &&
                TownMenuVisitTest::CrewAtAllocation() == 10,
            "new-voyage path must reset the player and update crew/cargo allocation once");
    Require(TownMenuVisitTest::DivideLootPassTimeCalls() == 1 &&
                TownMenuVisitTest::DivideLootMonthlyCalls() == expectedMonths,
            "the time-passing and monthly side-effect counts must match the scripted path");
    Require((g_gameFlags & GF_PassingTime) == 0 && g_framesToSkip == 1,
            "new-voyage path must clear the passing-time flag and request one skipped frame");
    Require(g_talkedToInTavern == 0 && g_bQuitting == 0,
            "new voyage must retain tavern reset and avoid the retirement quit transition");
}

void TestDivideLootFormatterChains() {
    ResetWorld();
    const std::string shipName("\xC0\xEB\xFC\xE1\xE0\xF2\xF0\xEE\xF1", 9); // Альбатрос, CP1251
    SetName(g_playerShipNames[0], shipName.c_str(), NG_FEMALE, 0);

    bool utf8 = TownMenuTestPublishDivideLootOffer(0, 1, 2, 1, false);
    Require(utf8, "Russian DivideLoot offer must publish through typed UTF-8 formatting");
    std::string offer(g_strBuffer);
    Require(Utf8Text::IsValid(offer), "DivideLoot offer must be valid UTF-8");
    Require(offer.find("Альбатрос") != std::string::npos,
            "typed SHIPNAME must preserve the flagship's decoded UTF-8 name");
    Require(offer.find("1 \x01 as his share.") != std::string::npos,
            "TTK_NUMBER=1 and the original control byte must remain in the crew-share fragment");
    Require(offer.find("Искатель приключений") != std::string::npos,
            "DIFFICULTY list argument must use the original difficulty index");
    Require(offer.find("20 percent share") != std::string::npos,
            "SHARE must use the same linked difficulty index");

    const char* sharePhrases[] = {
        "paltry 42", "modest 42", "willingly takes 42",
        "gladly takes a pile of 42", "small fortune of 42"
    };
    for (int shareStep = 0; shareStep < 5; ++shareStep) {
        utf8 = TownMenuTestPublishDivideLootOffer(shareStep, 42, 2, 1234, false);
        Require(utf8, "each of the five crew-share descriptions must use the UTF-8 formatter");
        Require(std::string(g_strBuffer).find(sharePhrases[shareStep]) != std::string::npos,
                "the selected crew-share description changed");
    }

    // A translation of the first source fragment must be looked up independently of later appends.
    StringTable translatedTable;
    translatedTable.m_isUtf8Catalogue = true;
    const std::string introKey = "With great anticipation, the loot is divided among the crew. ";
    unsigned int introHash = 0;
    for (unsigned char byte : introKey) introHash = introHash * 33 + byte;
    translatedTable.m_utf8Translations[introHash] = "Экипаж делит добычу с нетерпением. ";
    g_textFormatter.m_stringTable = &translatedTable;
    utf8 = TownMenuTestPublishDivideLootOffer(0, 42, 2, 1234, false);
    g_textFormatter.m_stringTable = nullptr;
    Require(utf8, "a translated DivideLoot source fragment must publish successfully");
    Require(std::string(g_strBuffer).find("Экипаж делит добычу с нетерпением. ") == 0,
            "the initial SetText fragment must perform its own catalogue lookup");
    Require(std::string(g_strBuffer).find("paltry 42") != std::string::npos,
            "a translated SetText fragment must not suppress later AppendText fragments");

    // A failure after staging starts must replay the entire original offer chain.
    g_textFormatter.SetText("With great anticipation, the loot is divided among the crew. ");
    g_textFormatter.AppendText("Each man angrily takes a paltry @NUM \x01 as his share. ", 1);
    g_textFormatter.AppendText("You'll be able to keep your flagship @SHIPNAME. ", g_playerShipNames[0]);
    g_textFormatter.AppendText("As @DIFFICULTY captain, your @SHARE percent share of the loot comes to @NUM \x01.\n",
                                2, 2, 1);
    g_textFormatter.AppendText(" OK, sounds good.\n Never mind, we'll divide later.\n");
    const std::string expectedLegacyOffer(g_strBuffer);
    g_strBuffer[0] = '\0';
    utf8 = TownMenuTestPublishDivideLootOffer(0, 1, 2, 1, true);
    Require(!utf8, "forced DivideLoot offer formatting failure must select the legacy path");
    Require(std::string(g_strBuffer) == expectedLegacyOffer,
            "offer failure must replay all five original SetText/AppendText operations");

    // Fail on the fourth fragment, after intro, share and flagship have already
    // been staged. The fallback must rebuild the complete original chain.
    g_strBuffer[0] = '\0';
    utf8 = TownMenuTestPublishDivideLootOffer(0, 1, 2, 1, false, 4);
    Require(!utf8, "a late offer-fragment failure must reject partial UTF-8 staging");
    Require(std::string(g_strBuffer) == expectedLegacyOffer,
            "late offer failure must replay the complete legacy chain without a partial prefix");

    utf8 = TownMenuTestPublishDivideLootCareer(0, 2, 7, 0, false, false);
    Require(utf8, "Russian career advance message must use typed UTF-8 formatting");
    const std::string advance(g_strBuffer);
    Require(Utf8Text::IsValid(advance), "career advance message must be valid UTF-8");
    Require(advance.find("отличное") != std::string::npos,
            "HEALTH must use the saved age index");
    Require(advance.find("Разбойник") != std::string::npos,
            "advance option must use the next difficulty index");

    utf8 = TownMenuTestPublishDivideLootCareer(0, 3, 7, 1, false, false);
    Require(utf8, "Russian career revert message must use typed UTF-8 formatting");
    const std::string revert(g_strBuffer);
    Require(revert.find("Искатель приключений") != std::string::npos,
            "revert option must use the previous difficulty index");

    utf8 = TownMenuTestPublishDivideLootCareer(3, 2, 7, 2, false, false);
    Require(utf8, "the two-choice career branch must use typed UTF-8 formatting");
    const std::string twoChoices(g_strBuffer);
    Require(twoChoices.find("Continue as Искатель приключений") != std::string::npos
            && twoChoices.find("Retire from pirating.") != std::string::npos
            && twoChoices.find("Advance to") == std::string::npos
            && twoChoices.find("Revert to") == std::string::npos,
            "the two-choice career branch must not acquire a third option");
    Require(twoChoices.find("удовлетворительное") != std::string::npos,
            "the alternate health sentence must retain the higher-age text");

    // A career-chain failure must replay every original fragment, not only the failed append.
    g_textFormatter.SetText("Your health is @HEALTH and as the months pass you quickly become bored with life on land. ", 0);
    g_textFormatter.AppendText("And so your flagship is refit and a bold crew assembled as you prepare to set sail for further adventures!\n");
    g_textFormatter.AppendText(" Continue as @DIFFICULTY captain.\n", 2);
    g_textFormatter.AppendText(" Advance to @DIFFICULTY captain.\n", 3);
    g_textFormatter.AppendText(" Retire from pirating.\n");
    const std::string expectedLegacyCareer(g_strBuffer);
    g_strBuffer[0] = '\0';
    utf8 = TownMenuTestPublishDivideLootCareer(0, 2, 7, 0, false, true);
    Require(!utf8, "forced career UTF-8 failure must use the legacy chain");
    Require(std::string(g_strBuffer) == expectedLegacyCareer,
            "career fallback must replay the complete original SetText/AppendText chain");

    // Fail after health and refit have been staged, part-way through the career
    // choices. The legacy replay must replace, not append to, that partial text.
    g_strBuffer[0] = '\0';
    utf8 = TownMenuTestPublishDivideLootCareer(0, 2, 7, 0, false, false, 3);
    Require(!utf8, "a mid-career fragment failure must reject partial UTF-8 staging");
    Require(std::string(g_strBuffer) == expectedLegacyCareer,
            "mid-career failure must replay the complete legacy chain without duplicated staged text");

    utf8 = TownMenuTestPublishDivideLootCareer(0, 2, 7, 2, true, false);
    Require(utf8, "forced-retirement message must use typed UTF-8 formatting");
    const std::string retirement(g_strBuffer);
    Require(retirement == "Time and the ravages of the sea have taken their toll on your health. "
                          "After 7 years of action and adventure, it is finally time to retire.\n",
            "retirement SetText must replace the preceding career message before appending years");

    // The month token and year remain one independently formatted SetText operation.
    utf8 = TownMenuTestPublishDivideLootMonth(0, 1620, false);
    Require(utf8, "Russian month message must use typed UTF-8 formatting");
    Require(std::string(g_strBuffer) == "Январь 1620\n",
            "MONTH list index and NUM year must be expanded in their original order");

    utf8 = TownMenuTestPublishDivideLootRetirement(false);
    Require(utf8, "Russian retirement confirmation must use typed UTF-8 formatting");
    Require(std::string(g_strBuffer) ==
                "Are you sure you want to retire and end your career?\n No, adventure awaits.\n Yes, it is time.\n",
            "retirement confirmation text and line order must remain unchanged");

    // A publication guard failure must still replay the legacy SetText operation.
    const int savedOutputSize = g_textFormatter.m_outputSize;
    g_textFormatter.m_outputSize = 1;
    utf8 = TownMenuTestPublishDivideLootMonth(0, 1620, false);
    Require(!utf8, "undersized formatter output mirror must reject UTF-8 publication");
    Require(g_strBuffer[0] == '\0',
            "publication failure must preserve the legacy formatter's one-byte output-capacity behavior");
    g_textFormatter.m_outputSize = savedOutputSize;

    g_bTalkLikeAPirateDay = true;
    utf8 = TownMenuTestPublishDivideLootMonth(0, 1620, false);
    Require(!utf8, "Pirate Day must keep DivideLoot on the legacy formatter");
    Require(std::string(g_strBuffer) == "Январь 1620\n",
            "Pirate Day month fallback must preserve the legacy token output");
    g_bTalkLikeAPirateDay = false;

    g_textFormatter.m_language = LANGUAGE_ENGLISH_US;
    utf8 = TownMenuTestPublishDivideLootMonth(0, 1620, false);
    Require(!utf8, "non-Russian DivideLoot messages must remain on the legacy formatter");
    Require(std::string(g_strBuffer) == "Январь 1620\n",
            "non-Russian month message must retain the fixture token bytes through the legacy formatter");
    g_textFormatter.m_language = LANGUAGE_RUSSIAN;
}

} // namespace

int main(int argc, char** argv) {
    int result = 0;
    try {
        InitializeFormatter();
        const std::string name = argc > 1 ? argv[1] : "town_types";
        if (name == "town_types") TestTownTypes();
        else if (name == "wealth_variants") TestWealthVariants();
        else if (name == "pirate_haven") TestPirateHavenBranches();
        else if (name == "choice_remapping") TestChoiceRemapping();
        else if (name == "divide_masks") TestDivideThresholdsAndDisabledMasks();
        else if (name == "leave_text") TestLeaveText();
        else if (name == "recruit_notification") TestRecruitNotification();
        else if (name == "governor_notification") TestGovernorNotification();
        else if (name == "merchant_notification") TestMerchantNotification();
        else if (name == "mutiny_singular") TestMutinyNotification(true);
        else if (name == "mutiny_multiple") TestMutinyNotification(false);
        else if (name == "notification_failure_fallback") TestNotificationFailureFallsBack();
        else if (name == "real_russian_catalogue") TestRealRussianCatalogueTownDescription();
        else if (name == "non_russian_legacy_path") TestNonRussianLegacyPath();
        
        else if (name == "merchant_refusal_russian_literals") {
            TestRussianMerchantRefusalLiterals();
            TestRussianMerchantNationalitySubstitution();
            TestRussianMerchantNationalityCatalogueLookup();
        }
        else if (name == "merchant_refusal_utf8_failure") {
            TestRussianMerchantRefusalFormattingFallback();
            TestRussianMerchantNationalityFormattingFallback();
        }
        else if (name == "merchant_refusal_copy_failure") {
            TestRussianMerchantRefusalBufferCopyFallback();
            TestMerchantNationalityPublicationFailure();
        }
        else if (name == "merchant_refusal_non_russian") {
            TestNonRussianMerchantRefusalLegacyPath();
            TestNonRussianMerchantNationalityLegacy();
        }
        else if (name == "merchant_refusal_pirate_day") {
            TestRussianMerchantRefusalPirateDayLegacyPath();
            TestPirateDayMerchantNationalityLegacy();
        }
        else if (name == "merchant_refusal_wrapped_boundary") TestRussianMerchantRefusalWrappedBoundary();
        else if (name == "at_sea_side_effects") { TestAtSeaSideEffectsAndControlFlow(); TestDivideLootFormatterChains(); }
        else if (name == "divide_loot_production_morale_fix_enabled") TestDivideLootProductionForcedRetirement(true);
        else if (name == "divide_loot_production_morale_fix_disabled") TestDivideLootProductionForcedRetirement(false);
        else if (name == "divide_loot_production_new_voyage_rng") TestDivideLootProductionNewVoyageRng();
        else throw std::runtime_error("unknown VisitTown test scenario");

        std::cout << "VisitTown scenario passed: " << name << '\n';
    } catch (const std::exception& error) {
        std::cerr << "VisitTown test failure: " << error.what() << '\n';
        result = 1;
    }
    DestroyMerchantRefusalCatalogue();
    return result;
}
