# LandingParty dig-result messages — UTF-8 migration

**Repository:** `knightofflamingsword-beep/pirates-archlinux`  
**Implementation baseline:** `ebd8bb9767d6d44934faae91ae3205a4ab5ef91b`  
**Source:** `src/sailing/LandingParty.cpp`  
**Scope:** two independent digging-result messages migrated here; the caller-owned rescued-relative prefix remains legacy until its MaroonAndPrison R1–R4 callee can migrate as a complete chain. This consumer remains outside the historical Package 3 census.

## Migrated operations

1. Buried treasure: `@TOP10` + `@NUM` (`g_topPirateNames[treasure.topPirate]` as a validated `NameRecord`, plus the already computed gold amount).
3. Lost city: `@LOSTCITY` as a typed `ListIndex` using the existing lost-city counter.

The two independent messages (buried treasure and lost city) use `LandingPartyText::TrySetTokens` on the Modern Russian/non-Pirate-Day route. The complete validated output is copied to `g_strBuffer` only when it fits. A failed name conversion, token formatting, invalid UTF-8 result, or capacity check leaves the previous destination untouched and selects the original `g_textFormatter.SetText` call.

The rescued-relative prefix deliberately remains on the original legacy `SetText` route. `MoveLandingParty` immediately calls `PlayFoundPersonAnimationAndUpdateState`, whose R1–R4 chain still uses legacy CP1251 `AppendText`. Publishing a UTF-8 prefix before that legacy callee would risk mixing encodings in one buffer. R1 is deferred until the MaroonAndPrison chain can be migrated atomically with whole-chain fallback.

All non-Russian locales, Pirate Day and Matching builds retain the original formatter route. Pirate Day is explicitly excluded because the legacy `OnTextFormatted` hook owns its speech transformation.

## Preserved behavior

Only the two independent text-formatting operations are changed. The source strings, token order, values, conditions, and consumers stay in their original positions.

- Treasure: `WordWrapToThreeLines(44)`, `PlayTreasureDigScene()`, gold/top-pirate counters, log event and flag update remain in their original order and run once.
- Rescued relative: the original legacy prefix remains immediately before `PlayFoundPersonAnimationAndUpdateState`; `g_framesToSkip` remains after the call. R1 UTF-8 migration is intentionally deferred to the complete MaroonAndPrison chain.
- Lost city: the existing random gold calculation remains before formatting; `WordWrapToThreeLines(32)`, `PlayLostCityScene(NULL)` and the post-display `nLostCitiesFound++` log argument remain unchanged.

No gameplay state, random draw, quest selection, animation, sound, scene, event-log or save behavior is intentionally changed. Fallback replays only the original formatting call; it does not repeat gameplay effects.

## Validation and limits

The new `game.landing_party.dig_result_utf8` CTest compiles and runs the shared production adapter against a test formatter and stand-in argument type. It covers Russian success, non-Russian bypass, Pirate Day bypass, formatter failure, invalid UTF-8, insufficient capacity and the caller's legacy-fallback branch. Its source contract checks the production `NameRecord`/`Number`/`ListIndex` argument construction at the two migrated call sites and pins the R1 legacy prefix boundary and the relative order of formatting and existing gameplay side effects. The normal production build independently compiles those actual typed call sites.

The normal Linux/Arch production build compiles the actual `LandingParty.cpp` consumer. The focused headless test does not execute `MoveLandingParty()`, the full digging/gameplay path, or the MaroonAndPrison R1–R4 chain, render the landing-party scene, or claim interactive/visual parity.
