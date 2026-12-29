#ifndef LAND_LANDBATTLESETUPTEXT_H
#define LAND_LANDBATTLESETUPTEXT_H

#include "core/Utf8FormatBuffer.h"

namespace LandBattleSetupText {

// Keep Pirate Day on the original TextFormatter path: OnTextFormatted performs
// the date-dependent speech transformation. Outside that mode, only Russian
// uses the additive UTF-8 literal formatter; every other locale remains legacy.
template <typename Formatter>
inline void SetLabel(
    Formatter& formatter,
    bool pirateDay,
    int utf8Language,
    const char* source,
    char* destination,
    std::size_t capacity)
{
#if defined(PIRATES_MODERN)
    if (!pirateDay &&
        TryFormatUtf8LiteralToBuffer(formatter, utf8Language, source, destination, capacity)) {
        return;
    }
#else
    (void)pirateDay;
    (void)utf8Language;
    (void)destination;
    (void)capacity;
#endif
    formatter.SetText(source);
}

} // namespace LandBattleSetupText

#endif // LAND_LANDBATTLESETUPTEXT_H
