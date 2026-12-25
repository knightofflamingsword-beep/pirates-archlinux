# Formatter Package 3 residual — TradeScreen "Your fleet is full."

**Status:** Focused read-only audit complete; UTF-8 migration candidate with one explicit compatibility caveat  
**Source baseline:** `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`  
**Primary file:** `src/town/TradeScreen.cpp`  
**Consumer:** `TradeScreen::Draw()`, final HUD warning at lines 1219–1227  
**Method:** Static source, formatter and Russian-catalogue inspection. No code, tests, assets or configuration changed; no build or runtime was executed.

## Conclusion

`Your fleet is full.` is a **good Russian UTF-8 migration candidate** and can use the existing `TryPackage3ASetLiteral()` helper already present in `TradeScreen.cpp`.

The current Russian static catalogue contains the exact key and translation:

- source: `Your fleet is full.`
- key hash: `E4D7E39C`
- Russian text: `Во флоте нет места для новых кораблей.`

The source is plain ASCII, has no `@` token and hashes to the same `E4D7E39C` value used by the legacy catalogue lookup. `TryPackage3ASetLiteral()` uses `TryFormatUtf8LiteralToBuffer()`, which performs the literal lookup and copies the complete UTF-8 result into `g_strBuffer`. That is precisely the buffer this callsite measures and draws.

Unlike the Shipwright refusal, this code is **not inside** `if constexpr (!FormatterPackage3A::Headless)`. The existing `formatter_package_3a_check` target compiles the real `TradeScreen.cpp` and can execute this branch in Headless mode. No separate non-Headless target or new production helper is necessary.

## Exact runtime condition and behavior

The message is reached at the end of `TradeScreen::Draw()` only when:

```cpp
g_player.nShips == FLEET_SIZE && !m_prizeOffered
```

Relevant surrounding facts:

1. The merchant mode returns earlier in `Draw()`; this warning is not shown on the merchant screen.
2. `TradeScreen` stores the constructor's `prizeOffered` argument directly in `m_prizeOffered`.
3. When `prizeOffered` is false, the constructor sets `m_prizeShip = TRADE_NO_PRIZE`.
4. The optional prize-ship panel is in a separate `if constexpr (!FormatterPackage3A::Headless)` block. The fleet-full warning follows that block and is still compiled and executed by the Headless target.
5. The warning uses equality, not `>=`; preserve the exact `g_player.nShips == FLEET_SIZE` predicate. Do not clamp or normalize state.

The legacy call sequence is:

1. `g_textFormatter.SetText("Your fleet is full.")`;
2. set `g_hudTextSize = 100`;
3. measure `g_strBuffer` using `MeasureTextScaled(NULL, g_strBuffer)`;
4. draw the same buffer centred at the existing coordinates, size 100 and `s_tradeWhite`.

There is no `WordWrap()` call. The message is the last operation in `Draw()`. Preserve the order, coordinates, alignment, colour, size and the measurement call. The only gameplay-state predicate is the fleet/prize condition; the remaining actions update HUD text state and draw the warning.

## Formatter and buffer compatibility

### Why the existing helper fits

The anonymous-namespace helper `TryPackage3ASetLiteral()` is already used by `TradeScreen::Draw()` for `Take All!` and `Sell All!`. For Russian it:

- calls `TryFormatUtf8LiteralToBuffer()` with the real formatter;
- writes the complete result to `g_strBuffer`;
- replays the legacy `SetText()` callback if UTF-8 formatting/copy fails;
- records the source and whether UTF-8 formatting succeeded.

For other languages it uses the legacy callback directly.

This is preferable to calling `FormatUtf8Literal()` directly: that API returns a `Utf8Text` but does not publish it to `g_strBuffer`. Both `MeasureTextScaled()` and `DrawHudText()` read `g_strBuffer`, so omitting the buffer copy would leave them reading stale text. The helper already performs the required publication.

### Catalogue lookup

The Russian row is present in `localization/ru/strings.tsv` as:

```text
E4D7E39C    Your fleet is full.    Во флоте нет места для новых кораблей.    cp1252
```

The phrase consists entirely of ASCII bytes, so the raw-byte hash used by `FormatUtf8Literal()` is the same as the legacy hash. It has no token prefix and is supported by the literal-only API. The successful UTF-8 result is the existing Russian translation, not the English source fallback.

### One narrow `OnTextFormatted` caveat

Legacy `FormatV` calls `OnTextFormatted()`; `FormatUtf8Literal()` deliberately does not. For the current Russian catalogue row, the returned translation is entirely Cyrillic, so the English pirate-day word substitutions do not match it. The phrase is only 19 source bytes, below `CANADIAN_MIN_LENGTH = 21`; in any case, the helper uses UTF-8 only for `LANGUAGE_RUSSIAN`, while English Canada stays on the legacy path.

There is one conditional fallback difference worth recording: if the Russian catalogue row is absent and `g_bTalkLikeAPirateDay` is true, legacy formatting would apply the English source substitutions (`Your` → `Yer`, `is` → `be`) to its untranslated source fallback. `FormatUtf8Literal()` treats a catalogue miss as a successful source-text result, so `TryPackage3ASetLiteral()` would not replay the legacy formatter in that case. The required baseline Russian row exists, so this is not the normal checked-in Russian path; a test should either record this missing-row edge as an accepted fallback difference or preserve it with an explicit legacy route if strict missing-catalogue parity is required.

No other `OnTextFormatted` change was identified for the current Russian translation of this message.

## Recommended source disposition

Replace the bare `SetText()` with the existing literal helper, retaining the existing legacy fallback callback and leaving the measurement/drawing code untouched. The intended shape is:

```cpp
#ifdef PIRATES_MODERN
        TryPackage3ASetLiteral("Your fleet is full.",
            [&] { g_textFormatter.SetText("Your fleet is full."); });
#else
        g_textFormatter.SetText("Your fleet is full.");
#endif
```

Keep the existing code immediately after it:

```cpp
g_hudTextSize = 100;
MeasureTextScaled(NULL, g_strBuffer);
DrawHudText(NULL, g_strBuffer, /* existing position */, 100,
            s_tradeWhite, HUD_ALIGN_CENTRED, -1, 0);
```

This is a recommendation only; no patch was made.

## Existing test target and proposed cases

The current `formatter_package_3a_check` target already compiles:

- real `TradeScreen.cpp`;
- real formatter, string-table, INI/text-file, UTF-8 and `TextWrap.cpp` sources;
- the real Russian `text.ini` and `strings.tsv`;
- the real `GameState.cpp`;
- headless input, draw, asset and audio support.

The target defines `PIRATES_FORMATTER_PACKAGE_3A_TEST`, but that does not suppress this warning: only the optional prize-panel drawing is inside the Headless guard; the final warning is outside it.

A focused case can reuse the existing `TradeScreen::Draw()` fixture:

1. Reset the test state and load the real Russian catalogue.
2. Construct a `TM_Loot` screen with `prizeOffered == false` and the normal loot stock/prices fixture.
3. Prepare a valid player fleet prefix with all `FLEET_SIZE` slots occupied, then call `screen.Draw()`.
4. Assert `g_strBuffer` is exactly `Во флоте нет места для новых кораблей.`, `g_hudTextSize == 100`, and the formatter record reports source `Your fleet is full.` with UTF-8 success.
5. Extend the existing `DrawHudText` test stub to record calls, then assert that this exact text is drawn once at the existing location with size 100, white colour and centred alignment.
6. Add negative controls for a non-full fleet, `m_prizeOffered == true`, and merchant mode. Assert that the warning is not drawn. Existing merchant-mode early return already provides the last boundary.

The current `DrawHudText` test stub is a no-op, so the event recorder alone proves formatting but not the final HUD draw. A small test-only draw capture is needed for the full consumer assertion. No new production test seam is needed.

For the conditional pirate-day fallback caveat, test the current Russian translation with `g_bTalkLikeAPirateDay` both false and true. A forced missing-row fixture may separately document the source-fallback difference if strict parity is required.

## Evidence and source blob SHAs

All source files below were inspected at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.

| File | Blob SHA | Relevant evidence |
|---|---|---|
| `src/town/TradeScreen.cpp` | `d5a0dd0bbabf8fdaa14397ffab3f393e8bb343e9` | helper definitions 53–96; constructor and Headless setup 260–332; Draw merchant return around 1055; fleet-full warning 1219–1227 |
| `src/core/Utf8FormatBuffer.h` | `f92d143c945636d4ce0333f4e4560c9f5643edbc` | literal formatting and atomic buffer copy 62–80 |
| `src/core/TextFormat.cpp` | `b645ace493752c935ac24b2be9ab3cfaffa81189` | legacy `OnTextFormatted` and output-buffer mirror; literal UTF-8 lookup 420 onward; pirate-day word map and Canadian length threshold 1150–1200 |
| `localization/ru/strings.tsv` | `4e244cd41c1c9e1bf416dfed169af35a1ab6a932` | `E4D7E39C` row: source and Russian translation |
| `linux/tests/CMakeLists.txt` | `4ecc8de151f66ff603f1b9fe03501c57fa775f33` | `formatter_package_3a_check` real source and fixture target, test list |
| `linux/tests/formatter_package_3a.cpp` | `0de99c257f6edfa6efae6ff0de98c67e96a0f41d` | existing `TradeDrawLoot()` production Draw test |
| `linux/tests/formatter_package_3a_test_support.cpp` | `8d52f5c9a68a29b1da28e9524908d40d245ad9a3` | real RU fixture setup; current no-op `DrawHudText` stub |

## Disposition

**Analytically accepted as a UTF-8 migration candidate**, using the existing `TryPackage3ASetLiteral()` helper and preserving the legacy formatter fallback, HUD measurement and drawing sequence.

The only caveat is the legacy pirate-day transformation if the Russian catalogue entry is missing; the checked-in baseline entry is present and its ordinary Russian translation is unaffected. A focused test belongs in the existing Package 3A headless target; it does not need a non-Headless target.

No tests or build were run. This report does not implement the migration and does not authorize the Package 3 implementation phase.
