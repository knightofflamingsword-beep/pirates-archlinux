# Formatter Package 3C — cross-cutting dependencies and test plan

**Status:** Accepted read-only cross-cutting audit  
**Source baseline:** `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`  
**Resources submodule:** `9670b872380232611887a65837e1841314b07fe7`  
**Scope:** refusal-literal dependencies across TownLeaders, TownGossip, TownMenu, Shipwright and the Tavern refusal consumer; token dependencies; UTF-8/legacy formatter paths; rendering and buffer boundaries; proposed production-linked scenario matrix.

This record consolidates the accepted cross-cutting report and its final precision fixes. It does not repeat or reopen the accepted TownLeaders (58 operations) or TownGossip (10 operations) audits. It is an analytical dependency/test record, not implementation authorization.

## 1. Global refusal-literal inventory

The nine source literals are ASCII-only and therefore valid UTF-8. Their source-key hashes were checked against the baseline:

| Literal symbol | Source-key hash |
|---|---:|
| `g_textIndianNoHelp` | `4A8EF73F` |
| `g_textIndianNoRisk` | `4F991767` |
| `g_textIndianCruel` | `CC603748` |
| `g_textAbbotNoHelp` | `B26A423B` |
| `g_textPirateHunter` | `EC07CDB5` |
| `g_textHavenPlunder` | `322CC70B` |
| `g_textCaptainGrudge` | `14F2B6ED` |
| `g_textMerchantEnemy` | `9B5BBFE5` |
| `g_textMerchantVillain` | `A0C747A1` |

None of these nine phrases has a matching entry in the Russian static or dynamic TSV catalogue at this baseline. Lookup is by the full expanded source phrase, not by substring. When no Russian catalogue entry exists, the expanded English source phrase is retained. There is no technical obstacle to migrating the ASCII literals as UTF-8. Russian catalogue translations are deferred outside this migration; the current English-source fallback remains unchanged and can be reviewed later as a separate localization task.

### Consumer map

| Consumer | Refusal symbols / behavior | Important branch conditions |
|---|---|---|
| `TownLeaders.cpp` — `SpeakToIndianChief` | IndianNoHelp, IndianNoRisk, IndianCruel | Requires Indian relations, no escort/attack mission and no cooldown. Artifact 0 → NoHelp; positive artifact below the required level → NoRisk; artifact at/above the required level with Indian favor below 0 → Cruel. Refusal sets `CF_Cooldown`. |
| `TownLeaders.cpp` — `SpeakToAbbot` | AbbotNoHelp | Jesuit relations and no Jesuit artifact. Refusal sets `CF_Cooldown`. |
| `TownLeaders.cpp` — `SpeakToPirateCaptain` | PirateHunter or HavenPlunder | Only the no-active-captain branch (`captain == -1`), with no cooldown and pirate-haven relations; favor below `HAVEN_HOSTILE_FAVOR_BELOW` selects PirateHunter, otherwise favor below `HAVEN_RAID_FAVOR` selects HavenPlunder. This response does not set cooldown. HavenPlunder is a low-favor, non-hostile response to the raid offer, not merely another hostile refusal. |
| `TownMenu.cpp` — `VisitMerchant` | IndianNoHelp / IndianCruel; PirateHunter / CaptainGrudge; MerchantEnemy / MerchantVillain | `WillCityTradeWithPlayer` decides eligibility only; `VisitMerchant` chooses and displays the phrase. Indian NoRisk is not used in this path. For pirate havens, a non-hostile player gets CaptainGrudge only when `HasHavenCaptainGrudge(cityIndex)` is true; otherwise trade is allowed. |
| `TownMenu.cpp` — Spanish heretic fallback | Separate literal, not one of the nine refusal constants | When the Spanish eligibility predicate rejects a non-Spanish player, the refusal-constant selector deliberately does not assign one of the generic merchant constants; the heretic fallback is used. `@NATIONALITY` receives `g_player.allegiance`. |
| `Shipwright.cpp` — `Shipwright::Run` | PirateHunter or CaptainGrudge | Pirate-haven branch is guarded by `if constexpr (!FormatterPackage3A::Headless)`. PirateHunter wins below the hostile-favor threshold; otherwise CaptainGrudge requires the pure `HasHavenCaptainGrudge` predicate. Both current source keys are absent from RU catalogues; see [the focused refusal audit](../../docs/formatter-package-3-shipwright-refusal-audit.md). |
| `Tavern.cpp` — `VisitTavern` | PirateHunter | Pirate-haven relations, pirate nation, and favor below `HAVEN_HOSTILE_FAVOR_BELOW`; refusal is shown and the function returns. |

The active-captain branch of `SpeakToPirateCaptain` does not use `g_textCaptainGrudge`. When `TPF_PlayerGotTreasure` is set, it uses the separate literal `You'll soon regret stealing my buried treasure.`. This distinction is retained as a control in scenario L6.

## 2. Token dependency matrix

The matrix captures the tokens crossing the scoped consumers. Index values are list indices, not preformatted strings; `NameRecord` values require the explicit name bridge when used by the UTF-8 formatter.

| Token | Russian `text.ini` type / contract | Producer argument | Domain / notes | Scoped consumers |
|---|---|---|---|---|
| `@CITYNAME` | `__PER` | `g_cityNames[cityIndex]` (`NameRecord`) | `[0, CITY_COUNT)`; `GameGlobals.h` declares `g_cityNames[CITY_COUNT]`. | TownLeaders, TownGossip, TownMenu::VisitTown, Tavern |
| `@TOP10` | `__MALE` | `g_topPirateNames[pirate]` (`NameRecord`) | Producer-specific checks are complete: TownGossip's valid top-pirate `VillainQuest::villain`, TownMenu::VisitTown's `pirateHere`, Tavern's top-pirate quest / barmaid loop / buried-treasure map field, and TownLeaders all resolve independently to `[1, TOP_PIRATE_COUNT)` (1..9). Consumer-side lower-bound guards are absent on quest-enum paths; see [the source-bound audit](../../docs/formatter-package-3c-top10-bounds-audit.md) for producer evidence and malformed-state limits. | TownLeaders, TownGossip, TownMenu::VisitTown, Tavern |
| `@NATIONALITY` | `__VAR`, 8 entries | Integer list index; M5 uses `(int)g_player.allegiance`; other uses include city nation. | Index into the nation-name list. Do not substitute the merchant's nation for the M5 player-allegiance argument. | TownLeaders, TownMenu |
| `@RANK` | `__VAR`, 10 entries | Promotion/rank integer, including `(unsigned char)g_player.promotions[nation]` | Rank enum index. | TownLeaders, TownMenu |
| `@ORDINAL` | `__VAR`, 12 entries | Pirate ordinal integer | Ordinal list index. | TownLeaders |
| `@PROP1`, `@PROP2`, `@PROP3` | `__VAR` linked lists | `items[i]` / `item`, integer special-item indices | TownLeaders producer domain `[0, SPECIAL_ITEM_COUNT)`. The link declarations also include `APROP1`, `APROP2`, `RAREPROP1`, and `RAREPROP2` as linked siblings in the same permutation family. Tavern property-dialog consumers are outside this report's scope. | TownLeaders; Tavern sibling consumers explicitly out of scope |
| `@UPGRADE` / `@UPGRADED` | Two `__VAR` lists, eight values each; reciprocal `Link` metadata | Zero-based upgrade bit index (not the enum bitmask) | Alignment is confirmed for normal indices `[0, 8)`: enum order matches both Russian value lists. TownGossip and Shipwright pass the same index to both tokens; VillainQuests consumes `@UPGRADE` alone. TownMenu::VisitShipwright supplies the Shipwright index. `LoadTokens()` does not enforce `Link`; see [the focused audit](../../docs/formatter-package-3c-upgrade-token-alignment-audit.md). | TownGossip, Shipwright, VillainQuests |
| `@ITEM` | `__VAR`, seven catalogue values | `good`, integer list index | Actual TownGossip producer iterates `GT_Luxuries` through `GT_Sugar`, inclusive. This narrower producer domain is distinct from the seven-value catalogue; do not assert `[0, GOOD_COUNT)`. | TownGossip |
| `@PCNAME` | `__MALE` | `g_playerName` (`NameRecord`) | Name-bearing value; no list-index domain. | TownLeaders |

### Token-source notes

- `@CITYNAME`'s array bound and `@PCNAME`'s `__MALE` type are baseline facts, not unresolved questions.
- `[ITEM]` in `localization/ru/text.ini` declares `Type = __VAR` and seven values. The producer's observed domain is `[GT_Luxuries, GT_Sugar]`, inclusive.
- `UPGRADE` and `UPGRADED` each contain eight ordered values. Their reciprocal `Link` keys document the intended pair but are not read or validated by `TextFormatter::LoadTokens()`. Value order is the actual runtime pairing contract.
- `@UPGRADE` has an additional direct consumer in `src/quest/VillainQuests.cpp`, beyond the TownGossip / Shipwright pair shown in the initial scoped map. It passes a zero-based bit position; see the focused alignment report.
- `PROP1` / `PROP2` / `PROP3` link declarations include `APROP1`, `APROP2`, `RAREPROP1`, and `RAREPROP2`. Their existence as linked siblings is recorded even though their Tavern property-dialog consumers are excluded from this scoped matrix.

## 3. Current formatter paths and fallback boundary

| Consumer | Current path at baseline | Cross-cutting consequence |
|---|---|---|
| TownLeaders refusal paths | Legacy formatter | Candidate migration must stage and publish the complete logical text chain. |
| TownGossip | Legacy formatter; accepted UTF-8 test target is separately documented | The accepted TownGossip audit and test proposal remain authoritative; no re-audit is implied here. |
| TownMenu::VisitTown | Existing UTF-8 staging/publication path with legacy fallback | This does not migrate the separate `VisitMerchant` refusal path. |
| TownMenu::VisitMerchant | Legacy formatter | M1–M5 cover this caller, not merely its eligibility predicate. |
| Shipwright labels/prompts | Package 3A paths exist | Pirate-haven refusal is a separate dynamic literal path. It is a UTF-8 candidate through `TryFormatUtf8LiteralToBuffer()` on Russian when `g_bTalkLikeAPirateDay` is false, with legacy fallback otherwise; its branch is compiled out in Headless mode. The helper/harness design is documented separately. |
| Tavern | Legacy formatter for the scoped refusal and other audited consumers | PirateHunter refusal remains legacy. |

`FormatUtf8Literal` performs exact literal lookup and retains its source literal on a miss. `FormatUtf8` expands indexed arguments, constructs the legacy-compatible expanded lookup key and falls back to the expanded source text when no UTF-8 catalogue entry is found. `Utf8FormatBuffer` helpers stage output and publish only after successful formatting/copy; append validates the current prefix. Consumer migration must preserve whole-chain fallback rather than mixing a UTF-8 prefix with a legacy suffix.

## 4. Rendering and buffer conclusions

- `WordWrap(width, indent)` uses a code-point-aware UTF-8 path for valid multibyte input. The second parameter is indentation, not flags.
- The legacy font path auto-detects valid multibyte UTF-8; Unicode fonts use UTF-8.
- The modern MessageBox path consumes UTF-8 text and saves/restores its working text through a local `savedText` value. It does not use `g_savedStrBuffer` for this preservation.
- Where production callers invoke `WordWrap` before `ShowMessageBox`, a stub capturing `g_strBuffer` at MessageBox entry must assert the byte-exact post-wrap result, not the unwrapped source literal.
- The TownMenu Spanish heretic fallback does not call `WordWrap` in `VisitMerchant`; real `ShowMessageBox` wraps internally. A MessageBox-entry stub therefore observes the expanded but unwrapped input and cannot prove final rendered line layout.
- W1 tests `WordWrap(width, indent)` in isolation. It asserts valid UTF-8 and code-point-safe wrapping only; it makes no claim about CP1251 restoration or MessageBox behavior.

## 5. Proposed scenario matrix

These are proposed production-linked scenarios, not tests already executed.

### TownLeaders

| ID | Production entry / scenario | Essential conditions | Assertion at external MessageBox boundary |
|---|---|---|---|
| L1 | `SpeakToIndianChief`, no artifact | Indian relations; no escort/attack mission; no cooldown; artifact 0 | Exact `WordWrap(32, 0)` result from IndianNoHelp; cooldown set. |
| L2 | `SpeakToIndianChief`, insufficient artifact | Same shared outer gates; `0 < artifact < s_chiefRaidArtifactLevel` | Exact `WordWrap(32, 0)` result from IndianNoRisk; cooldown set. |
| L3 | `SpeakToIndianChief`, negative Indian favor | Same shared outer gates; artifact at/above required level; Indian favor < 0 | Exact `WordWrap(32, 0)` result from IndianCruel; cooldown set. |
| L4 | `SpeakToPirateCaptain`, hostile haven favor | No active captain (`captain == -1`); no cooldown; haven relations; favor below hostile threshold | Exact `WordWrap(48, 0)` result from PirateHunter; refusal does not set cooldown. |
| L5 | `SpeakToPirateCaptain`, low but non-hostile favor | No active captain; no cooldown; haven relations; favor at/above hostile threshold but below raid threshold | Exact `WordWrap(48, 0)` result from HavenPlunder; refusal does not set cooldown. |
| L6 | Active-captain control | Active top pirate based in city (`captain != -1`) | Relation-refusal branch is not selected; neither PirateHunter nor HavenPlunder is emitted. Optional treasure-grudge branch asserts the separate active-captain literal, not `g_textCaptainGrudge`. |
| L7 | `SpeakToAbbot`, no artifact | Jesuit relations; no Jesuit artifact; no cooldown | Exact `WordWrap(48, 0)` result from AbbotNoHelp; cooldown set. |

Shared L1–L3 outer gates are each explicit: `g_bIndianRelations == true`, `g_cities[cityIndex].escortOrAttackMission == 0`, and no `CF_Cooldown`.

### TownMenu

`WillCityTradeWithPlayer` decides eligibility; each M scenario must exercise the real `VisitMerchant(cityIndex)` path and assert the selected/displayed output.

| ID | Scenario | Essential conditions | Assertion at MessageBox entry |
|---|---|---|---|
| M1 | Enemy-of-King merchant | Enemy-merchants refusal enabled; qualifying European merchant nation; enemy predicate true; either the rank threshold term or bad-standing term makes the merchant refuse; wealth/population expression > 25; not a settlement | Exact `WordWrap(48, 0)` output from MerchantEnemy. |
| M2 | Villain in bad standing | Enemy predicate false; enemy-merchants refusal enabled; local/player favor sum below `disguise * -5`; wealth/population expression > 25; not a settlement | Exact `WordWrap(48, 0)` output from MerchantVillain. |
| M3 | Indian refusal variants | Indian relations; Indian village; `WillCityTradeWithPlayer == false`. No artifact → NoHelp; artifact nonzero and Indian favor < 0 → Cruel. TownMenu does not select NoRisk. | Exact `WordWrap(48, 0)` output for the selected constant. |
| M4 | Pirate-haven refusal variants | Haven relations; pirate haven; `WillCityTradeWithPlayer == false`. Favor below hostile threshold → PirateHunter; otherwise CaptainGrudge requires `HasHavenCaptainGrudge(cityIndex)`. Non-hostile with no grudge is a trade-allowed control. | Exact `WordWrap(48, 0)` output for the selected constant. |
| M5 | Spanish heretic fallback | Spanish nation; player allegiance non-Spanish; either Spanish promotion threshold or Spanish local/player favor condition rejects trade; wealth/population expression > 25; not a settlement. This rule is not gated by `g_bEnemyMerchantsRefuse`. | Expanded but unwrapped heretic phrase at MessageBox entry; `@NATIONALITY` argument is `g_player.allegiance`. Does not assert final MessageBox line layout. |

The exact Spanish predicate in M5 is:
`stats.nation == NAT_Spanish`; `g_player.allegiance != NAT_Spanish`; `disguise = g_player.specialItems[IT_Disguise]`; either `(unsigned char)g_player.promotions[NAT_Spanish] <= -disguise` or `g_cities[cityIndex].playerFavor + g_player.favorWithNations[NAT_Spanish] < disguise * -5`; `stats.wealthLevel / 5 + stats.populationLevel > 25`; and `stats.type != CT_Settlement`.

### Word wrapping

| ID | Real entry point | Assertion |
|---|---|---|
| W1 | `WordWrap(width, indent)` in real `src/core/TextWrap.cpp` | Output remains valid UTF-8; no code point is split; line breaks obey the requested code-point width. |

## 6. Translation-unit and stub coverage

| Translation unit / boundary | Proposed coverage |
|---|---|
| `TownLeaders.cpp` | Real production TU for L1–L7. File-local `ShowLeaderBox`, `ShowDaughterBox`, `ShowPirateCaptainBox`, and `PirateCaptainSays` are static/inline and exercised, not externally stubbed. |
| `TownMenu.cpp` | Real production TU for M1–M5. |
| `Challenge.cpp` | Real source of the refusal constant definitions; include in an integration target or supply only the necessary narrow state/data boundary according to linkage. |
| `TextFormat.cpp` / `StringTable.cpp` | Real formatter and catalogue lookup implementation for integration tests. |
| `TextWrap.cpp` | Real source for L/M wrapping and W1. |
| `TownScene.cpp` | Do not compile for the formatter-only target. Stub `BeginLeaderScene`, `UpdateLeaderScene` and `EndLeaderScene`; the full TU owns model/texture/light/camera scene setup outside the L1–L7 text contract. |
| `PirateCaptainEncounter.cpp` | Do not compile for the formatter-only target. Stub Begin/Draw/End and globals; L4/L5 additionally require a non-null test `g_spPirateCaptain` because `PirateCaptainSays()` reads its animation duration before MessageBox. |
| `Shipwright.cpp` | A separate refusal-only target must compile this real TU with `PIRATES_MODERN` and `Headless == false`, but must not construct `Shipwright` or call full `Run()`. Extract the refusal branch into a production helper and test it through a narrow test wrapper; this avoids `Open()` and renderer setup. |
| `Tavern.cpp` | Explicitly excluded from this scenario matrix; its refusal consumer is recorded in the dependency map. |
| `TownGossip.cpp` | Covered by the already accepted `town_gossip_utf8_check` proposal/report. No duplicate TownGossip audit is implied here. |

External UI boundaries such as `ShowMessageBox`, audio operations and message-picture setup may be narrowly stubbed. The scene-helper linkage decision is resolved: compile real `TownLeaders.cpp`, but stub TownScene and PirateCaptainEncounter entry/update/draw/exit functions; for L4/L5 create a non-null test `SceneModel` and stub its `GetAnimation()` so the caller's inline animation-duration read is safe. See [the focused scene-helper harness audit](../../docs/formatter-package-3c-scene-helper-harness-audit.md). Tests must list the actual compiled production TUs and every stubbed external boundary; a source file whose relevant `if constexpr` branch is compiled out is not caller coverage.

## 7. Explicitly out of scope

- The accepted TownLeaders operation-level audit and accepted TownGossip operation-level audit are not reopened.
- Tavern property-dialog token consumers `APROP1`, `APROP2`, `RAREPROP1`, and `RAREPROP2` are acknowledged as linked siblings but are outside this scoped token/consumer matrix.
- This record does not authorize or implement any formatter migration, test target, catalogue translation, save-format change, global String/WideString change, or runtime behavior change.

## 8. Remaining open items

### Analyst evidence checks
- Confirmed: TownGossip, TownMenu::VisitTown and Tavern each independently produce rival-pirate `@TOP10` indices in `[1, TOP_PIRATE_COUNT)` (1..9). The producer traces and the invalid/malformed-state caveat are recorded in [the focused audit](../../docs/formatter-package-3c-top10-bounds-audit.md).
- Resolved: the eight `UPGRADE` / `UPGRADED` entries align by index 0..7 with the eight `eShipUpgrades` bit positions for ordinary stock-game state. The full producer/consumer trace, `Link` non-enforcement and malformed-mask caveat are recorded in [the focused audit](../../docs/formatter-package-3c-upgrade-token-alignment-audit.md).

### Harness decisions
- Resolved: use narrow scene-helper stubs rather than compile `TownScene.cpp` or `PirateCaptainEncounter.cpp`. The pirate-captain stub must supply a non-null test model for the `PirateCaptainSays()` duration read; full rationale and stub contract are in [the focused harness audit](../../docs/formatter-package-3c-scene-helper-harness-audit.md).
- A dedicated Shipwright refusal test must compile with `PIRATES_MODERN` and `FormatterPackage3A::Headless == false`, but simply removing the test macro from the existing target is unsafe: the normal constructor opens the full scene and runs the interactive loop. Extract the branch into a helper and test that helper directly through a test-only wrapper, without constructing `Shipwright`; details in [the focused refusal harness audit](../../docs/formatter-package-3c-shipwright-refusal-harness-audit.md).

### Localization scope boundary
- Russian translations for the nine shared refusal literals are deferred outside the UTF-8 migration. Do not add catalogue entries in formatter migration PRs; keep the current English-source fallback unchanged. A separate localization task may review wording and coverage after the technical migration. The Shipwright refusal audit confirms its two exact source keys are absent.

## 9. Evidence and implementation status

- Source baseline facts are distinguished from resolved token/index contracts, the resolved scene-helper harness boundary, remaining harness decisions and owner/product decisions. The `@TOP10` producer-bound check, `@UPGRADE` / `@UPGRADED` semantic alignment, TownLeaders scene-helper linkage, and Shipwright refusal-only test-harness design are resolved on paper. Both separately scoped residual messages now have read-only UTF-8 candidate dispositions; their implementation and test targets remain unbuilt. Russian refusal translations are outside the UTF-8 migration and remain deferred; the current English-source fallback is unchanged.
- TownLeaders and TownGossip operation-level audits remain accepted and closed.
- The cross-cutting dependency and proposed test matrix is accepted analytically.
- No runtime tests described here are claimed as executed; scenario rows and new integration seams remain proposals.
- No source code, tests, assets, configuration, or runtime behavior was changed by this audit.
- Package 3 read-only analyses are reconciled in the consolidated closeout. Package 3C–3F and residual implementation/tests remain unimplemented; explicit owner authorization is still required.
