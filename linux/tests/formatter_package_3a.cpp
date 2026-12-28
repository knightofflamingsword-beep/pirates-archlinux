#include "formatter_package_3a_test_support.h"
#include "utf8_name_lifecycle_support.h"

#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

#include "core/StringTable.h"
#include "core/TextWrap.h"
#include "core/Utf8FormatName.h"
#include "core/Utf8Text.h"
#include "game/GameGlobals.h"
#include "game/CrewAllocation.h"
#include "core/FormatterPackage3ATestHooks.h"
#include "input/Input.h"
#include "render/HudDraw.h"
#include "town/TradeScreen.h"

struct Package3AHudTextCall {
    std::string text;
    int x;
    int y;
    int size;
    unsigned int colour;
    int alignment;
    int arg1;
    int arg2;
};
const std::vector<Package3AHudTextCall>& Package3AHudTextCalls();
#include "town/Shipwright.h"

namespace {
void Require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

void DisableFormatterToken(const char* token) {
    for (unsigned int i = 0; i < g_textFormatter.m_variables.GetSize(); ++i) {
        TextVariable* variable = g_textFormatter.m_variables.GetAt(i);
        if (_stricmp(variable->name.m_chars, token) == 0) {
            const std::string brokenName = std::string("BROKEN_") + token;
            variable->name = brokenName.c_str();
            return;
        }
    }
    throw std::runtime_error(std::string("formatter token not found: ") + token);
}

const Package3AEvent* FindFirstSource(const char* source) {
    for (const Package3AEvent& event : Package3AEvents()) {
        if (event.formatted && event.source == source) return &event;
    }
    return NULL;
}

const Package3AEvent* FindContaining(const char* fragment) {
    for (const Package3AEvent& event : Package3AEvents()) {
        if (event.formatted && event.source.find(fragment) != std::string::npos) return &event;
    }
    return NULL;
}

int CountSource(const char* source) {
    int count = 0;
    for (const Package3AEvent& event : Package3AEvents()) {
        if (event.formatted && event.source == source) ++count;
    }
    return count;
}

void RequireUtf8Events() {
    for (const Package3AEvent& event : Package3AEvents()) {
        Require(event.formatted, ("consumer produced no fallback text: " + event.source).c_str());
        if (event.utf8Formatted) {
            Utf8Text text;
            Require(Utf8Text::TryCreate(event.text, text), "UTF-8 formatter emitted invalid UTF-8");
        }
    }
}

void Setup() {
    Package3AReset();
    Package3AResetGameState();
    Package3AInitializeFormatter();
    Package3ASetPlayerNames();
}

void FillMerchant(int* stock, int* prices) {
    memset(stock, 0, sizeof(int) * GOOD_TYPE_COUNT);
    memset(prices, 0, sizeof(int) * GOOD_TYPE_COUNT);
    stock[GT_Gold] = 30000;
    prices[GT_Gold] = 1; // Non-zero identifies the merchant path.
    for (int good = GT_Food; good <= GT_Cannons; ++good) {
        stock[good] = 10 + good;
        prices[good] = 5 + good * 3;
        g_player.stock[good] = 6 + good;
    }
    g_player.stock[GT_Gold] = 100000;
}

void TradeDrawMerchant() {
    Setup();
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    FillMerchant(stock, prices);
    TradeScreen screen(false, 0, TM_Merchant, stock, prices, TRADE_NO_PRIZE);
    screen.Draw();

    Require(Package3AHas("Sell All!"), "T7 Sell All literal was not executed");
    Require(Package3AHas("@PCNAME"), "T8 player-name bridge was not executed");
    Require(Package3AHas("@TRADER"), "T9 trader token was not executed");
    Require(CountSource("@ITEM") == GOOD_TYPE_COUNT, "T14 must format every goods row, including gold");
    Require(Package3AHas("(@NUM months)"), "T12 month count was not formatted");
    Require(Package3AHas("Space in hold: @NUM tons"), "T15 hold-space text was not formatted");
    Require(Package3AHas("Total stock: @NUM tons"), "T16 merchant stock total was not formatted");

    const Package3AEvent* trader = FindContaining("@TRADER");
    Require(trader != NULL && trader->text.find("Торговец") != std::string::npos,
            "T9 TM_Merchant must map to the first trader entry");
    const Package3AEvent* name = Package3AFindLast("@PCNAME");
    Require(name != NULL && name->text.find("Иван") != std::string::npos,
            "T8 must decode the CP1251 player name through the UTF-8 name bridge");
    const Package3AEvent* firstItem = NULL;
    for (const Package3AEvent& event : Package3AEvents()) {
        if (event.formatted && event.source == "@ITEM") {
            firstItem = &event;
            break;
        }
    }
    Require(firstItem != NULL && firstItem->text == "Золото",
            "T14 must format the gold item even though the row does not draw its item label");
    Require(CountSource("@NUM gold") == 8,
            "T10/T11 gold variants and all six T13 price values must use Number arguments");
    Require(CountSource("@NUM guns") == 2,
            "T10/T11 cannon variants must each use the Number argument");
    Require(CountSource("@NUM tons") == 10,
            "T10/T11 tonnage variants must each use the Number argument");
    RequireUtf8Events();
}

void TradeDrawLoot() {
    Setup();
    int stock[GOOD_TYPE_COUNT] = {};
    int prices[GOOD_TYPE_COUNT] = {};
    stock[GT_Gold] = 1450;
    for (int good = GT_Food; good <= GT_Cannons; ++good) stock[good] = 2 + good;
    prices[GT_Gold] = 0; // Loot mode is determined by the zero gold price.
    TradeScreen screen(false, 0, TM_Loot, stock, prices, TRADE_NO_PRIZE);
    screen.Draw();

    Require(Package3AHas("Take All!"), "T6 Take All literal was not executed");
    Require(Package3AHas("@TRADER"), "T9 loot trader token was not executed");
    Require(Package3AHas("@NUM gold pieces plundered!"), "T17 plundered-gold text was not formatted");
    Require(Package3AHas("Total cargo: @NUM tons"), "T16 loot cargo total was not formatted");
    const Package3AEvent* trader = FindContaining("@TRADER");
    Require(trader != NULL && trader->text.find("Добыча!") != std::string::npos,
            "T9 TM_Loot must map to the second trader entry");
    RequireUtf8Events();
}

void TradeTooltips() {
    Setup();
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    FillMerchant(stock, prices);
    Package3ASetInput({VK_ESCAPE});
    {
        TradeScreen screen(false, 0, TM_Merchant, stock, prices, TRADE_NO_PRIZE);
        screen.m_listener->m_activeButton = TRADE_BUTTON_BUY + (GT_Food - GT_Food);
        screen.Run();
        Require(Package3AHas("Buy @ITEM for @NUM gold"), "T1 buy tooltip was not executed");
        const Package3AEvent* tip = Package3AFindLast("Buy @ITEM for @NUM gold");
        Require(tip != NULL && tip->text == "Купить «Провизия» за 8 золотых",
                "T1 must keep the Food ListIndex and the Number price in order");
    }

    Setup();
    FillMerchant(stock, prices);
    prices[GT_Food] = 0;
    Package3ASetInput({VK_ESCAPE});
    {
        TradeScreen screen(false, 0, TM_Loot, stock, prices, TRADE_NO_PRIZE);
        screen.m_listener->m_activeButton = TRADE_BUTTON_BUY + (GT_Food - GT_Food);
        screen.Run();
        Require(Package3AHas("Take @ITEM"), "T3 take tooltip was not executed");
        const Package3AEvent* tip = Package3AFindLast("Take @ITEM");
        Require(tip != NULL && tip->text == "Взять «Провизия»",
                "T3 must pass the Food ListIndex without a price argument");
    }

    Setup();
    FillMerchant(stock, prices);
    Package3ASetInput({VK_ESCAPE});
    {
        TradeScreen screen(false, 0, TM_Merchant, stock, prices, TRADE_NO_PRIZE);
        screen.m_listener->m_activeButton = TRADE_BUTTON_SELL + (GT_Food - GT_Food);
        screen.Run();
        Require(Package3AHas("Sell @ITEM for @NUM gold"), "T2 sell tooltip was not executed");
        const Package3AEvent* tip = Package3AFindLast("Sell @ITEM for @NUM gold");
        Require(tip != NULL && tip->text == "Продать «Провизия» за 8 золотых",
                "T2 must keep the Food ListIndex before the Number price");
    }

    Setup();
    FillMerchant(stock, prices);
    prices[GT_Food] = 0;
    Package3ASetInput({VK_ESCAPE});
    {
        TradeScreen screen(false, 0, TM_Loot, stock, prices, TRADE_NO_PRIZE);
        screen.m_listener->m_activeButton = TRADE_BUTTON_SELL + (GT_Food - GT_Food);
        screen.Run();
        Require(Package3AHas("Drop @ITEM"), "T4 drop tooltip was not executed");
        const Package3AEvent* tip = Package3AFindLast("Drop @ITEM");
        Require(tip != NULL && tip->text == "Сбросить «Провизия»",
                "T4 must pass the Food ListIndex without a price argument");
    }

    Setup();
    FillMerchant(stock, prices);
    g_package3ATestHitRegion = TR_SellAll;
    Package3ASetInput({VK_ESCAPE});
    {
        TradeScreen screen(false, 0, TM_Merchant, stock, prices, TRADE_NO_PRIZE);
        const int expectedValue = screen.GetSellAllValue();
        screen.Run();
        Require(Package3AHas("Sell all cargo for @NUM gold"), "T5 sell-all tooltip was not executed");
        const Package3AEvent* tip = Package3AFindLast("Sell all cargo for @NUM gold");
        const std::string expectedText =
            "Продать весь груз за " + std::to_string(expectedValue) + " золотых";
        Require(tip != NULL && tip->text == expectedText,
                "T5 must pass the computed sell-all value as a Number");
    }
    RequireUtf8Events();
}

void PrepareShipwright(int gold, short upgrades, int food = 0) {
    Package3AResetGameState();
    Package3ASetPlayerNames();
    g_player.nShips = 2;
    g_ships[0].type = ST_Sloop;
    g_ships[1].type = ST_Sloop;
    g_shipTypes[ST_Sloop].size = 50;
    g_shipTypes[ST_Sloop].maxCargo = 200;
    g_shipTypes[ST_Sloop].maxCrew = 80;
    g_shipTypes[ST_Sloop].maxCannons = 20;
    g_ships[0].sailDamage = 25;
    g_ships[0].hullDamage = 35;
    g_ships[0].upgrades = upgrades;
    g_ships[0].nameIndex = 0;
    g_player.stock[GT_Gold] = gold;
    g_player.crew = 20;
    g_player.stock[GT_Food] = food;
    g_cityStats[0].nation = NAT_English;
    g_cityStats[0].type = CT_EnglishCity;
    g_package3ATestShipIndex = 0;
}

void ShipwrightRun(int upgrade, int gold, short ownedUpgrades, int food = 0) {
    PrepareShipwright(gold, ownedUpgrades, food);
    Package3ASetInput({VK_ESCAPE});
    Shipwright screen(upgrade, 0);
    screen.m_listener->m_activeButton = SHIPWRIGHT_BUTTON_SHIP;
    screen.Run();
}

void ShipwrightStandard() {
    Setup();
    ShipwrightRun(0, 100000, (short)(1 << 2), 250);
    Require(Package3AHas("@SHIPTYPE (@NUM tons)"), "S1 ship type/tonnage was not formatted");
    Require(Package3AHas("'@SHIPNAME'"), "S2 ship name was not formatted");
    Require(Package3AHas("You will need to dispose of @NUM tons of cargo if you sell this ship.\n"),
            "S3 cargo-disposal text was not formatted");
    Require(Package3AHas("Sail Damage: @NUM%"), "S4 sail damage was not formatted");
    Require(Package3AHas("Hull Damage: @NUM%"), "S5 hull damage was not formatted");
    Require(Package3AHas("S7"), "S7 offered upgrade was not formatted");
    Require(Package3AHas("Gold: @NUM"), "S9 gold amount was not formatted");
    Require(Package3AHas("Space in hold: @NUM tons"), "S10 hold-space text was not formatted");
    Require(Package3AHas("@UPGRADE"), "S11 owned upgrade list was not formatted");
    Require(Package3AHas("Repair\n@NUM gold"), "S12 repair button was not formatted");
    Require(Package3AHas("Sell\n@NUM gold"), "S13 sale button was not formatted");
    Require(Package3AHas("Upgrade: @UPGRADE\n@NUM gold"), "S14 upgrade button was not formatted");
    Require(Package3AHas("Ship #@NUM"), "S15 ship-number text was not formatted");
    const Package3AEvent* name = Package3AFindLast("'@SHIPNAME'");
    Require(name != NULL && name->text.find("Альбатрос") != std::string::npos,
            "S2 must decode the CP1251 ship name");
    const Package3AEvent* shipType = Package3AFindLast("@SHIPTYPE (@NUM tons)");
    const bool isSloop = shipType != NULL &&
                         (shipType->text.find("Шлюп") != std::string::npos ||
                          shipType->text.find("шлюп") != std::string::npos);
    Require(isSloop && shipType->text.find("200") != std::string::npos,
            "S1 must use the real SHIPTYPE ListIndex and the numeric tonnage argument");
    const Package3AEvent* upgradeName = FindFirstSource("@UPGRADE");
    Require(upgradeName != NULL && upgradeName->text == "Тройные гамаки",
            "S11 must map the owned-upgrade ListIndex to its real Russian catalogue value");
    const Package3AEvent* upgradeButton = Package3AFindLast("Upgrade: @UPGRADE\n@NUM gold");
    Require(upgradeButton != NULL &&
                upgradeButton->text.find("Upgrade: Медная обшивка\n") == 0,
            "S14 must select the offered upgrade at the supplied ListIndex");
    RequireUtf8Events();
}

void ShipwrightOwnedUpgrade() {
    Setup();
    ShipwrightRun(0, 100000, (short)(1 << 0));
    const char* source = "The shipwright can upgrade your ships with @UPGRADE (@UPGRADED).";
    Require(Package3AHas(source), "S6 owned-upgrade text was not formatted");
    const Package3AEvent* owned = Package3AFindLast(source);
    Require(owned != NULL &&
                owned->text.find("Медная обшивка (быстрее поворачивать)") != std::string::npos,
            "S6 must preserve the separate UPGRADE and linked UPGRADED ListIndex values");
    Require(Package3AFindLast("S7") == NULL, "owned upgrade must not take the offered-upgrade path");
    RequireUtf8Events();
}

void ShipwrightUnaffordableCost() {
    Setup();
    PrepareShipwright(0, 0);
    const int expectedCost = GetShipUpgradeCost(0, 0);
    Package3ASetInput({VK_ESCAPE});
    Shipwright screen(0, 0);
    screen.m_listener->m_activeButton = SHIPWRIGHT_BUTTON_SHIP;
    screen.Run();

    const Package3AEvent* first = Package3AFindLast("S7");
    const Package3AEvent* cost = Package3AFindLast("S8");
    const Package3AEvent* combined = Package3AFindLast("S7+S8");
    Require(first != NULL && first->formatted, "S7 offer prefix must format");
    Require(cost != NULL && cost->formatted, "S8 cost fragment must append for an unaffordable upgrade");
    Require(combined != NULL && combined->formatted, "S7+S8 message must publish after both fragments succeed");
    const std::size_t upgradeName = combined->text.find("Медная обшивка");
    const std::size_t upgradedEffect = combined->text.find("быстрее поворачивать");
    const std::size_t costValue = combined->text.rfind(std::to_string(expectedCost));
    Require(upgradeName != std::string::npos && upgradedEffect != std::string::npos &&
                costValue != std::string::npos,
            "S7 and S8 must both preserve their selected values");
    Require(upgradeName < upgradedEffect && upgradedEffect < costValue,
            "S7 offer fragment must precede the S8 cost fragment");
    RequireUtf8Events();
}

void ShipwrightUnaffordableAtomic() {
    Setup();
    PrepareShipwright(0, 0);
    std::string longName;
    for (int i = 0; i < 1010; ++i) longName += "Я";
    // Keep both token values valid UTF-8 and make S7 fit, but force S8's append over 4095 bytes.
    auto setLongList = [&](const char* name) {
        TextVariable* variable = NULL;
        for (unsigned int i = 0; i < g_textFormatter.m_variables.GetSize(); ++i) {
            if (_stricmp(g_textFormatter.m_variables.GetAt(i)->name.m_chars, name) == 0) {
                variable = g_textFormatter.m_variables.GetAt(i);
                break;
            }
        }
        Require(variable != NULL && variable->values != NULL && variable->values->GetSize() >= 1,
                "upgrade fixture variable missing");
        for (unsigned int i = 0; i < variable->values->GetSize(); ++i) {
            variable->values->SetAt(i, String(longName.c_str()));
        }
        variable->valuesAreUtf8 = true;
    };
    setLongList("UPGRADE");
    setLongList("UPGRADED");

    const int expectedCost = GetShipUpgradeCost(0, 0);
    Package3ASetInput({VK_ESCAPE});
    Shipwright screen(0, 0);
    screen.m_listener->m_activeButton = SHIPWRIGHT_BUTTON_SHIP;
    screen.Run();

    const Package3AEvent* first = Package3AFindLast("S7");
    const Package3AEvent* cost = Package3AFindLast("S8");
    const Package3AEvent* combined = Package3AFindLast("S7+S8");
    Require(first != NULL && first->formatted && !first->utf8Formatted,
            "S7 must be replayed through the legacy formatter after the UTF-8 chain fails");
    Require(cost != NULL && cost->formatted && !cost->utf8Formatted,
            "S8 failure must trigger a legacy replay of the entire chain");
    Require(combined != NULL && combined->formatted && !combined->utf8Formatted,
            "S7+S8 must publish the complete legacy fallback, never a partial UTF-8 prefix");
    Require(combined->text.find("The shipwright offers to upgrade your ship with ") == 0,
            "legacy rollback must restore the complete S7 prefix");
    Require(combined->text.find("Unfortunately, you need " + std::to_string(expectedCost) + " gold.") !=
                std::string::npos,
            "legacy rollback must append the complete S8 cost fragment");
    Require(combined->text.find("@UPGRADE") == std::string::npos &&
                combined->text.find("@UPGRADED") == std::string::npos,
            "legacy rollback must expand both selected upgrade ListIndex arguments");
}

void ShipwrightSaleConfirmation(bool cargo, bool crew, const char* expectedSource) {
    Setup();
    PrepareShipwright(100000, 0);
    g_shipTypes[ST_Sloop].maxCargo = 100;
    g_shipTypes[ST_Sloop].maxCrew = 60;
    if (cargo) g_player.stock[GT_Food] = 180;
    if (crew) g_player.crew = 120;
    Package3ASetInput({INPUT_KEY_REGION + SA_Sell, VK_ESCAPE});
    Shipwright screen(SHIPWRIGHT_NO_UPGRADE, 0);
    screen.m_listener->m_activeButton = SHIPWRIGHT_BUTTON_SHIP;
    screen.Run();
    Require(Package3AHas(expectedSource), "expected sale confirmation variant was not formatted");
    RequireUtf8Events();
}

void ShipwrightNumericLegacyFallback() {
    Setup();
    PrepareShipwright(100000, 0);
    DisableFormatterToken("NUM");
    Package3ASetInput({VK_ESCAPE});
    Shipwright screen(0, 0);
    screen.m_listener->m_activeButton = SHIPWRIGHT_BUTTON_SHIP;
    screen.Run();

    for (const char* source : {"Repair\n@NUM gold", "Sell\n@NUM gold", "Upgrade: @UPGRADE\n@NUM gold"}) {
        const Package3AEvent* event = Package3AFindLast(source);
        Require(event != NULL && event->formatted && !event->utf8Formatted,
                "failed UTF-8 button formatting must publish a legacy fallback");
    }

    bool repair = false, sell = false, upgrade = false;
    for (int i = 0; i < g_clickRegionCount; ++i) {
        repair |= g_clickRegionIds[i] == SA_Repair;
        sell |= g_clickRegionIds[i] == SA_Sell;
        upgrade |= g_clickRegionIds[i] == SA_Upgrade;
    }
    Require(repair && sell && upgrade,
            "legacy fallback must not suppress Repair/Sell/Upgrade click regions");
}

void ShipwrightSaleLegacyFallback() {
    Setup();
    PrepareShipwright(100000, 0);
    g_shipTypes[ST_Sloop].maxCargo = 100;
    g_shipTypes[ST_Sloop].maxCrew = 60;
    g_player.stock[GT_Food] = 180;
    DisableFormatterToken("NUM");
    const int messageBoxesBefore = g_package3ATestMessageBoxCount;
    const char* source =
        "Are you sure you want to sell this ship and dump @NUM tons of cargo?\n "
        "'Yes, I'm sure.'\n 'On second thought, no.'\n";
    Package3ASetInput({INPUT_KEY_REGION + SA_Sell, VK_ESCAPE});
    Shipwright screen(SHIPWRIGHT_NO_UPGRADE, 0);
    screen.m_listener->m_activeButton = SHIPWRIGHT_BUTTON_SHIP;
    screen.Run();

    const Package3AEvent* confirmation = Package3AFindLast(source);
    Require(confirmation != NULL && confirmation->formatted && !confirmation->utf8Formatted,
            "failed UTF-8 sale confirmation must publish the legacy fallback");
    Require(g_package3ATestMessageBoxCount == messageBoxesBefore + 1,
            "legacy fallback must still open the sale confirmation dialog");
    Require(g_player.nShips == 2,
            "the headless No response must leave the ship in the fleet");
}

void NameMetadata() {
    Setup();
    NameRecord record;
    LifecycleTest::SetRecord(record, std::string("\xCC\xE0\xF0\xE8\xFF", 5), NG_FEMALE, 1);
    const auto name = Utf8FormatName::TryCreate(record);
    Require(name.has_value(), "NameRecord bridge rejected a valid CP1251 female plural name");
    TextVariable* genericTest = new TextVariable;
    genericTest->kind = TTK_GENERIC;
    genericTest->name = "GENERIC_TEST";
    g_textFormatter.m_variables.Add(genericTest);
    Package3AAddNameMetadataTranslation(NG_FEMALE, 1, "Metadata: @GENERIC_TEST__FEMALE_PLURAL0");
    Utf8Text output;
    Require(g_textFormatter.FormatUtf8("@GENERIC_TEST", {*name}, &output),
            "typed name token failed to format");
    Require(output.Bytes().find("Metadata: Мария") != std::string::npos,
            "name bridge did not preserve the female/plural metadata used by catalogue lookup");
}

void Utf8WrapTruncate() {
    Setup();
    std::string text;
    for (int i = 0; i < 12; ++i) text += "Торговый корабль перевозит товары и припасы. ";
    strcpy(g_strBuffer, text.c_str());
    const int lines = WordWrap(28, 0);
    Require(lines > 1, "WordWrap did not wrap the multibyte UTF-8 paragraph");
    Utf8Text wrapped;
    Require(Utf8Text::TryCreate(g_strBuffer, wrapped), "WordWrap corrupted a UTF-8 code point");

    strcpy(g_strBuffer, text.c_str());
    const bool truncated = TruncateTextToWidth(100, NULL);
    Require(truncated, "TruncateTextToWidth did not truncate the long UTF-8 heading");
    Utf8Text shortened;
    Require(Utf8Text::TryCreate(g_strBuffer, shortened), "TruncateTextToWidth corrupted UTF-8");
}

const char kFleetFullSource[] = "Your fleet is full.";
const char kFleetFullRussian[] = "Во флоте нет места для новых кораблей.";

void PrepareFullFleet() {
    g_player.nShips = FLEET_SIZE;
    for (int i = 0; i < FLEET_SIZE; ++i) g_ships[i].type = ST_Sloop;
    g_hudWidth = 1024;
    g_hudHeight = 768;
}

void PrepareLootStock(int* stock, int* prices) {
    memset(stock, 0, sizeof(int) * GOOD_TYPE_COUNT);
    memset(prices, 0, sizeof(int) * GOOD_TYPE_COUNT);
    stock[GT_Gold] = 1450;
    for (int good = GT_Food; good <= GT_Cannons; ++good) stock[good] = 2 + good;
}

int CountHudTextCalls(const char* text) {
    int count = 0;
    for (const Package3AHudTextCall& call : Package3AHudTextCalls())
        if (call.text == text) ++count;
    return count;
}

const Package3AHudTextCall* FindHudTextCall(const char* text) {
    for (const Package3AHudTextCall& call : Package3AHudTextCalls())
        if (call.text == text) return &call;
    return NULL;
}

const Package3AHudTextCall* FindHudTextCallAt(int x, int y, int size, int alignment) {
    for (const Package3AHudTextCall& call : Package3AHudTextCalls()) {
        if (call.x == x && call.y == y && call.size == size && call.alignment == alignment)
            return &call;
    }
    return NULL;
}

std::string WrappedPrizeText(const std::string& source) {
    Require(source.size() < sizeof(g_strBuffer), "prize description exceeds the production text buffer");
    char saved[sizeof(g_strBuffer)];
    std::memcpy(saved, g_strBuffer, sizeof(saved));
    std::memcpy(g_strBuffer, source.data(), source.size());
    g_strBuffer[source.size()] = '\0';
    WordWrap(48, 0);
    const std::string wrapped(g_strBuffer);
    std::memcpy(g_strBuffer, saved, sizeof(saved));
    return wrapped;
}


int CountEvents(const char* source, bool utf8Only = false)
{
    int count = 0;
    for (const Package3AEvent& event : Package3AEvents()) {
        if (event.source == source && event.formatted && (!utf8Only || event.utf8Formatted)) ++count;
    }
    return count;
}

std::string ExpectedPrizeUtf8(const char* source, const std::vector<Utf8FormatArgument>& arguments)
{
    Utf8Text formatted;
    Require(g_textFormatter.FormatUtf8(source, arguments, &formatted),
            "reference UTF-8 formatting must accept the prize-panel typed arguments");
    const std::string_view bytes = formatted.Bytes();
    return std::string(bytes.data(), bytes.size());
}

const Package3AEvent* FindPrizeDescriptionEvent()
{
    return Package3AFindLast("What shall we do with the enemy ship, Captain? ");
}

struct PrizePanelSnapshot {
    int ships;
    int crew;
    int playerStock[GOOD_TYPE_COUNT];
    int types[FLEET_SIZE];
    int hull[FLEET_SIZE];
    int sails[FLEET_SIZE];
    int upgrades[FLEET_SIZE];
    int shipCrew[FLEET_SIZE];
};

PrizePanelSnapshot CapturePrizePanelSnapshot()
{
    PrizePanelSnapshot snapshot{};
    snapshot.ships = g_player.nShips;
    snapshot.crew = g_player.crew;
    memcpy(snapshot.playerStock, g_player.stock, sizeof(snapshot.playerStock));
    for (int i = 0; i < FLEET_SIZE; ++i) {
        snapshot.types[i] = g_ships[i].type;
        snapshot.hull[i] = g_ships[i].hullDamage;
        snapshot.sails[i] = g_ships[i].sailDamage;
        snapshot.upgrades[i] = g_ships[i].upgrades;
        snapshot.shipCrew[i] = g_ships[i].crewCount;
    }
    return snapshot;
}

void RequirePrizePanelSnapshot(const PrizePanelSnapshot& before)
{
    Require(g_player.nShips == before.ships && g_player.crew == before.crew,
            "prize-panel formatting must not alter fleet size or available crew");
    Require(memcmp(g_player.stock, before.playerStock, sizeof(before.playerStock)) == 0,
            "prize-panel formatting must not change player cargo or gold");
    for (int i = 0; i < FLEET_SIZE; ++i) {
        Require(g_ships[i].type == before.types[i] && g_ships[i].hullDamage == before.hull[i] &&
                    g_ships[i].sailDamage == before.sails[i] && g_ships[i].upgrades == before.upgrades[i] &&
                    g_ships[i].crewCount == before.shipCrew[i],
                "prize-panel formatting must not mutate fleet ship state");
    }
}

int PreparePrizeFleet(int fleetSize)
{
    g_player.nShips = fleetSize;
    g_hudWidth = 1024;
    g_hudHeight = 768;
    for (int i = 0; i < fleetSize; ++i) {
        g_ships[i].type = ST_Sloop;
        g_ships[i].hullDamage = 17;
        g_ships[i].sailDamage = 29;
        g_ships[i].upgrades = 0;
        g_ships[i].crewCount = 10;
    }
    for (int i = fleetSize; i < FLEET_SIZE; ++i) g_ships[i].type = ST_None;
    return fleetSize - 1;
}

void TradePrizePanelCrewSufficient()
{
    static_assert(FormatterPackage3A::DrawPrizePanel,
                  "the prize panel must be compiled into this real TradeScreen::Draw test");
    for (int fleetSize : {2, 4, 6}) {
        Setup();
        const int prize = PreparePrizeFleet(fleetSize);
        // The speed warning also reflects flagship damage; keep this scenario focused
        // on the sufficient-crew branch while leaving the captured prize damaged.
        g_ships[0].hullDamage = 0;
        g_ships[0].sailDamage = 0;
        int fleetCrew = 0;
        for (int i = 0; i < prize; ++i) fleetCrew += CalculateCrewRequirement(i);
        const int required = CalculateCrewRequirement(prize);
        const int available = required + 7;
        g_player.crew = fleetCrew + available;
        int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
        PrepareLootStock(stock, prices);
        TradeScreen screen(true, 0, TM_Loot, stock, prices, prize);
        Require(screen.m_prizeShip == fleetSize - 1 && screen.m_prizeOffered,
                "the real Draw fixture must preserve the captured prize index at fleetSize - 1");
        const PrizePanelSnapshot before = CapturePrizePanelSnapshot();
        screen.Draw();

        const Package3AEvent* description = FindPrizeDescriptionEvent();
        Require(description != NULL && description->utf8Formatted,
                "the complete three-fragment prize description must publish through UTF-8");
        const std::string expectedIntro = ExpectedPrizeUtf8(
            "What shall we do with the enemy ship, Captain? ", {});
        const std::string expectedShip = ExpectedPrizeUtf8(
            "(@SHIPTYPE, @NUM tons)",
            {Utf8FormatArgument::ListIndex(static_cast<std::size_t>(ST_Sloop)),
             Utf8FormatArgument::Number(g_shipTypes[ST_Sloop].maxCargo)});
        const std::string expectedCrew = ExpectedPrizeUtf8(
            " We need @NUM of our @NUM available crew to keep her sailing.\n",
            {Utf8FormatArgument::Number(required), Utf8FormatArgument::Number(available)});
        Require(description->text.find(expectedIntro) != std::string::npos &&
                    description->text.find(expectedShip) != std::string::npos,
                "typed SHIPTYPE ListIndex and cargo Number must be resolved in the real Draw output");
        Require(description->text.find(expectedCrew) != std::string::npos,
                "the sufficient-crew branch must use both typed Number arguments");
        Require(CountHudTextCalls("Оставить корабль") == 1 && CountHudTextCalls("Потопить корабль") == 1,
                "both prize controls must be drawn once");
        // Fleet speed is a separate predicate based on flagship crew and damage;
        // sufficient spare crew for the prize-ship text does not imply full speed.
        Require(CountEvents("What shall we do with the enemy ship, Captain? ", true) == 1 &&
                    CountEvents("(@SHIPTYPE, @NUM tons)", true) == 1 &&
                    CountEvents(" We need @NUM of our @NUM available crew to keep her sailing.\n", true) == 1,
                "all three description source fragments must be UTF-8 formatted");
        const int expectedX = g_hudWidth / 4 + 10;
        const int expectedY = g_hudHeight / 14 * 3 / 2 + g_hudHeight * 7 / 14 -
                              g_hudHeight / 56 + g_hudHeight / 8;
        const Package3AHudTextCall* message =
            FindHudTextCallAt(expectedX, expectedY, 60, HUD_ALIGN_LEFT);
        const std::string expectedRenderedDescription = WrappedPrizeText(description->text);
        Require(message != nullptr && message->text == expectedRenderedDescription,
                "prize description must preserve WordWrap(48), HUD position, size and alignment");
        const Package3AHudTextCall* keep = FindHudTextCall("Оставить корабль");
        Require(keep != nullptr && keep->x == g_hudWidth / 4 + 26 &&
                    keep->y == g_hudHeight - g_hudHeight * 5 / 32 + 1 && keep->size == 60,
                "Keep control HUD geometry must remain unchanged");
        RequirePrizePanelSnapshot(before);
    }
}

void TradePrizePanelCrewShortfall()
{
    Setup();
    const int prize = PreparePrizeFleet(3);
    int fleetCrew = 0;
    for (int i = 0; i < prize; ++i) fleetCrew += CalculateCrewRequirement(i);
    const int required = CalculateCrewRequirement(prize);
    g_player.crew = fleetCrew + required - 3;
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    PrepareLootStock(stock, prices);
    TradeScreen screen(true, 0, TM_Loot, stock, prices, prize);
    screen.Draw();

    const Package3AEvent* description = FindPrizeDescriptionEvent();
    Require(description != NULL && description->utf8Formatted &&
                description->text.find("Для полной скорости флота не хватает") != std::string::npos,
            "the shortfall crew branch must use its Russian catalogue translation");
    Require(description->text.find("3 моряков") != std::string::npos,
            "shortfall crew translation must preserve the exact three-person deficit");
    Require(CountHudTextCalls("Предупреждение: скорость флота снижена") == 1,
            "the Keep-prize fleet-speed warning must remain conditional on reduced speed");
    Require(CountEvents(" We are short @NUM crew to keep our fleet sailing at full speed.\n", true) == 1,
            "the shortfall source fragment must use a typed Number argument");
}

void TradePrizePanelDamageAndUpgrades()
{
    Setup();
    const int prize = PreparePrizeFleet(2);
    g_player.crew = CalculateCrewRequirement(0) + CalculateCrewRequirement(prize) + 5;
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    PrepareLootStock(stock, prices);
    TradeScreen screen(true, 0, TM_Loot, stock, prices, prize);
    screen.Draw();
    const std::string expectedHull = ExpectedPrizeUtf8(
        "Hull Damage: @NUM%", {Utf8FormatArgument::Number(17)});
    const std::string expectedSails = ExpectedPrizeUtf8(
        "Sail Damage: @NUM%", {Utf8FormatArgument::Number(29)});
    Require(CountHudTextCalls(expectedHull.c_str()) == 1 &&
                CountHudTextCalls(expectedSails.c_str()) == 1,
            "hull and sail damage must each use a typed Number and reach HUD draw");
    Require(CountHudTextCalls("Нет улучшений") == 1,
            "the no-upgrades state must retain its panel text");
    Require(CountEvents("Hull Damage: @NUM%", true) == 1 &&
                CountEvents("Sail Damage: @NUM%", true) == 1 &&
                CountEvents("No Upgrades", true) == 1,
            "damage and no-upgrades operations must all use UTF-8");
}

void TradePrizePanelWithUpgrades()
{
    Setup();
    const int prize = PreparePrizeFleet(2);
    g_ships[prize].upgrades = 1;
    g_player.crew = CalculateCrewRequirement(0) + CalculateCrewRequirement(prize) + 5;
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    PrepareLootStock(stock, prices);
    TradeScreen screen(true, 0, TM_Loot, stock, prices, prize);
    screen.Draw();
    Require(CountHudTextCalls("No Upgrades") == 0,
            "a ship with an upgrade must not publish the no-upgrades label");
}

void TradePrizePanelWholeChainFallback()
{
    Setup();
    const int prize = PreparePrizeFleet(4);
    int fleetCrew = 0;
    for (int i = 0; i < prize; ++i) fleetCrew += CalculateCrewRequirement(i);
    const int required = CalculateCrewRequirement(prize);
    g_player.crew = fleetCrew + required - 3;
    DisableFormatterToken("SHIPTYPE");
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    PrepareLootStock(stock, prices);
    TradeScreen screen(true, 0, TM_Loot, stock, prices, prize);
    const PrizePanelSnapshot before = CapturePrizePanelSnapshot();
    char savedBuffer[sizeof(g_strBuffer)];
    std::memcpy(savedBuffer, g_strBuffer, sizeof(savedBuffer));
    g_textFormatter.SetText("What shall we do with the enemy ship, Captain? ");
    g_textFormatter.AppendText("(@SHIPTYPE, @NUM tons)", g_ships[screen.m_prizeShip].type,
                                g_shipTypes[g_ships[screen.m_prizeShip].type].maxCargo);
    g_textFormatter.AppendText(" We are short @NUM crew to keep our fleet sailing at full speed.\n", 3);
    const std::string expectedLegacyUnwrapped(g_strBuffer);
    WordWrap(48, 0);
    const std::string expectedLegacyWrapped(g_strBuffer);
    std::memcpy(g_strBuffer, savedBuffer, sizeof(savedBuffer));

    screen.Draw();

    const Package3AEvent* description = FindPrizeDescriptionEvent();
    Require(description != NULL && !description->utf8Formatted &&
                description->text == expectedLegacyUnwrapped,
            "failure in the middle fragment must replay the complete original legacy chain byte-for-byte");
    const int expectedX = g_hudWidth / 4 + 10;
    const int expectedY = g_hudHeight / 14 * 3 / 2 + g_hudHeight * 7 / 14 -
                          g_hudHeight / 56 + g_hudHeight / 8;
    const Package3AHudTextCall* renderedDescription =
        FindHudTextCallAt(expectedX, expectedY, 60, HUD_ALIGN_LEFT);
    const std::string hudMismatch =
        "legacy HUD output mismatch; expected [" + expectedLegacyWrapped +
        "] actual [" + (renderedDescription != nullptr ? renderedDescription->text : "<missing>") + "]";
    Require(renderedDescription != nullptr && renderedDescription->text == expectedLegacyWrapped,
            hudMismatch.c_str());
    Require(CountEvents("What shall we do with the enemy ship, Captain? ", true) == 0 &&
                CountEvents("(@SHIPTYPE, @NUM tons)", true) == 0 &&
                CountEvents(" We are short @NUM crew to keep our fleet sailing at full speed.\n", true) == 0,
            "a failed fragment must not leave a partial UTF-8 chain");
    RequirePrizePanelSnapshot(before);
}

void TradePrizePanelPirateDayLegacy()
{
    Setup();
    const int prize = PreparePrizeFleet(2);
    g_player.crew = CalculateCrewRequirement(0) + CalculateCrewRequirement(prize) + 5;
    g_bTalkLikeAPirateDay = true;
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    PrepareLootStock(stock, prices);
    TradeScreen screen(true, 0, TM_Loot, stock, prices, prize);
    screen.Draw();
    Require(CountEvents("What shall we do with the enemy ship, Captain? ", false) == 1 &&
                CountEvents("What shall we do with the enemy ship, Captain? ", true) == 0,
            "Pirate Day must retain the legacy formatter hooks for the prize chain");
    Require(CountEvents("Keep her", false) == 1 && CountEvents("Hull Damage: @NUM%", false) == 1,
            "Pirate Day must retain legacy formatting for all prize labels");
}


void TradePrizePanelWarningRequiresKeep()
{
    Setup();
    const int prize = PreparePrizeFleet(3);
    int fleetCrew = 0;
    for (int i = 0; i < prize; ++i) fleetCrew += CalculateCrewRequirement(i);
    g_player.crew = fleetCrew + CalculateCrewRequirement(prize) - 1;
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    PrepareLootStock(stock, prices);
    TradeScreen screen(true, 0, TM_Loot, stock, prices, prize);
    screen.m_keepPrize = false;
    screen.Draw();
    Require(CountHudTextCalls("Предупреждение: скорость флота снижена") == 0,
            "fleet-speed warning must stay hidden after selecting Sink her");
}

void TradePrizePanelNoPrizeGate()
{
    Setup();
    int prizeStock[GOOD_TYPE_COUNT], prizePrices[GOOD_TYPE_COUNT];
    PrepareLootStock(prizeStock, prizePrices);
    const int prize = PreparePrizeFleet(2);
    TradeScreen notOffered(false, 0, TM_Loot, prizeStock, prizePrices, prize);
    notOffered.m_prizeShip = prize;
    notOffered.Draw();
    Require(FindPrizeDescriptionEvent() == NULL,
            "the prize panel must stay hidden when the captured-ship offer flag is false");

    Setup();
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    PrepareLootStock(stock, prices);
    TradeScreen noPrize(true, 0, TM_Loot, stock, prices, TRADE_NO_PRIZE);
    noPrize.Draw();
    Require(FindPrizeDescriptionEvent() == NULL &&
                CountHudTextCalls("Оставить корабль") == 0 && CountHudTextCalls("Потопить корабль") == 0,
            "the prize panel must stay hidden without a prize index");
}

void RequireFleetFullWarningNotDrawn() {
    Require(CountHudTextCalls(kFleetFullSource) == 0 &&
                CountHudTextCalls(kFleetFullRussian) == 0,
            "fleet-full warning must not be drawn for this screen state");
    Require(Package3AFindLast(kFleetFullSource) == NULL,
            "fleet-full warning formatter must not run for this screen state");
}

void TradeFleetFullWarningRussian() {
    Setup();
    PrepareFullFleet();
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    PrepareLootStock(stock, prices);
    TradeScreen screen(false, 0, TM_Loot, stock, prices, TRADE_NO_PRIZE);
    screen.Draw();

    const Package3AEvent* event = Package3AFindLast(kFleetFullSource);
    Require(event != NULL && event->formatted && event->utf8Formatted,
            "Russian fleet-full warning must use the existing UTF-8 literal path");
    Require(event->text == kFleetFullRussian && std::string(g_strBuffer) == kFleetFullRussian,
            "fleet-full warning must publish the exact Russian catalogue translation to g_strBuffer");
    Require(g_hudTextSize == 100, "fleet-full warning must retain HUD text size 100");
    Require(CountHudTextCalls(kFleetFullRussian) == 1,
            "fleet-full warning must issue exactly one HUD draw call");
    const Package3AHudTextCall* draw = FindHudTextCall(kFleetFullRussian);
    Require(draw != NULL && draw->x == 347 && draw->y == 548,
            "fleet-full warning HUD position must remain unchanged");
    Require(draw->size == 100 && draw->colour == 0xffffffffu &&
                draw->alignment == HUD_ALIGN_CENTRED && draw->arg1 == -1 && draw->arg2 == 0,
            "fleet-full warning HUD size, colour, alignment and draw flags must remain unchanged");
}

void TradeFleetFullWarningNonFullFleet() {
    Setup();
    PrepareFullFleet();
    --g_player.nShips;
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    PrepareLootStock(stock, prices);
    TradeScreen screen(false, 0, TM_Loot, stock, prices, TRADE_NO_PRIZE);
    screen.Draw();
    RequireFleetFullWarningNotDrawn();
}

void TradeFleetFullWarningPrizeOffered() {
    Setup();
    PrepareFullFleet();
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    PrepareLootStock(stock, prices);
    TradeScreen screen(true, 0, TM_Loot, stock, prices, FLEET_SIZE - 1);
    screen.Draw();
    RequireFleetFullWarningNotDrawn();
}

void TradeFleetFullWarningMerchantMode() {
    Setup();
    PrepareFullFleet();
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    FillMerchant(stock, prices);
    TradeScreen screen(false, 0, TM_Merchant, stock, prices, TRADE_NO_PRIZE);
    screen.Draw();
    RequireFleetFullWarningNotDrawn();
}

void TradeFleetFullWarningNonRussianLegacy() {
    Setup();
    PrepareFullFleet();
    g_textFormatter.m_language = LANGUAGE_ENGLISH_US;
    g_textFormatter.m_stringTable = NULL;
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    PrepareLootStock(stock, prices);
    TradeScreen screen(false, 0, TM_Loot, stock, prices, TRADE_NO_PRIZE);
    screen.Draw();

    Require(std::string(g_strBuffer) == kFleetFullSource,
            "non-Russian fleet-full warning must retain the legacy English text");
    Require(Package3AFindLast(kFleetFullSource) == NULL,
            "non-Russian fleet-full warning must not claim UTF-8 formatting");
    Require(CountHudTextCalls(kFleetFullSource) == 1,
            "non-Russian fleet-full warning must still be drawn exactly once");
}

void TradeFleetFullWarningPirateDay() {
    // Preserve the legacy OnTextFormatted pipeline when Pirate Day is active.
    Setup();
    PrepareFullFleet();
    g_bTalkLikeAPirateDay = true;
    g_textFormatter.SetText(kFleetFullSource);
    const std::string expectedTranslated = g_strBuffer;
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    PrepareLootStock(stock, prices);
    {
        TradeScreen screen(false, 0, TM_Loot, stock, prices, TRADE_NO_PRIZE);
        screen.Draw();
    }
    const Package3AEvent* translated = Package3AFindLast(kFleetFullSource);
    Require(translated != NULL && translated->formatted && !translated->utf8Formatted,
            "Russian Pirate Day must record the legacy formatter route");
    Require(std::string(g_strBuffer) == expectedTranslated &&
                CountHudTextCalls(expectedTranslated.c_str()) == 1,
            "Russian Pirate Day with a catalogue row must preserve the exact legacy OnTextFormatted result");

    // A catalogue miss must still allow legacy Pirate Day source-text substitutions.
    Setup();
    PrepareFullFleet();
    const unsigned int fleetFullHash = 0xE4D7E39Cu;
    Require(g_textFormatter.m_stringTable != NULL, "Russian catalogue fixture must be loaded");
    g_textFormatter.m_stringTable->m_utf8Translations.erase(fleetFullHash);
    g_textFormatter.m_stringTable->m_translations.erase(fleetFullHash);
    g_bTalkLikeAPirateDay = true;
    g_textFormatter.SetText(kFleetFullSource);
    const std::string expectedFallback = g_strBuffer;
    Require(expectedFallback == "Yer fleet be full.",
            "legacy Pirate Day fallback for a missing catalogue row must retain word substitutions");
    PrepareLootStock(stock, prices);
    {
        TradeScreen screen(false, 0, TM_Loot, stock, prices, TRADE_NO_PRIZE);
        screen.Draw();
    }
    const Package3AEvent* fallback = Package3AFindLast(kFleetFullSource);
    Require(fallback != NULL && fallback->formatted && !fallback->utf8Formatted,
            "missing-row Pirate Day warning must be recorded as a legacy-formatted result");
    Require(std::string(g_strBuffer) == expectedFallback &&
                CountHudTextCalls(expectedFallback.c_str()) == 1,
            "missing-row Pirate Day warning must publish and draw the legacy pirate-formatted source");
}

void LegacyPath() {
    Setup();
    g_textFormatter.m_language = LANGUAGE_ENGLISH_US;
    g_textFormatter.m_stringTable = NULL;
    int stock[GOOD_TYPE_COUNT], prices[GOOD_TYPE_COUNT];
    FillMerchant(stock, prices);
    Package3ASetInput({VK_ESCAPE});
    TradeScreen screen(false, 0, TM_Merchant, stock, prices, TRADE_NO_PRIZE);
    screen.m_listener->m_activeButton = TRADE_BUTTON_BUY;
    screen.Run();
    const Package3AEvent* tip = Package3AFindLast("TradeScreen tooltip");
    Require(tip != NULL && tip->text.find("Buy") != std::string::npos,
            "non-Russian consumer path did not retain the legacy tooltip formatting");
}
}

int main(int argc, char** argv) {
    try {
        if (argc != 2) throw std::runtime_error("expected one test case name");
        const std::string name = argv[1];
        if (name == "trade_merchant_draw") TradeDrawMerchant();
        else if (name == "trade_loot_draw") TradeDrawLoot();
        else if (name == "trade_fleet_full_warning_russian") TradeFleetFullWarningRussian();
        else if (name == "trade_fleet_full_warning_nonfull") TradeFleetFullWarningNonFullFleet();
        else if (name == "trade_fleet_full_warning_prize_offered") TradeFleetFullWarningPrizeOffered();
        else if (name == "trade_fleet_full_warning_merchant") TradeFleetFullWarningMerchantMode();
        else if (name == "trade_fleet_full_warning_non_russian") TradeFleetFullWarningNonRussianLegacy();
        else if (name == "trade_fleet_full_warning_pirate_day") TradeFleetFullWarningPirateDay();
        else if (name == "trade_prize_panel_crew_sufficient") TradePrizePanelCrewSufficient();
        else if (name == "trade_prize_panel_crew_shortfall") TradePrizePanelCrewShortfall();
        else if (name == "trade_prize_panel_damage_and_upgrades") TradePrizePanelDamageAndUpgrades();
        else if (name == "trade_prize_panel_with_upgrades") TradePrizePanelWithUpgrades();
        else if (name == "trade_prize_panel_whole_chain_fallback") TradePrizePanelWholeChainFallback();
        else if (name == "trade_prize_panel_pirate_day_legacy") TradePrizePanelPirateDayLegacy();
        else if (name == "trade_prize_panel_warning_requires_keep") TradePrizePanelWarningRequiresKeep();
        else if (name == "trade_prize_panel_no_prize_gate") TradePrizePanelNoPrizeGate();
        else if (name == "trade_tooltips") TradeTooltips();
        else if (name == "shipwright_standard") ShipwrightStandard();
        else if (name == "shipwright_owned_upgrade") ShipwrightOwnedUpgrade();
        else if (name == "shipwright_unaffordable_cost") ShipwrightUnaffordableCost();
        else if (name == "shipwright_unaffordable_atomic") ShipwrightUnaffordableAtomic();
        else if (name == "shipwright_sale_both") ShipwrightSaleConfirmation(
            true, true,
            "Are you sure you want to sell this ship and dump @NUM tons of cargo and lose @NUM crew?\n "
            "'Yes, I'm sure.'\n 'On second thought, no.'\n");
        else if (name == "shipwright_sale_cargo_only") ShipwrightSaleConfirmation(
            true, false,
            "Are you sure you want to sell this ship and dump @NUM tons of cargo?\n "
            "'Yes, I'm sure.'\n 'On second thought, no.'\n");
        else if (name == "shipwright_sale_crew_only") ShipwrightSaleConfirmation(
            false, true,
            "Are you sure you want to sell this ship and lose @NUM crew?\n 'Yes, I'm sure.'\n "
            "'On second thought, no.'\n");
        else if (name == "shipwright_numeric_legacy_fallback") ShipwrightNumericLegacyFallback();
        else if (name == "shipwright_sale_legacy_fallback") ShipwrightSaleLegacyFallback();
        else if (name == "name_metadata") NameMetadata();
        else if (name == "utf8_wrap_truncate") Utf8WrapTruncate();
        else if (name == "legacy_behavior") LegacyPath();
        else throw std::runtime_error("unknown test case: " + name);
        std::cout << "PASS " << name << "\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << "\n";
        return 1;
    }
}
