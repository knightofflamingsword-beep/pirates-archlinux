#pragma once

// The focused consumer target keeps most of TradeScreen headless while optionally
// executing the real prize-panel block. In the game Headless is false and Record is
// a no-op, with no test-harness dependency.
#ifdef PIRATES_FORMATTER_PACKAGE_3A_TEST
#include "formatter_package_3a_test_support.h"
namespace FormatterPackage3A {
inline constexpr bool Headless = true;
#ifdef PIRATES_TRADE_SCREEN_PRIZE_PANEL_TESTING
inline constexpr bool DrawPrizePanel = true;
#else
inline constexpr bool DrawPrizePanel = false;
#endif
inline int TestShipIndex() {
    return g_package3ATestShipIndex;
}
inline void Record(const char* source, bool formatted, bool utf8Formatted, const char* text) {
    Package3ARecord(source, formatted, utf8Formatted, text);
}
} // namespace FormatterPackage3A
#else
namespace FormatterPackage3A {
inline constexpr bool Headless = false;
inline constexpr bool DrawPrizePanel = true;
inline int TestShipIndex() {
    return 0;
}
inline void Record(const char*, bool, bool, const char*) {}
} // namespace FormatterPackage3A
#endif
