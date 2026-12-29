#pragma once

#if defined(PIRATES_MODERN)

#include <cstddef>
#include <initializer_list>

#include "core/Utf8FormatBuffer.h"

namespace LandingPartyText {

// Keep Pirate Day on the original formatter path: FormatUtf8 deliberately does
// not invoke OnTextFormatted, which owns the date-dependent speech changes.
// TryFormatUtf8TokensToBuffer also enforces the requested language and publishes
// only a complete, validated UTF-8 result.
template <typename Formatter, typename Argument>
inline bool TrySetTokens(
    Formatter& formatter,
    bool pirateDay,
    int utf8Language,
    const char* source,
    std::initializer_list<Argument> arguments,
    char* destination,
    std::size_t capacity)
{
    return !pirateDay && TryFormatUtf8TokensToBuffer(
        formatter, utf8Language, source, arguments, destination, capacity);
}

} // namespace LandingPartyText

#endif // defined(PIRATES_MODERN)
