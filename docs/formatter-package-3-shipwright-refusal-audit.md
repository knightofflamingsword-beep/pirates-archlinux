# Formatter Package 3 residual — Shipwright pirate-haven refusal

**Status:** Focused read-only consumer audit complete; UTF-8 migration candidate. Russian translations are deferred outside this migration; current English fallback remains unchanged.  
**Source baseline:** `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`  
**Primary file:** `src/town/Shipwright.cpp`  
**Primary function:** `Shipwright::Run()`, pirate-haven refusal block around lines 477–495  
**Method:** Static source and localization-catalogue inspection. No code, tests, assets or configuration changed; no build or runtime was executed.

## Conclusion

The single dynamic `SetText(refusal)` operation is a **technically suitable UTF-8 literal migration candidate**. Its two possible values are fixed ASCII literals from `src/game/Challenge.cpp`:

- `g_textPirateHunter`: `'You're a filthy pirate-hunter! Get out of here!'` — 49 bytes, source hash `EC07CDB5`.
- `g_textCaptainGrudge`: `'Get out of here! The cap'n 'll have me neck if I'm caught helpin' you!'` — 72 bytes, source hash `14F2B6ED`.

Neither exact key exists in the checked-in Russian `strings.tsv` or `strings-dynamic.tsv`. Consequently the current Russian formatter falls back to the original English literal. The UTF-8 literal API also returns the original valid UTF-8 source on a catalogue miss, so it can preserve the current Russian output without inventing a translation.

The normal Russian locale does not activate either `OnTextFormatted()` transformation: the pirate-day flag is enabled only for English languages, and the Canadian suffix applies only to `LANGUAGE_ENGLISH_CANADA`. Still, the migration should retain an explicit legacy fallback when `g_bTalkLikeAPirateDay` is true, protecting unusual/stale global states rather than assuming it can never be true while the language value is Russian.

**Recommendation:** extract the refusal publication into the production helper already proposed by the harness audit. For `LANGUAGE_RUSSIAN && !g_bTalkLikeAPirateDay`, format the selected dynamic literal with `TryFormatUtf8LiteralToBuffer()` into `g_strBuffer`; on any formatting/copy failure, replay `g_textFormatter.SetText(refusal)`. For every non-Russian language and for pirate-day mode, use the legacy formatter. Leave `WordWrap(48, 0)`, MessageBox parameters, callback and early return unchanged.

This UTF-8 migration does not author Russian translations. The existing English-source fallback remains unchanged; translation wording and coverage are deferred to a separate localization task.

## Refusal selection and priority

The production branch in `Shipwright::Run()` is compiled only for `PIRATES_MODERN` and only when `FormatterPackage3A::Headless == false`.

Selection order:

1. The refusal logic is bypassed unless `g_bPirateHavenRelations` is true **and** `g_cityStats[m_cityIndex].nation == NAT_Pirate`.
2. If `g_player.favorWithNations[NAT_Pirate] < HAVEN_HOSTILE_FAVOR_BELOW` (the threshold is `-1`), choose `g_textPirateHunter`.
3. Only otherwise call `HasHavenCaptainGrudge(m_cityIndex)`; if true, choose `g_textCaptainGrudge`.
4. If neither condition selects a string, no refusal is shown and normal Shipwright handling continues.

PirateHunter therefore has priority over CaptainGrudge. The `else if` means the grudge lookup is not run for a pirate hunter.

`HasHavenCaptainGrudge()` is a read-only predicate. It scans rival-pirate slots 1 through 9, remembers the last pirate with nonzero plundered gold based in the city, and returns whether that pirate has `TPF_PlayerGotTreasure`. It does not mutate game state, consume randomness, launch a mission or change the city. It is safe to evaluate once before formatting.

## Publication and control flow

When a refusal is selected, the current code:

1. calls `g_textFormatter.SetText(refusal)`;
2. calls `WordWrap(48, 0)`;
3. shows a no-timeout MessageBox at `g_hudWidth / 16, g_hudHeight / 16`, with the empty title, existing `DrawShipwrightScene` callback, null secondary callback and unchanged remaining options;
4. returns from `Shipwright::Run()`.

The early return skips the pad-legend scope and the main interactive shipyard loop. Preserve this sequence exactly. The constructor has already opened the full shipyard scene before it enters `Run()`; the text-format migration must not attempt to move the check before scene initialization or change constructor ownership.

The MessageBox and scene callback read/render the shared `g_strBuffer`; therefore the UTF-8 path must publish the complete result into `g_strBuffer` before `WordWrap()`. Calling `FormatUtf8Literal()` alone is insufficient because that API only returns a `Utf8Text` and does not mirror it into the legacy game buffer.

## Catalogue provenance

The two exact literal hashes were calculated from the bytes in the global string definitions, including the surrounding single-quote characters. Neither hash is present in the checked-in static or dynamic Russian catalogue at this baseline.

The static catalogue does contain the unrelated entry `FC316DB7` → `Прочь, грязный пират!`. It is not either refusal's source hash and has no source text tying it to these globals. It must not be repurposed as a translation for PirateHunter or CaptainGrudge by guess.

Because both globals are shared:
- `g_textPirateHunter` is consumed by Shipwright, Tavern and TownMenu's merchant refusal;
- `g_textCaptainGrudge` is consumed by Shipwright and TownMenu's merchant refusal.

Adding proper Russian catalogue entries later would affect multiple consumers, not just Shipwright. Such translation work is outside this UTF-8 migration; this audit adds no translation and preserves the current English-source fallback.

## `OnTextFormatted` compatibility

Legacy `FormatV()` calls `OnTextFormatted()` after translation and before copying the final result to `m_output` / `g_strBuffer`.

For the two phrases, the hook can have observable behavior in English:
- on Talk-Like-a-Pirate-Day it substitutes whole English words (e.g. `You're`, `I'm`, `you`) and can add a deterministic pirate interjection to sufficiently long text;
- in Canadian English, sufficiently long text can receive the `, eh?` suffix.

However `PiratesTextFormatter::SelectDefaultLanguage()` only enables pirate-day mode for an English-language selection, and its Russian branch returns before the English/Canadian mode handling. The Canadian suffix branch itself explicitly checks `LANGUAGE_ENGLISH_CANADA`. Thus the ordinary Russian locale has no active `OnTextFormatted()` transformation for these literals.

To retain behavior even under a nonstandard/stale global state, do not use the UTF-8 literal path when `g_bTalkLikeAPirateDay` is true. In that case run the original legacy `SetText(refusal)`, which preserves substitutions and interjection behavior. Non-Russian languages must always remain on the legacy path.

The UTF-8 literal lookup uses the source bytes as key and returns the unchanged English source on the current Russian catalogue miss. Since both source literals are ASCII, this byte hash agrees with the legacy source hash. A future Russian translation row would be returned as UTF-8 by the same API, but its content and the product choice to add it are out of scope here.

## Recommended helper integration

Use the production refusal helper described in [the Shipwright harness audit](formatter-package-3c-shipwright-refusal-harness-audit.md), but make its text-publication step equivalent to:

```cpp
if (g_textFormatter.m_language == LANGUAGE_RUSSIAN && !g_bTalkLikeAPirateDay) {
    if (!TryFormatUtf8LiteralToBuffer(g_textFormatter, LANGUAGE_RUSSIAN,
                                      refusal, g_strBuffer, sizeof(g_strBuffer))) {
        g_textFormatter.SetText(refusal);
    }
} else {
    g_textFormatter.SetText(refusal);
}
WordWrap(48, 0);
```

This is a source-level recommendation, not an applied patch. Keep the helper's existing selection priority, MessageBox call and early-return behavior unchanged. No new Russian catalogue rows are proposed in this task.

## Test requirements

The dedicated refusal-only target design remains as documented in the harness audit: real `Shipwright.cpp`, `PIRATES_MODERN`, and `FormatterPackage3A::Headless == false`; a test-only wrapper calls the extracted helper directly without constructing `Shipwright` or entering the interactive screen.

Extend those helper tests to cover:

1. **PirateHunter priority:** pirate relations on, pirate city, favour below -1, and even a resident-captain grudge present. Assert PirateHunter wins and the grudge predicate is not needed.
2. **CaptainGrudge:** pirate relations on, pirate city, favour exactly -1 or higher, and resident captain has `TPF_PlayerGotTreasure`. Assert CaptainGrudge is selected.
3. **No refusal:** same non-hostile city, but no qualifying grudge. Assert helper returns false and MessageBox is not called.
4. **Relations disabled / wrong nation:** no MessageBox in either case.
5. **Russian normal path:** with Talk-Like-a-Pirate-Day false, assert the UTF-8 literal path succeeds, publishes the exact currently available English fallback (no RU row exists), then wraps at width 48 before MessageBox capture.
6. **Legacy preservation:** force `g_bTalkLikeAPirateDay` true while formatter language is Russian in the test fixture; assert the helper chooses legacy `SetText()` and preserves its post-format result. This is a defensive compatibility case, not an assertion that normal Russian selection enables pirate day.
7. **Formatting failure:** force the UTF-8 buffer formatting/copy path to fail and assert complete legacy fallback before WordWrap; no partial buffer is published.
8. **Non-Russian locale:** assert the original legacy path is used.
9. **MessageBox contract:** capture exact post-wrap buffer, dimensions, no-timeout setting and callback choice; assert one call and the refusal early return from the helper/callsite wiring.

The existing harness's proposed source-contract check should additionally verify that production `Run()` only calls the helper inside the non-Headless guard and returns before the pad legend and main input loop.

## Evidence and source blob SHAs

All source files below were inspected at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.

| File | Blob SHA | Relevant evidence |
|---|---|---|
| `src/game/Challenge.cpp` | `edf4bdf197d9ff6829d8379be0da747a17abef47` | PirateHaven globals and refusal strings lines 14–43; pure `HasHavenCaptainGrudge()` lines 283–293 |
| `src/game/Challenge.h` | `ad8d9b063d438033ee30f949cc7abbebac8ba03a` | Pirate-haven contract/threshold lines 34–42; globals and predicate declarations lines 188–208 |
| `src/town/Shipwright.cpp` | `70dc8a18faf852b45a53d7f339572a70bc18a8d0` | non-Headless refusal, formatting, wrapping, MessageBox and return lines 477–495 |
| `src/town/Tavern.cpp` | `e895936b6d88a41a03830d2923b460e64a24702c` | shared PirateHunter consumer lines 245–257 |
| `src/town/TownMenu.cpp` | `f47d0e7427a8fde22727e9a54b8e4df0158b6257` | shared PirateHunter/CaptainGrudge refusal consumer lines 286–308 |
| `src/core/TextFormat.cpp` | `b645ace493752c935ac24b2be9ab3cfaffa81189` | legacy hook and output mirror lines 380–414; UTF-8 literal lookup and source fallback lines 420–457; legacy catalogue miss lines 999–1013; `OnTextFormatted` lines 1175–1224; English-only pirate-day selection and RU early return lines 1234–1255 |
| `src/core/TextFormat.h` | `8b661874d3c16c6886eb4f6e671914a7f20474a1` | API documentation: `FormatUtf8Literal` skips legacy hooks; `OnTextFormatted` is public virtual |
| `src/game/GameGlobals.h` | `8400c576186b51256dca4926df20d1f2451e2533` | documented English-only pirate-day global at lines 421–422 |
| `localization/ru/strings.tsv` | `4e244cd41c1c9e1bf416dfed169af35a1ab6a932` | neither exact source/hash exists; unrelated `FC316DB7` entry does not match |
| `localization/ru/strings-dynamic.tsv` | `a8f4d7614c3911345ad1b5747f432fc15ef0848c` | neither exact source/hash exists |

## Disposition

**Accepted as a UTF-8 literal migration candidate, with a legacy guard for `g_bTalkLikeAPirateDay`.** The existing two English source literals remain the output on the current Russian catalogue miss. The selection predicate, PirateHunter priority, pure grudge query, wrapping, MessageBox call and early return are unchanged.

Russian translations are not present for these exact keys. They are deliberately not added by this UTF-8 migration; preserve the existing English-source fallback and do not silently invent or reuse the unrelated `Прочь, грязный пират!` entry.

The helper extraction and dedicated target are not implemented. No tests, build, runtime or visual checks were performed. Overall implementation remains blocked by the project-wide analytical exit gate and explicit owner approval.
