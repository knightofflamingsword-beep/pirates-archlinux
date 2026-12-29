> **Project record — 2026-12-29.** Reviewed and registered as a read-only Linux/Arch audit. The pinned baseline remains `ebd8bb9767d6d44934faae91ae3205a4ab5ef91b`; the report's verified source blob is `bc4b0afbc11695c0969f6bd7d455d53a2098b1ef` (46,610 bytes, 983 lines).
>
> **Counting rule.** The 49 figure is the lexical source-call-site inventory (36 `SetText` + 13 `AppendText`). VQ-42 and VQ-43 are mutually exclusive Modern/Matching preprocessor alternatives; both source sites remain in the static inventory, but only one executes in a given build. The historical Package 3 denominator remains 325 and is not modified by this new `src/quest/` consumer.
>
> **Revision 2 status.** Current main 40bdef0aa5447ada927070a808b34df5954dbf8b was independently revalidated and the source blob is unchanged. Five function caller paths and the summary buffer/reset contract are now resolved; VQ-42/VQ-43 and NPC ship-name provenance are resolved. Exhaustive catalogue membership remains unobserved, and the VQ-49 caller location plus two latent runtime-reachability questions remain open (the VQ-49 item is non-blocking). This record remains read-only: proposed tests are not executed and implementation is not authorized. See the Revision 2 closeout below.

---

# Read-only UTF-8 migration audit — `src/quest/VillainQuests.cpp` (VillainQuests)

**Repository:** `knightofflamingsword-beep/pirates-archlinux` · **Baseline:** `ebd8bb9767d6d44934faae91ae3205a4ab5ef91b` · **Audited blob:** `bc4b0afbc11695c0969f6bd7d455d53a2098b1ef`
**Platform scope:** Linux/Arch only · **Mode:** read-only analysis; no source, tests, docs, resources, branches, commits or PRs were created or modified. This report is submitted for owner review before any implementation.

**Baseline verification (performed):** the full file was reconstructed from the pinned commit and re-hashed with the Git blob formula. Result: SHA-1 `bc4b0afbc11695c0969f6bd7d455d53a2098b1ef`, **46,610 bytes, 983 lines** — byte-identical to the GitHub blob API record (`size: 46610`). All line numbers below are therefore exact for the stated baseline. A lexical scan of the verified text counts **exactly 49 formatter operations: 36 `SetText` + 13 `AppendText`**, matching the task inventory.

**Evidence key:** **[C]** = confirmed by reading production source at the baseline; **[D]** = confirmed by an accepted in-repo audit/ledger document; **[U]** = unverified / assumption / trace item (explicitly flagged). Accepted Package 3 audits were not reopened; the open PRs (#177–#179) are unrelated and untouched.

**Census status [D]:** the historical Package 3 census is 325 operations across seven `src/town/` files (`docs/formatter-package-3-inventory.md` §2). `VillainQuests.cpp` is not in it, and it is also not in the merged outside-census set (TreasureMaps 5, MapFeatures 22, EventLog 75; `docs/formatter-migration-roadmap.md` §3). This audit therefore adds a **new, separately accounted 49-operation consumer**; the 325 denominator must not change.

---

## 1. Complete inventory of all 49 formatter operations

All calls are on the global `PiratesTextFormatter g_textFormatter` (`src/core/TextFormat.cpp`). "Literal" is the exact concatenated source string (adjacent C string literals joined; `\n` is a real newline escape in the source). Token kinds are from the pinned English `Assets/Pak/text.ini` (resources gitlink `9670b872…`) and `localization/ru/text.ini`, which agree **[C]**.

### Group H — quest hints, `GetVillainQuestInfo(int questIndex, int pirateOrdinal)` (L220–407)

Selection context for every H operation: one hint bit drawn by `rand() % 7` (see §4); `g_strBuffer[0]='\0'` before the switch; the case bodies below run only after their guard passes.

| ID | Line | Op | Branch guard | Literal | Tokens → arguments (in source order) |
|---|---|---|---|---|---|
| VQ-01 | 243 | SetText | `VQF_ShipNameKnown`, `villain >= V_Mendoza` | `@PCNAME, you may be interested to know that @EVILNAME sails in the @NATIONALITY @SHIPTYPE '@SHIPNAME'.\n` | PCNAME→`g_playerName` (NameRecord); EVILNAME→`g_evilNames[villain - V_Mendoza]` (NameRecord); NATIONALITY→`villainShip.nation` (short); SHIPTYPE→`villainShip.type` (short); SHIPNAME→`g_sTmpShipName` (NameRecord) |
| VQ-02 | 248 | SetText | same, `villain >= V_Chatterly` | `@PCNAME, you may be interested to know that Mr. @NPCNAME sails in the @NATIONALITY @SHIPTYPE '@SHIPNAME'.\n` | PCNAME→`g_playerName`; NPCNAME→`g_criminalNames[villain - V_Chatterly]` (NameRecord); NATIONALITY→`villainShip.nation`; SHIPTYPE→`villainShip.type`; SHIPNAME→`g_sTmpShipName` |
| VQ-03 | 254 | SetText | same, top pirate, `pirateOrdinal != -1` | `@PCNAME, you may be interested in some information about the @ORDINAL most notorious pirate @TOP10:` | PCNAME→`g_playerName`; ORDINAL→`pirateOrdinal` (int param); TOP10→`g_topPirateNames[villain]` (NameRecord). **No trailing newline** |
| VQ-04 | 258 | SetText | same, top pirate, `pirateOrdinal == -1` | `@PCNAME, you may be interested in some information about @TOP10:` | PCNAME→`g_playerName`; TOP10→`g_topPirateNames[villain]`. **No trailing newline** |
| VQ-05 | 261 | AppendText | always after VQ-03/04 | ` @TOP10 sails in the Pirate @SHIPTYPE '@SHIPNAME'.\n` | TOP10→`g_topPirateNames[quest.villain]`; SHIPTYPE→`villainShip.type`; SHIPNAME→`g_sTmpShipName`. **Leading space, trailing `\n`** |
| VQ-06 | 281 | SetText | `VQF_ShipUpgradeKnown`, `upgrades != 0`, `villain >= V_Mendoza` | `@PCNAME, you may be interested to know that @EVILNAME's ship has been upgraded with @UPGRADE.\n` | PCNAME→`g_playerName`; EVILNAME→`g_evilNames[villain - V_Mendoza]`; UPGRADE→`upgrade` (int, first set bit 0..7) |
| VQ-07 | 285 | SetText | same, `villain >= V_Chatterly` | `@PCNAME, you may be interested to know that Mr. @NPCNAME's ship has been upgraded with @UPGRADE.\n` | PCNAME→`g_playerName`; NPCNAME→`g_criminalNames[villain - V_Chatterly]`; UPGRADE→`upgrade` |
| VQ-08 | 289 | SetText | same, top pirate, `pirateOrdinal != -1` | `@PCNAME, you may be interested to know that the @ORDINAL most notorious pirate @TOP10's ship has been upgraded with @UPGRADE.\n` | PCNAME→`g_playerName`; ORDINAL→`pirateOrdinal`; TOP10→`g_topPirateNames[villain]`; UPGRADE→`upgrade` |
| VQ-09 | 293 | SetText | same, top pirate, else | `@PCNAME, you may be interested to know that @TOP10's ship has been upgraded with @UPGRADE.\n` | PCNAME→`g_playerName`; TOP10→`g_topPirateNames[villain]`; UPGRADE→`upgrade` |
| VQ-10 | 298 | SetText | `upgrades == 0`, `villain >= V_Mendoza` | `@PCNAME, you may be interested to know that @EVILNAME's ship has no special upgrades.\n` | PCNAME→`g_playerName`; EVILNAME→`g_evilNames[villain - V_Mendoza]` |
| VQ-11 | 302 | SetText | `upgrades == 0`, `villain >= V_Chatterly` | `@PCNAME, you may be interested to know that Mr. @NPCNAME's ship has no special upgrades.\n` | PCNAME→`g_playerName`; NPCNAME→`g_criminalNames[villain - V_Chatterly]` |
| VQ-12 | 306 | SetText | `upgrades == 0`, top pirate, `pirateOrdinal != -1` | `@PCNAME, you may be interested to know that the @ORDINAL most notorious pirate @TOP10's ship has no special upgrades.\n` | PCNAME→`g_playerName`; ORDINAL→`pirateOrdinal`; TOP10→`g_topPirateNames[villain]` |
| VQ-13 | 310 | SetText | `upgrades == 0`, top pirate, else | `@PCNAME, you may be interested to know that @TOP10's ship has no special upgrades.\n` | PCNAME→`g_playerName`; TOP10→`g_topPirateNames[villain]` |
| VQ-14 | 325 | SetText | `VQF_BaseCityKnown`, `villain >= V_Mendoza` | `@PCNAME, you may be interested to know that @EVILNAME is based in the city of @CITYNAME.\n` | PCNAME→`g_playerName`; EVILNAME→`g_evilNames[villain - V_Mendoza]`; CITYNAME→`g_cityNames[city]`, `city = quest.baseCity` |
| VQ-15 | 329 | SetText | same, `villain >= V_Chatterly` | `@PCNAME, you may be interested to know that Mr. @NPCNAME is based in the city of @CITYNAME.\n` | PCNAME→`g_playerName`; NPCNAME→`g_criminalNames[villain - V_Chatterly]`; CITYNAME→`g_cityNames[city]` |
| VQ-16 | 333 | SetText | same, top pirate, `pirateOrdinal != -1` | `@PCNAME, you may be interested to know that the @ORDINAL most notorious pirate @TOP10 is based in the city of @CITYNAME.\n` | PCNAME→`g_playerName`; ORDINAL→`pirateOrdinal`; TOP10→`g_topPirateNames[villain]`; CITYNAME→`g_cityNames[city]` |
| VQ-17 | 337 | SetText | same, top pirate, else | `@PCNAME, you may be interested to know that @TOP10 is based in the city of @CITYNAME.\n` | PCNAME→`g_playerName`; TOP10→`g_topPirateNames[villain]`; CITYNAME→`g_cityNames[city]` |
| VQ-18 | 352 | SetText | `VQF_SpecialMoveKnown`, `villain >= V_Mendoza` | `@PCNAME, you may be interested to know that @EVILNAME has a lightning-quick @DUELINGSKILL dueling skill.\n` | PCNAME→`g_playerName`; EVILNAME→`g_evilNames[villain - V_Mendoza]`; DUELINGSKILL→`quest.specialMove` (short) |
| VQ-19 | 356 | SetText | same, `villain >= V_Chatterly` | `@PCNAME, you may be interested to know that Mr. @NPCNAME has a lightning-quick @DUELINGSKILL dueling skill.\n` | PCNAME→`g_playerName`; NPCNAME→`g_criminalNames[villain - V_Chatterly]`; DUELINGSKILL→`quest.specialMove` |
| VQ-20 | 360 | SetText | same, top pirate, `pirateOrdinal != -1` | `@PCNAME, you may be interested to know that the @ORDINAL most notorious pirate @TOP10 has a lightning-quick @DUELINGSKILL dueling skill.\n` | PCNAME→`g_playerName`; ORDINAL→`pirateOrdinal`; TOP10→`g_topPirateNames[villain]`; DUELINGSKILL→`quest.specialMove` |
| VQ-21 | 364 | SetText | same, top pirate, else | `@PCNAME, you may be interested to know that @TOP10 has a lightning-quick @DUELINGSKILL dueling skill.\n` | PCNAME→`g_playerName`; TOP10→`g_topPirateNames[villain]`; DUELINGSKILL→`quest.specialMove` |
| VQ-22 | 381 | SetText | `VQF_HideoutLocationKnown`, `villain >= V_Mendoza` | `@PCNAME, you may be interested to know that @EVILNAME has a hideout near the city of @CITYNAME.\n` | PCNAME→`g_playerName`; EVILNAME→`g_evilNames[villain - V_Mendoza]`; CITYNAME→`g_cityNames[city]`, `city = GetClosestCity(quest.hideoutXPosLo, quest.hideoutYPosLo, ALL_NATIONS, ANY_DISTANCE, CF_Invisible\|CF_NoHarbour\|CF_Inland)` |
| VQ-23 | 385 | SetText | same, `villain >= V_Chatterly` | `@PCNAME, you may be interested to know that Mr. @NPCNAME has a hideout near the city of @CITYNAME.\n` | PCNAME→`g_playerName`; NPCNAME→`g_criminalNames[villain - V_Chatterly]`; CITYNAME→`g_cityNames[city]` (same `GetClosestCity`) |
| VQ-24 | 389 | SetText | same, top pirate, `pirateOrdinal != -1` | `@PCNAME, you may be interested to know that the @ORDINAL most notorious pirate @TOP10 has a hideout near the city of @CITYNAME.\n` | PCNAME→`g_playerName`; ORDINAL→`pirateOrdinal`; TOP10→`g_topPirateNames[villain]`; CITYNAME→`g_cityNames[city]` |
| VQ-25 | 393 | SetText | same, top pirate, else | `@PCNAME, you may be interested to know that @TOP10 has a hideout near the city of @CITYNAME.\n` | PCNAME→`g_playerName`; TOP10→`g_topPirateNames[villain]`; CITYNAME→`g_cityNames[city]` |

### Group S — quest summaries, `SummarizeVillainQuest(int questIndex)` (L409–433)

All six are **AppendText with no local SetText** — the caller owns buffer reset (see §2.2).

| ID | Line | Op | `quest.type` | Literal | Tokens → arguments |
|---|---|---|---|---|---|
| VQ-26 | 414 | AppendText | `VQ_HuntPirate` (6) | `@ORDINAL ranked pirate` | ORDINAL→`g_topPirates[quest.villain].ordinal` (short) |
| VQ-27 | 417 | AppendText | `VQ_ApprehendCriminal` (30) | `Wanted Criminal` | — (literal) |
| VQ-28 | 420 | AppendText | `VQ_HuntMendoza` (41) | `Kidnapped the Governor of @CITYNAME's Daughter` | CITYNAME→`g_cityNames[g_missions[quest.missionIndex].city]` |
| VQ-29 | 424 | AppendText | `VQ_HuntRaymondo` (40) | `Has information regarding your lost @RELATIVE` | RELATIVE→`g_player.nRelativesFound` (short) |
| VQ-30 | 427 | AppendText | `VQ_HuntMontalban` (42) | `Evil villain who wronged your family` | — |
| VQ-31 | 430 | AppendText | `default` | `Evil Spaniard` | — |

### Group Q — summary screen, `RunVillainQuestSummary` / `ShowVillainQuestSummary` (L577–905; `PIRATES_MODERN` page variant shares the body)

| ID | Line | Op | Branch | Literal | Tokens → arguments |
|---|---|---|---|---|---|
| VQ-32 | 660 | SetText | `villain >= V_Mendoza` | `@EVILNAME` | EVILNAME→`g_evilNames[villain - V_Mendoza]` |
| VQ-33 | 662 | SetText | `villain >= V_Chatterly` | `Mr. @CHAR. @NPCNAME` | CHAR→`(char)('A' + quest.missionIndex % s_villainCriminalLetters)` (char, 26-letter wrap); NPCNAME→`g_criminalNames[villain - V_Chatterly]` |
| VQ-34 | 665 | SetText | else (top pirate) | `@TOP10` | TOP10→`g_topPirateNames[villain]` |
| VQ-35 | 673 | AppendText | `(flags & VQF_BaseCityKnown) && baseCity != -1` | `Home port: @CITYNAME` | CITYNAME→`g_cityNames[quest.baseCity]` |
| VQ-36 | 678 | AppendText | `(flags & VQF_SpecialMoveKnown) && specialMove != -1` | `Special dueling skill: @DUELINGSKILL` | DUELINGSKILL→`quest.specialMove` |
| VQ-37 | 684 | AppendText | last-location known, `startingCity == destinationCity`, recent | `Last seen in @CITYNAME.` | CITYNAME→`g_cityNames[quest.destinationCity]` |
| VQ-38 | 686 | AppendText | same city, not recent | `Last seen in @CITYNAME, @NUM months ago.` | CITYNAME→`g_cityNames[quest.destinationCity]`; NUM→`(g_elapsedGameTicks - quest.lastSeenTime) / TICKS_PER_MONTH` (int) |
| VQ-39 | 691 | AppendText | traveling, recent | `Last seen traveling from @CITYNAME to @CITYNAME.` | CITYNAME→`g_cityNames[quest.startingCity]`; CITYNAME→`g_cityNames[quest.destinationCity]` |
| VQ-40 | 694 | AppendText | traveling, not recent | `Last seen traveling from @CITYNAME to @CITYNAME, @NUM months ago.` | CITYNAME→`g_cityNames[quest.startingCity]`; CITYNAME→`g_cityNames[quest.destinationCity]`; NUM→months (int, as VQ-38) |
| VQ-41 | 714 | SetText | `shipIndex > 0`, `type != ST_None`, `flags & VQF_ShipNameKnown` | `Sails on the @SHIPTYPE: '@SHIPNAME'` | SHIPTYPE→`villainShip.type`; SHIPNAME→`g_sTmpShipName` |
| VQ-42 | 733 | SetText | upgrade loop, `PIRATES_MODERN` branch | `@UPGRADE` | UPGRADE→`upgrade` (int 0..7, each set bit of `villainShip.upgrades`) |
| VQ-43 | 738 | SetText | upgrade loop, `#else` (matching) branch | `@UPGRADE` | UPGRADE→`upgrade` (same loop; VQ-42/43 are one logical operation per build) |
| VQ-44 | 783 | SetText | page mode, hover `PAUSE_MENU_PAGE_BUTTONS` | `Previous` | — |
| VQ-45 | 787 | SetText | page mode, hover `PAUSE_MENU_PAGE_BUTTONS + 1` | `Next` | — |
| VQ-46 | 816 | SetText | hover `VSR_You` | `You are here.` | — |
| VQ-47 | 821 | SetText | hover `VSR_City` | `@CITYNAME` | CITYNAME→`g_cityNames[mapCity]` |
| VQ-48 | 826 | SetText | hover `VSR_Exit` | `Exit` | — |

### Group D — defeated top pirate, `ShowDefeatedTopPirateAnimation(int topPirate)` (L935–983)

| ID | Line | Op | Branch | Literal | Tokens → arguments |
|---|---|---|---|---|---|
| VQ-49 | 939 | SetText | unconditional | `The sordid career of the @ORDINAL most notorious pirate: @TOP10, has come to an end!\n` | ORDINAL→`g_mostRecentTopPirateDefeatedOrdinal` (int global); TOP10→`g_topPirateNames[topPirate]` (NameRecord) |

**Totals [C]:** H = 24 SetText + 1 AppendText; S = 6 AppendText; Q = 11 SetText + 6 AppendText; D = 1 SetText → **36 + 13 = 49**.

---

## 2. Logical operation and dependency groups

### 2.1 Hint chains (producer: `GetVillainQuestInfo`)
- **Five hint categories, three villain classes.** Classes are partitioned by `eVillain` **[C]** (`GameTypes.h`): top pirates `V_HenryMorgan=1 … V_JackRackham=9` (index `g_topPirateNames[villain]` directly), criminals `V_Chatterly=30 … V_Faulkes=34` (`g_criminalNames[villain - V_Chatterly]`), named villains `V_Mendoza=40, V_Raymondo=41, V_Montalban=42` (`g_evilNames[villain - V_Mendoza]`). The branch order is always `>= V_Mendoza`, then `>= V_Chatterly`, then top pirate; within top pirate, `pirateOrdinal != -1` selects the ordinal variant (VQ-03/08/12/16/20/24) vs. the plain variant.
- **Atomic pair:** VQ-03/04 (SetText, ends `:`) + VQ-05 (AppendText, leading space, ends `\n`) form **one logical message**; the two fragments must never be published separately or mixed across encodings. All other hints are single-SetText complete messages ending `\n`.
- **Upgrade category has a dependency gate:** the case `continue`s (redraws) unless `VQF_ShipNameKnown` is already set; the upgrade named is the **lowest set bit** of `g_ships[quest.targetShip].upgrades` (deterministic scan, not random). `upgrades == 0` selects the "no special upgrades" family (VQ-10..13).
- **Publication boundary:** the function returns; the caller consumes `g_strBuffer`. Return value is `questIndex` iff `g_strBuffer[0] != '\0'`, else 0. The whole hint is the fallback unit.

### 2.2 Summary fragment chain (`SummarizeVillainQuest` + caller)
`SummarizeVillainQuest` is **append-only**; it assumes the caller established the buffer. In `RunVillainQuestSummary` the exact sequence per frame is **[C]**:
1. `g_strBuffer[0] = '\0'` (L670) — raw reset, not a formatter call.
2. `SummarizeVillainQuest(questIndex)` — one of VQ-26..31 appends at position 0.
3. `strcat(g_strBuffer, "\n")` (L672) — **raw** newline append (no formatter hook).
4. If base-city known: VQ-35 + raw `strcat "\n"`; sets `mapCity = quest.baseCity`.
5. If special move known: VQ-36 + raw `strcat "\n"`.
6. If last location known: exactly one of VQ-37/38/39/40 (no trailing raw newline after this block); sets `mapCity = quest.destinationCity` (overrides step 4).
7. `WordWrap(s_villainSummaryDetailsWrap /*52*/, 0)` (L700) — in-place wrap of `g_strBuffer`.
8. `DrawHudText(NULL, g_strBuffer, textX, g_hudHeight/2 - 8, 55, 0xffffffff, HUD_ALIGN_LEFT, -1, 0)` — **the publication/consumption boundary** of the whole details chain.

The complete logical chain is therefore: *summary fragment + `\n` + [home port + `\n`] + [dueling skill + `\n`] + [one last-seen fragment]*, wrapped at 52, drawn once. The raw `strcat` newlines are part of the chain and must be staged as raw literals (the established `AppendRawLiteral` pattern **[D]**, `TavernUtf8Chain.h`), never as formatter operations. Any other caller of `SummarizeVillainQuest` must provide the same reset/append contract — external callers were not fully traced (**[U]**, see §10).

### 2.3 Summary-screen label operations
Each of VQ-32/33/34 (villain name), VQ-41 (ship caption), VQ-42/43 (each upgrade label), VQ-44/45 (page arrows), VQ-46/47/48 (hover markers) is an **independent SetText → immediately following `DrawHudText(NULL, g_strBuffer, …)` pair**. There is no cross-label append dependency; each pair is its own atomic publication unit, re-executed **every frame** of the screen loop. Consequences for migration:
- The chain adapter must publish at each `DrawHudText`, not once per screen (contrast with the dialog consumers of Package 3).
- The villain-name triple (VQ-32/33/34) is drawn at size 99; details at 55 after `WordWrap(52,0)`; ship caption at 99; upgrade labels at 51 with 16-unit row spacing (page mode: two columns of four, `s_villainPageUpgradeRows=4`, column stride 150); marker labels at 51 in `0xffc00000`; Exit at 68; page labels at 67 via the assignment-expression `g_hudTextSize = s_villainPageLabelSize` passed as the size argument (a quirk to preserve; `DrawHudText` resets `g_hudTextSize` to 100 afterwards **[C]**).
- **Non-formatter scratch use of `g_strBuffer`:** before the loop, the ship-flag texture name is built with raw `strcpy(g_strBuffer, "henrymorgan" … "ubervillain")` (L610–645) and consumed by `spShip->SetFlagTexture`. These are ASCII resource identifiers, not text; they must remain raw and must not be routed through any formatter chain. The first name SetText (VQ-32/33/34) overwrites the buffer afterwards.

### 2.4 Defeated-pirate chain
VQ-49 → `WordWrap(s_defeatedPirateWrap /*38*/, 0)` → `text = g_strBuffer` (**copy into a local `String`**, L942) → measurement → repeated draws of `text.m_chars`. The local copy is the lifetime boundary: the parchment is redrawn across `WaitForKey`/`GetInput("Duel")` loops from the local `String`, immune to later `g_strBuffer` rewrites. Fallback unit = SetText + WordWrap + copy, executed once.

---

## 3. Full token / argument type map

### 3.1 Token kinds (confirmed against both catalogues' `text.ini`)

| Token | `Type` | `eTextTokenKind` | Typed UTF-8 argument | Value domain (confirmed) |
|---|---|---|---|---|
| `@PCNAME` | `__MALE` | `TTK_MALE` | `Utf8FormatArgument::Name(text, gender, plural)` | player name record |
| `@TOP10` | `__MALE` | `TTK_MALE` | Name | top-pirate name record |
| `@NPCNAME` | `__MALE` | `TTK_MALE` | Name | criminal name record |
| `@EVILNAME` | `__MALE` | `TTK_MALE` | Name | named-villain record |
| `@CITYNAME` | `__PER` | `TTK_PERSON` | Name (gender from record; neuter → no suffix) | city record |
| `@SHIPNAME` | `__PER` | `TTK_PERSON` | Name | ship record |
| `@NATIONALITY` | `__VAR` | `TTK_LIST` | `ListIndex` | 8 values: Spanish, English, French, Dutch, Pirate, Indian, Jesuit, Settlement |
| `@SHIPTYPE` | `__VAR` | `TTK_LIST` | `ListIndex` | 27 values, War Canoe (0) … Treasure Galleon (26) |
| `@UPGRADE` | `__VAR` (Link=UPGRADED) | `TTK_LIST` | `ListIndex` | 8 values: Copper plating, Cotton Sails, Triple Hammocks, Iron Scantlings, Chain Shot, Grape Shot, Fine-grain powder, Bronze Cannon |
| `@ORDINAL` | `__VAR` | `TTK_LIST` | `ListIndex` | 12 values: **10th, 1st, 2nd, … 9th, 10th, 11th** (index 0 → "10th") |
| `@DUELINGSKILL` | `__VAR` | `TTK_LIST` | `ListIndex` | 10 values: IDLE, High Chop, Jump, Swing, Parry, Dodge, Duck, Low Slash, Quick Thrust, Taunt |
| `@RELATIVE` | `__VAR` (Link=ARELATIVE) | `TTK_LIST` | `ListIndex` | 4 values: sister, uncle, aunt, grandfather |
| `@NUM` | `__NUM` | `TTK_NUMBER` | `Number(int)` | months-ago integer |
| `@CHAR` | `__CHAR` | `TTK_CHAR` | `Character(char32_t)` | criminal initial 'A'..'Z' |

The Russian `text.ini` carries the same `Type` lines with CP1251 `Value` bytes (no UTF-8 BOM); `LoadTokens` records `valuesAreUtf8` from the file BOM, and `FormatUtf8` decodes legacy list values through the configured `PIRATES_LEGACY_CODEPAGE` **[C]** (`TextFormat.cpp`, `docs/utf8-text-core-api.md`). List values are inlined into the catalogue lookup key in both pipelines; `Number(1)` stays literal in the key; name/number/char placeholders are `@<TOKEN><genderSuffix><n>`, `@__NUM<n>`, `@__CHAR<n>` **[D]** (compatibility audit §1).

### 3.2 Argument storage and encoding contracts (the `Utf8FormatName` question)

`NameRecord` is `{ int gender; int plural; String text; }` **[C]** (`GameTypes.h`); `String` is the byte-oriented, header-prefixed game string **[C]** (`core/String.h`). On Linux the variadic bridge passes `const NameRecord*` (`PassTextArgument`, `TextFormat.h`) **[C]**. Per-value contracts:

- **`g_playerName` (`NameRecord`) — authoritative UTF-8 exists.** The UTF-8 name store (`Utf8Names`/`Utf8NamesStore`, 137 strings = 1 player + 128 cities + 8 fleet ships) is authoritative; the legacy record is a CP1251 projection **[D]** (name-lifecycle audit). The established adapter maps it by address: `TavernUtf8Chain::TryAuthoritativeName` recognizes `&g_playerName` and reads `GetUtf8Names().playerName` **[C]**. Correct migration path: authoritative store, **not** `Utf8FormatName` on the mirror.
- **`g_cityNames[i]` (`NameRecord[128]`) — authoritative UTF-8 exists**, same address-identity mapping. Caveat **[D]**: the R3 stale interval (store reset before city publication; repaired by arrival-save reconciliation). Villain hints/summaries read cities in town/sailing contexts where the arrival-save ordering currently protects the store; this dependency must be preserved, not bypassed.
- **`g_sTmpShipName` (`NameRecord`) — a snapshot copy, NOT an authoritative slot.** `GetShipName` (`ShipSpawn.cpp` L110–133 **[C]**) copies text/gender/plural into it via `SetTmpShipName`: fleet slots (`shipIndex < FLEET_SIZE`) copy `g_playerShipNames[shipIndex]`; NPC ships copy `g_shipNames[(ShipTypeOf(ship).type + nation*3)*64 + nameIndex]`. **Address-identity mapping cannot recognize it** (`&g_sTmpShipName` matches no store slot). Two distinct cases:
  - NPC ship (all villain-quest targets in practice — `CreateVillainShip` uses `FindFreeShip`, which starts at `FLEET_SIZE` **[C]**): the source `g_shipNames` is legacy-only (CP1251 in the Russian locale, loaded through the validated Russian name-table path **[C]**, `NameTables.cpp`). `Utf8FormatName::TryCreate(record)` (strict CP1251/CP1252 decode + gender/plural validation **[C]**) is the correct conversion.
  - Fleet ship: the authoritative UTF-8 name lives in the store keyed by fleet slot, but `g_sTmpShipName` holds only the lossy mirror; converting the mirror via `Utf8FormatName` would silently produce the projection. **Do not assume `g_sTmpShipName` is directly convertible through `Utf8FormatName` for fleet names.** For this consumer the fleet case is not expected to occur (villain `targetShip ≥ FLEET_SIZE`), but the implementation must either resolve the provenance (re-read the slot through `GetShipName`'s source record) or fail atomically to legacy — never guess. Also note `GetShipName` **early-returns on `ST_None`, leaving stale bytes** in `g_sTmpShipName`; every consuming site here guards `type != ST_None` first **[C]**.
- **`g_topPirateNames[10]`, `g_evilNames[3]`, `g_criminalNames[5]` (`NameRecord`) — legacy-only, no UTF-8 store slots.** Loaded by `LoadPirateNames` from `PirateNames_<lang>.txt`; in Russian through `LoadValidatedRussianNameTable` → `PublishPirateNames` (UTF-8 source validated, then published as legacy code-page bytes) **[C]**. The correct typed path is `Utf8FormatName::TryCreate` on each record (as `TownUtf8Chain::Argument::Name` does **[C]**). Gender/plural come from the table's marks (`ParseNameRecord`); the tokens are `__MALE`, so the placeholder suffix is always `__MALE` regardless of record gender, but the typed API still requires valid gender/plural metadata (invalid → `nullopt` → whole-chain fallback).
- **Integer arguments:** `villainShip.nation`, `villainShip.type`, `quest.specialMove`, `upgrade`, `pirateOrdinal`, `g_topPirates[].ordinal` (short), `g_mostRecentTopPirateDefeatedOrdinal` (int), `g_player.nRelativesFound` (short), months-ago (int) — all reach the legacy formatter as `int` through varargs and are `TTK_LIST`/`TTK_NUMBER` indices. The typed API requires **bounds validation before conversion to `std::size_t`** (the adapter's `ListLength` table already encodes ORDINAL=12, RELATIVE=4, SHIPTYPE=27, UPGRADE=8, NATIONALITY=8 **[C]**). DUELINGSKILL=10 is *not* in the Tavern adapter's `ListLength` table — a VillainQuests adapter must add it (and any other missing token) rather than reuse blindly.
- **`@CHAR` argument:** `(char)('A' + quest.missionIndex % 26)` — a byte in legacy, a Unicode scalar in the typed API. ASCII here, so parity is exact; negative `missionIndex` would produce a sub-'A' char (latent, see §10).

### 3.3 Legacy argument-passing mechanics to preserve
`ExpandTokens` consumes one vararg per recognized token in source order; `TTK_LIST` does **no bounds check** in legacy (OOB read on bad index — compatibility gap D4 **[D]**); `__NUM`/`__CHAR` share one placeholder index space; the resolver's placeholder index is a **single digit** in legacy (D5) — all VillainQuests calls have ≤ 5 arguments, so this quiescent quirk is not triggered. The typed API fails atomically on missing/extra/mistyped arguments and out-of-range list indices; that stricter behavior is the intended fallback trigger, not a parity failure **[D]**.

---

## 4. Hint-selection and quest-state transition analysis

### 4.1 Selection algorithm (confirmed, L220–240)
```
tries = 0
outer: for (;;) {
    do { hint = rand() % VILLAIN_QUEST_HINT_COUNT;      // 7
         if (!(quest.flags & (1 << hint))) break;
    } while (++tries < s_villainHintTries);              // 100
    if (tries >= 100) return 0;
    ... switch (1 << hint) { ... }   // may `continue` outer
    break;
}
quest.flags |= 1 << hint;
return g_strBuffer[0] != '\0' ? questIndex : 0;
```
- **Bit layout [C]:** `VQF_Active=1` occupies hint slot 0; the six productive categories are slots 1..6 (`ShipNameKnown=2 … LastLocationKnown=64`). An active quest always has bit 0 set, so slot 0 is never drawn; `VILLAIN_QUEST_HINT_COUNT=7` includes the Active slot (header comment confirms). `s_villainAllHints = 127`.
- **`tries` is not reset across outer-loop iterations.** Only draws of already-set bits increment it; the 100 budget is for the whole call. A `continue` that does *not* mark the bit (invalid ship; upgrade-before-ship-name) can be redrawn indefinitely without consuming budget — termination is probabilistic (other set bits eventually consume the budget). This is legacy behavior to preserve, not fix.
- **Flag-marking `continue` paths [C]:** `baseCity == -1`, `specialMove == -1`, `hideoutXPosLo == -1` each set their flag bit and redraw (the hint is consumed without text); `VQF_LastLocationKnown` always marks and redraws (it is granted by `UpdateVillainQuestInfo`, never by text). The invalid-ship and upgrade-gate paths redraw **without** marking.
- **Randomness lives only in `rand() % 7` here** — plus `GetShipName` (below). The upgrade choice, city choice and all wording are deterministic given state.

### 4.2 State mutations and calculations that must never repeat during formatting fallback
1. **The hint draw itself** (`rand()` sequence) and the final `quest.flags |= 1 << hint` — re-running selection would consume RNG and could mark a different hint.
2. **`GetShipName(shipIndex)`** (L233, ShipNameKnown case): when `g_ships[shipIndex].nameIndex == -1` it runs rejection sampling `pick = rand() % 64` until a non-empty entry and **writes `g_ships[shipIndex].nameIndex = pick`** — an RNG-consuming, state-mutating name assignment **[C]**. It must execute exactly once, before any staged formatting, and never inside a fallback callback. (Villain ships are normally named at creation by `CreateVillainShip`, so this path is usually a pure copy — but the invariant must hold regardless.)
3. **`g_cityStats[quest.baseCity].flags |= CF_LocationKnown`** (L341, after the BaseCityKnown text) — a permanent map-reveal side effect.
4. **`GetClosestCity(...)`** (hideout case): confirmed **pure** — a deterministic scan of `g_cityStats`, no RNG, no mutation **[C]** (`CityQueries.cpp`). It may be recomputed, but the selected city should still be snapshotted so fallback text matches the success-path text exactly.
5. **The first-upgrade scan** and all branch decisions (villain class, ordinal presence, upgrades==0) — deterministic, but must be snapshotted so the legacy replay formats the *same* variant.
6. In the summary screen: **`GetShipName(shipIndex)` before the loop** (L648, same RNG/mutation contract), the per-frame `mapCity` selection, the temporal branch choice, and the upgrade-bit iteration order.
7. In `ShowDefeatedTopPirateAnimation`: nothing but the formatter + wrap; the ordinal is read from `g_mostRecentTopPirateDefeatedOrdinal`, produced earlier by `RecordTopPirateDefeated` / the capture path in `CityQueries.cpp` (`= pirate.ordinal`, alongside `AddLogEvent`, countdown reset and quest-type clearing **[C]`) — those producers are outside this consumer and must not be re-run.

### 4.3 Related producers/consumers (traced)
- `UpdateVillainQuestInfo` (L150–165): sets `lastSeenTime = g_elapsedGameTicks`, `flags |= VQF_LastLocationKnown`, copies `startingCity/destinationCity/xPosHi/yPosHi` from the ship. Called by `CommentAboutNearbyVillainQuests` (`TownGossip.cpp`, after its own gossip text and `AddLogEvent(LE_VillainSeenInCity, …)`) **[C]**. That gossip function is already migrated (Package 3C) and formats its *own* literals — it does **not** call `GetVillainQuestInfo`; no double-migration overlap.
- `AddVillainQuest` (L121–137): `memset 0xff` free-slot search, `flags = VQF_Active`, `lastSeenTime = now`.
- `GetClosestVillainQuestInfo` (L167–218): deterministic nearest-quest scan (skips `VQ_None`, negative flags, all-hints-given), then calls `GetVillainQuestInfo(closest, -1)` — i.e., the ordinal-less variants; the `FIX_ClosestVillainQuest` gameplay fix changes only the mission-city distance units, not text.
- External callers of `GetVillainQuestInfo` / `GetClosestVillainQuestInfo` / `ShowVillainQuestSummary` / `ShowVillainQuestPage` / `SummarizeVillainQuest` / `ShowDefeatedTopPirateAnimation` outside this file were **not fully located** (**[U]**): `PauseMenu.cpp` contains none of them (checked); the Quests-tab page loop and the sailing/duel call sites remain a cross-file trace item (§10). The buffer contract they rely on is nevertheless fixed by this file: hint text and summary fragments are published in `g_strBuffer` at return.

---

## 5. Summary-screen buffer and rendering lifecycle

### 5.1 Buffer ownership and publication
- `g_strBuffer` is `char[4096]` **[C]** (`GameGlobals.h`; generated definition in `GameGlobals.cpp`). The formatter's mirror is bound once in `InitEngine` **[C]** (`WinMain.cpp`): after `SelectDefaultLanguage(true)` and `LoadTokens("text.ini")`, `m_output = g_strBuffer; m_outputSize = sizeof(g_strBuffer); m_tokenPrefix = '@'`.
- `FormatV` mirror semantics **[C]** (`TextFormat.cpp`): SetText writes from offset 0; AppendText scans `m_output` for the first NUL (bounded by capacity) and appends there; output is truncated to `capacity - used - 1` bytes and NUL-terminated; a full buffer forces `m_output[capacity-1] = '\0'`. The legacy `char*` return aliases formatter-owned `m_text`/`m_format` and is invalidated by the next legacy call (D12 **[D]**) — every VillainQuests site correctly re-reads `g_strBuffer` instead of holding the pointer, except the defeated screen which copies into a local `String` immediately.
- `WordWrap(width, indent)` mutates `g_strBuffer` **in place** **[C]** (`TextWrap.h/.cpp`): widths are characters; underscores become spaces; a `"\n "` tail is preserved unwrapped; returns line count. In `PIRATES_MODERN`, when the whole buffer is valid UTF-8 containing ≥1 high byte (`IsUtf8MultibyteText`), a code-point-based wrap (`Utf8WordWrap`) runs; otherwise the legacy byte-based `String::WordWrap` runs. `CopyToGameTextBuffer` truncates overlong results at 4095 bytes, UTF-8-prefix-safe in Modern. **Mixed CP1251/UTF-8 content fails whole-buffer validation and falls into the byte path** — the concrete mechanism by which a partial migration would split multibyte sequences.
- `DrawHudText` **[C]** (`HudDraw.cpp`): empty text → resets `g_hudTextSize=100` and returns; otherwise builds/reuses a cached `FFontText`. `FindCachedText` keys the cache by the **text bytes** (first probe `key = text`; collisions disambiguated `"%s,%08x,%d,%d,%d"` with font/x/y/count), matched on font/align/angle; entries are purged two-pass (`PurgeTextCache`). UTF-8 and CP1251 byte strings therefore never collide in the cache. None of the VillainQuests calls use `HUD_ALIGN_WRAP` (all pass `wrapWidth = -1`), so `DrawHudText`'s internal `char wrapped[1012]` path is not exercised here; wrapping is exclusively the explicit `WordWrap` calls.

### 5.2 Screen structure, navigation, hover, input (preserve exactly)
- Screen stack push/pop, `g_screenId` composition (`SCREEN_DRAW_WORLD_TEXT | SCREEN_DRAW_INTERFACE`, plus `SCREEN_DRAW_BACKDROP` when drawn), `GF_Paused` cleared on entry and restored if it was set, `f4Depths` overlay shader constant swap, world-lights push/pop, `g_bUpdateEffects = 1` — all unchanged by a text migration.
- Click regions re-registered every frame (`g_clickRegionCount = 0`): `VSR_Text` (details column), `VSR_City` (10×10 at the scaled map position, only when a city is known under `PIRATES_BUGFIX`), `VSR_You` (18×18 around the flagship icon), `VSR_Exit` (38×28, standalone mode only), `VSR_PagePrevious/Next` (20×20, page mode, gated by `previous`/`next`). Map coordinates come from `ScaleToRange` over `MAP_WIDTH=462`/`MAP_HEIGHT=293` into the 280×222 chart at (264,45); the X marker blinks on `g_currentScaledInputLogTimeMs % 1000 < 500`.
- Hover: `HitTestClickRegions(g_cursorX, g_cursorY)`; transitions drive `exitAnimation` (`FXB_Normal`/`FXB_Highlight`) and the highlight sound; the hovered region selects exactly one of VQ-46/47/48. Page-arrow labels (VQ-44/45) depend on `g_pPauseMenu->m_hoveredButton`, not on the click regions.
- Input: standalone — `RenderFrame`, `GetRawInput`, Escape/Exit-region click (plus `DismissKeys` Enter and gamepad B in Modern) play the select sound and exit; page — `GetPauseMenuInput`, arrow regions map to virtual Left/Right, `MI_PageChanged`/Escape exit with the key returned to the tab loop, and the pause-menu backdrop is swapped for `pirateInfoBG.dds` and restored afterwards. `PadLegendScope("<A> Continue")` exists only in standalone mode. **None of this is text production; all of it must remain outside fallback callbacks.**
- Temporal wording (confirmed): "recent" means `quest.lastSeenTime > g_elapsedGameTicks - 2*TICKS_PER_MONTH` (12,000 ticks); otherwise the months count is `(g_elapsedGameTicks - quest.lastSeenTime) / 6000` (integer division, ≥ 2 in that branch). Same-city vs. traveling is `startingCity == destinationCity`. `mapCity` is base city, then overridden by destination city when last-location is known.

### 5.3 Ship and upgrade labels
- Ship caption (VQ-41) is drawn only when `shipIndex > 0 && type != ST_None && (flags & VQF_ShipNameKnown)`; it uses the `g_sTmpShipName` snapshot taken **before** the loop (§3.2). The ship model pose comes from `GetShipHudModelPose` and `DrawInterfaceModelAt` — rendering, not text.
- Upgrade labels: iterate `upgrade = 0..7`, test `villainShip.upgrades & (1 << upgrade)`; each set bit draws `g_upgradeIconModels[upgrade]` then VQ-42 (Modern) / VQ-43 (matching) + `DrawHudText`. Page mode computes `row = shown % 4 * 16`, `column = shown / 4 * 150`; standalone uses a single column with `row += 16`. The loop is gated by `VQF_ShipUpgradeKnown`. Order is ascending bit order — preserve it exactly; the typed `ListIndex` must equal the loop index.

---

## 6. Defeated-pirate presentation: formatting → measurement → drawing

Confirmed lifecycle (`ShowDefeatedTopPirateAnimation`, L935–983):
1. VQ-49 SetText into `g_strBuffer` (mirror).
2. `WordWrap(38, 0)` in place.
3. `text = g_strBuffer` — **local `String` copy; this is the buffer-lifetime boundary** that makes the multi-frame parchment safe.
4. Measurement: `g_pCurrentFont = g_pDefaultFont`; `textHeight = (int)((MeasureTextHeight(text.m_chars, g_pDefaultFont) * g_interfaceHeight / GetInterfacePixelHeight() + 2.0f) * scale * 0.01f)` with `scale = GetInterfacePixelWidth() * g_hudTextSize / 1024` (Modern; the matching build uses `g_windowWidth`/`g_windowHeight`). `g_hudTextSize` at this point is whatever the caller left (the parchment helper sets it to 75 before each draw).
5. `textY = 189 - textHeight / 2`; `DrawDefeatedTopPirateParchment` draws snapshot, `bigParchment.dds`, the portrait (`g_topPiratePortraitNames[topPirate]`), sets `g_hudTextSize = 75`, and `DrawHudText(NULL, text, 242, textY, 75, 0xff8f661e, HUD_ALIGN_LEFT, -1, 0)`.
6. `FlushInput`, `WaitForKey(1000)`, swish sound, second draw + `x_1.dds`, `WaitForKey(500)`, then a `GetInput("Duel")` loop drawing both cross strokes until input/quit.

**UTF-8-specific risks at these boundaries:**
- `MeasureTextHeight` **[C]** (`FFont.cpp`) is `m_lineHeight × (1 + count of '\n' bytes)` — a pure newline scan. It is **encoding-independent for valid UTF-8** (0x0A never occurs inside a multibyte sequence), so the vertical centering is safe once the wrap produces the same line count. The risk is upstream: if `WordWrap` runs the legacy byte path on mixed/invalid bytes, line count and line breaks can differ, shifting `textY`.
- `WordWrap(38,0)`: Modern UTF-8 path counts **code points**, legacy path counts **bytes**; Russian text wrapped at 38 will generally produce different line counts than the CP1251 original (Cyrillic is 2 bytes/char in UTF-8). This is an intended, accepted encoding difference of the migration (same as prior packages), but it changes `textHeight` and thus `textY` — the parchment layout must be reviewed visually, not asserted byte-identical to legacy.
- Drawing: `BuildFontText` dispatches to `BuildUnicodeFontText` when `FFont::UsesUtf8Text(text)` (valid UTF-8 with high bytes, or a `.ufnt` font) **[C]**. On legacy `.fnt` atlases, `GetUnicodeGlyph` reverse-maps code points to CP1251 font slots (`UnicodeToLegacyFontSlot`), with `'?'` fallback for missing glyphs; invalid UTF-8 bytes are decoded as `'?'` advancing one byte (`DecodeNextFontCodePoint`). The legacy byte path renders each byte through `GetGlyph(char)` with `'?'` fallback and forces non-printable bytes white (`IsPrintableTextCharacter` exempts Russian ≥ 0xC0). Consequences: (a) a CP1251 fallback string still renders correctly through the legacy path; (b) a UTF-8 string renders correctly only while it is *whole-buffer valid*; (c) scalars absent from the atlas render as `'?'` — deterministic, but a visual-parity item for the Russian fonts (the shipped RU fonts include Ё/ё per PR #97 **[D]**).
- The text cache is byte-keyed (§5.1), so success/fallback encodings cannot reuse each other's geometry.
- No ellipsis/truncation API is used on this path (`TruncateTextToLine`'s legacy `0x85` vs. UTF-8 `…` divergence is not triggered here).

---

## 7. Locale and legacy fallback contracts

- **Language selection [C]** (`TextFormat.cpp`): `SelectDefaultLanguage` mounts `localization/<tag>/` ahead of the base asset index; Russian loads `strings.tsv` (UTF-8 TSV catalogue) via `SetLanguage`; English US has no table. `GetLanguageCode` returns `_ENU` for Russian (GOG loose-file naming).
- **`OnTextFormatted` hook [C]**: applied to *every* legacy `FormatV` result. On Talk-Like-a-Pirate Day (19 September, set only for English language variants in `PiratesTextFormatter::SelectDefaultLanguage`) it performs whole-word substitutions ("you"→"ye", "your"→"yer", "is"→"be", …) and, for texts ≥ 32 chars with < 10 leading non-alnum, a hash-gated interjection ("Shiver me timbers!", "Arrr!", "Avast!", "Ahoy!"; 3-in-7). Canadian English (`g_bCanadian`, Config `Canuck`) appends ", eh?" to texts ≥ 21 chars whose last word ends past index 11. **All VillainQuests hint literals qualify by length**; e.g. "you may be interested" is pirate-swapped on Sep 19. The new `FormatUtf8`/`FormatUtf8Literal` APIs never call the hook (D10 **[D]**). Russian is a no-op for the hook (English-only decorations), which is why the established gate is **Russian && !Pirate-Day → typed UTF-8; everything else → legacy replay** **[D]** (roadmap §4, Governor PRs #168/#172/#174).
- **Catalogue hashing [D/C]**: legacy `Translate` hashes the expanded narrow bytes with `hash = hash*33 + (signed char)byte`; `FormatUtf8` reproduces this by building a parallel `legacySourceKey` in the configured code page (CP1251 here), inlining list values, keeping `Number(1)` literal, and looking up via `StringTable::LookupUtf8`. Missing key → expanded-source fallback; empty translation → success with empty text; unrepresentable scalar → no lookup, valid UTF-8 fallback. `FormatUtf8Literal` is literal-only, rejects `@`, and hashes raw UTF-8 bytes — usable here **only** for the pure-ASCII no-token literals (VQ-27/30/31/44/45/46/48) and only under the same Russian gate; all tokenized literals must use `FormatUtf8` (D14/D15 **[D]**).
- **Buffer mirror (D11, the dominant hazard) [D/C]**: the new APIs do not write `m_output`/`g_strBuffer`. Every VillainQuests consumer reads `g_strBuffer` (DrawHudText sites, external hint consumers, the defeated-screen copy). Publication must be explicit, bounded, NUL-terminated, and at the exact original boundaries (§2). The established mechanism is `TownUtf8Chain` **[C]**: private `char m_staging[sizeof(g_strBuffer)]`, recorded text-only legacy callbacks, `Wrap` runs the real `WordWrap` against a temporarily published staging value with save/restore of `g_strBuffer`, `Publish` copies staging out or **replays the entire recorded legacy chain** on any failure, `Reset` clears. `TavernUtf8Chain` adds typed argument building, `TryAuthoritativeName`, `AppendRawLiteral` (for the raw `strcat "\n"` sites), `PublishAndReset` (for no-wrap labels — exactly the summary-screen label pattern), and `Reset` (for externally rewritten buffers — relevant because `SummarizeVillainQuest` appends into a caller-cleared buffer and the flag-name scratch rewrote `g_strBuffer` earlier).
- **Whole-chain fallback without duplicated side effects [D]**: on any conversion/format/validation/capacity failure, discard the staged chain and replay the recorded legacy operations at the same publication boundary; never mix UTF-8 and CP1251 fragments; never re-run selection, RNG, quest/city/ship mutation (§4.2, §8).
- **Matching build**: the non-`PIRATES_MODERN` configuration must keep the original synchronous calls at the original source locations (VQ-43 vs VQ-42 is the only build-divergent operation pair) **[D]**.

---

## 8. RNG and side-effect invariants (consolidated)

Must execute exactly once, outside any fallback/replay:
1. `rand() % 7` hint draws and the 100-try budget accounting; final `quest.flags |= 1 << hint`; the marking `continue` paths.
2. `GetShipName` (hint case L233; summary pre-loop L648): possible `rand()%64` rejection sampling **and** `g_ships[].nameIndex` assignment; `g_sTmpShipName` overwrite.
3. `g_cityStats[baseCity].flags |= CF_LocationKnown` (L341).
4. `UpdateVillainQuestInfo` / `AddVillainQuest` / `RecordTopPirateDefeated` producers (external; not part of this consumer's chains at all).
5. Summary screen: `mapCity` computation, temporal branch selection, `GetShipHudModelPose`, model/scene setup, click-region registration, hover/sound transitions, input handling, screen-stack/pause/light/shader state, backdrop swap.
6. Defeated screen: `FlushInput`, `WaitForKey` timing, sound, cross-stroke animation order, `GetInput("Duel")` loop.

Deterministic-but-snapshot-worthy: first-upgrade-bit scan, `GetClosestCity` result, villain-class/ordinal branch choice, months-ago value, upgrade iteration order, criminal initial. Fallback must format the *same selected variant*, not recompute it from possibly-mutated state.

---

## 9. Production-linked test feasibility matrix and proposed CTest structure

### 9.1 Existing architecture (confirmed from `linux/tests/CMakeLists.txt` and `docs/testing-baseline.md`)
Native CTest targets compile **real production translation units** (consumer + `TextFormat.cpp`, `StringTable.cpp`, `IniFile.cpp`, `TextFile.cpp`, `FileStream.cpp`, `String.cpp`, `Utf8.cpp`, `Utf8Text.cpp`, `Utf8FormatName.cpp`, `TextWrap.cpp`, plus name-store/`ShipSpawn`/`NameTables` where needed) with `PIRATES_MODERN PIRATES_BUGFIX PIRATES_LEGACY_CODEPAGE=1251` and macros pointing at the real `localization/ru/text.ini` and `strings.tsv`; engine/render/audio/input boundaries are narrow link-time stubs; `-ffunction-sections -fdata-sections -Wl,--gc-sections` discards unrelated consumer code; `formatter_package_3c_check` additionally uses `-Wl,--wrap=PiratesRand` for deterministic RNG. Tests are registered as `game.<group>.<case>` with labels and timeouts; Python source/catalogue contracts are supplementary, never substitutes. The name-lifecycle target proves `ShipSpawn.cpp`, `NameTables.cpp`, `Utf8Names*.cpp`, `GameState.cpp`, `SaveGame.cpp` can be linked headless with deterministic file/asset seams.

### 9.2 Feasibility per required testing question

| Requirement | Verdict | Production code executed | Boundary that stays stubbed |
|---|---|---|---|
| Every hint category and variant (5 categories × 3 villain classes × ordinal ±, upgrades ±) | **Yes** | Real `GetVillainQuestInfo` with seeded/wrapped `rand`, real formatter + RU catalogue, real `GetShipName`, real `NameTables` loading | Scene/audio none needed; asset/file streams deterministic in-memory (existing seam) |
| Randomly selected hints without consuming additional RNG | **Yes** | Wrap `PiratesRand`/`rand` (3C precedent) to script the draw sequence; assert draw count and post-call `rand` state identical between success and injected-failure runs | RNG wrapper is the observation seam, not a reimplementation |
| Quest-summary fragment order and output parity | **Yes** | Real `SummarizeVillainQuest` + real caller-side reset/`strcat` sequence captured at the `WordWrap`/`DrawHudText` boundary; all six `quest.type` branches incl. default | `DrawHudText` capture seam (records text, x/y, size, colour, align); real `WordWrap` linked |
| Summary-screen data branches (name classes, home port, skill, ship, upgrades) | **Yes** | Real `RunVillainQuestSummary` via `ShowVillainQuestSummary`/`ShowVillainQuestPage` with scripted input that exits after N frames | `SceneModel`/model arrays, `DrawInterfaceModelAt`, `DrawSceneModelScaled`, `LoadInterfaceTexture`, `DrawHudQuad`, `RenderFrame`, `NiD3DShaderFactory`, lights, `PadLegendScope`, `DismissKeys`, pause-menu object, audio |
| Temporal last-seen conditions | **Yes** | Set `g_elapsedGameTicks`/`quest.lastSeenTime` around the 12,000-tick boundary; same-city vs traveling; assert exact fragment and months value | None beyond the screen seams |
| Ship and upgrade labels | **Yes** | Real loop over `upgrades` bits; assert label order, `ListIndex` values, page two-column layout coordinates via capture seam | Ship model pose/clone (`GetShipHudModelPose`, `g_shipTypeModels`) stubbed |
| Map marker and navigation interactions | **Partial** | Real `AddClickRegion`/`HitTestClickRegions` (linkable), real region geometry, hover→label selection, page key mapping; assert VQ-44..48 fire on the right hover/regions | Actual mouse/SDL input, rendering; `GetRawInput`/`GetPauseMenuInput` scripted |
| Defeated-pirate formatting and buffer lifetime | **Yes** | Real `ShowDefeatedTopPirateAnimation` with scripted `WaitForKey`/`GetInput`; real `WordWrap`; real `MeasureTextHeight` via real `FFont.cpp` with a synthetic loaded font (existing font-harness pattern); assert local-copy lifetime across frames | `DrawHudQuad`/portrait/snapshot textures, `RenderFrame`, audio |
| Complete legacy fallback without quest-state/RNG change | **Yes** | Inject failure at each chain fragment (invalid UTF-8 name byte, bad list index, capacity overflow — 3E/3D precedents); snapshot `g_villainQuests`, `g_ships[].nameIndex`, `g_cityStats[].flags`, RNG state before/after; compare fallback bytes to a pure-legacy run | Failure injection at the typed-argument/name seam, not a formatter reimplementation |
| Font measurement / rendering parity | **Partial** | Real `MeasureTextHeight`, `MeasureText`, `WordWrap` with synthetic or shipped RU fonts; glyph-level assertions possible | Rasterization, DXVK/Vulkan, actual screen output — visual sign-off remains a manual gate, as in all prior packages |

### 9.3 Proposed focused CTest structure (for owner approval; nothing created)
One target, `villain_quests_utf8_check`, following the 3C/3E pattern: compile real `src/quest/VillainQuests.cpp`, the core text stack, `ShipSpawn.cpp`, `NameTables.cpp`, `Utf8Names.cpp`/`Utf8NamesStore.cpp`/`Utf8NamesCodec.cpp`, `CityQueries.cpp` (for the pure `GetClosestCity`; gc-sections drops its battle code), with `PIRATES_MODERN PIRATES_BUGFIX PIRATES_LEGACY_CODEPAGE=1251`, RU resource macros, `--wrap=PiratesRand`, and narrow stubs for SceneModel/render/input/audio/pause-menu. Suggested scenario groups (`game.villain_quests.*`):
- `hint_shipname_{top10,criminal,villain}_{ordinal,plain}` (6), `hint_upgrade_{set,none}_×3 classes` (6), `hint_basecity/specialmove/hideout_×3` (9), `hint_redraw_marks_flag`, `hint_exhaustion_100`, `hint_upgrade_gate`, `hint_invalid_ship_continue`, `hint_getshipname_assigns_once`.
- `summary_{hunt_pirate,criminal,mendoza,raymondo,montalban,default}_fragment_order`, `summary_raw_newlines`, `summary_temporal_{recent,months,samecity,traveling}`.
- `screen_name_{top10,criminal_letter,villain}`, `screen_ship_caption`, `screen_upgrades_order_page_and_standalone`, `screen_hover_{you,city,exit}`, `screen_page_{previous,next}_labels`, `screen_regions_and_exit_keys`.
- `defeated_wrap_measure_lifetime`, `defeated_{russian,english,pirate_day}`.
- `ru_catalogue_parity`, `non_russian_legacy`, `pirate_day_legacy`, `fallback_at_{first,middle,last}_fragment`, `fallback_no_rng_no_state`, `fallback_buffer_atomicity`, `name_provenance_{authoritative_player,city,npc_ship,tmp_snapshot}`.
- Supplementary Python: `game.villain_quests.source_contract` (49-call scope, one modern chain + one matching legacy call per operation, raw `strcat` sites preserved) and `game.villain_quests.catalogue_contract` (exact h33 keys for every literal against the real RU TSV, placeholder multisets, ORDINAL/RELATIVE/UPGRADE/DUELINGSKILL domains).

---

## 10. Risks, unresolved questions, and recommended bounded batches

### Risks (ranked)
1. **R-A — stale/partial `g_strBuffer` publication (D11).** Every consumer here reads the global buffer; the summary screen rewrites it dozens of times per frame and also uses it as raw scratch (flag names, `strcat` newlines). Any staging adapter must publish at each original boundary and `Reset` around external rewrites. *Confirmed hazard class; highest priority.*
2. **R-B — `g_sTmpShipName` provenance.** It is a copy, not a store slot; `Utf8FormatName` on it is correct only for NPC-sourced names. Fleet-sourced snapshots would silently lose the authoritative UTF-8 name. Mitigation: resolve provenance or fail to legacy; add a dedicated test. *Confirmed mechanism; reachability of the fleet case in this consumer is unlikely (villain ships are ≥ FLEET_SIZE) but not proven for every caller.*
3. **R-C — RNG/state duplication in fallback.** `GetShipName`'s rejection sampling + `nameIndex` write, hint draws, flag marking, `CF_LocationKnown`. *Confirmed; must be structurally excluded from callbacks.*
4. **R-D — wrap/measurement layout shift.** UTF-8 code-point wrap at 52/38 changes line counts vs. CP1251 bytes; defeated-screen `textY` moves. Intended encoding difference, but requires visual review; never assert byte-parity of wrapped RU output against legacy.
5. **R-E — latent legacy bounds quirks (do not fix in this migration):** `VQF_ShipUpgradeKnown` reads `g_ships[quest.targetShip]` guarded only by the ShipNameKnown flag (no `targetShip > 0` check — OOB if the flag ever coexists with `targetShip == -1`); `@RELATIVE` index `nRelativesFound == 4` exceeds the 4-entry list (legacy OOB read; typed API fails → fallback); negative `missionIndex` yields a sub-'A' criminal initial; `g_missions[quest.missionIndex].city` unchecked in VQ-28; `mapCity == -1` reads `g_cityStats[-1]` without `PIRATES_BUGFIX`. The typed API's stricter validation turns these into fallbacks, which is the accepted behavior change; document, don't repair.
6. **R-F — English decorations.** Pirate-Day/Canadian hooks apply to all these literals in legacy; the Russian-only gate preserves them by keeping legacy for non-Russian. *Confirmed.*
7. **R-G — city-store R3 interval.** Hints/summaries read `g_cityNames` through the authoritative store; current arrival-save ordering protects it. Preserve the ordering dependency. **[D]**

### Unresolved questions / trace items (superseded by Revision 2 below)

- **[U]** Exhaustive exact Russian catalogue-row membership and the full placeholder cross-product for all 49 source sites; the extractor did not expose the relevant strings.tsv rows. The proposed raw-text.ini catalogue-contract test is not executed.
- **[U]** Runtime reachability of nRelativesFound == 4 with an active Raymondo quest, and of VQF_ShipUpgradeKnown together with targetShip == -1.
- **[U, non-blocking]** The external caller of ShowDefeatedTopPirateAnimation remains unlocated in the examined candidate files; VQ-49 owns and copies its buffer, so this is not a buffer-publication gate.
- **[D/U]** Interactive visual parity (parchment centering, RU glyph coverage and page layout) remains a manual sign-off gate.

### Recommended bounded implementation batches (each its own PR after owner approval)
- **Batch VQ-A — hint producer + summary fragments (VQ-01…31, 31 operations).** One chain per hint/summary; snapshot selection before staging; `GetShipName` and flag/city mutations outside callbacks; publish at function return; tests drive the real functions with scripted RNG. This is the highest-invariant-density group and the natural first scope.
- **Batch VQ-B — summary screen labels (VQ-32…48, 17 operations).** Per-label `PublishAndReset` at each `DrawHudText`; raw flag-name scratch and `strcat` newlines stay raw; page/standalone/hover/temporal coverage; depends on VQ-A's adapter and name-provenance decisions.
- **Batch VQ-C — defeated pirate (VQ-49, 1 operation) + measurement lifecycle.** Small, but owns the wrap/measure/visual-review gate; can be combined with VQ-B if the owner prefers one screen-family PR.
Do not bundle any of these with the remaining Governor C03/C04 work or other consumers; keep the 325-op census and the merged outside-census ledger unchanged, adding VillainQuests as a new separately tracked 49-operation consumer.

---

### Appendix — evidence inspected at the baseline (all read-only)
`src/quest/VillainQuests.cpp` (blob-verified) and `.h`; `src/core/TextFormat.h/.cpp`, `Utf8Text.h`, `Utf8FormatName.h/.cpp`, `String.h`, `TextWrap.h/.cpp`; `src/game/GameTypes.h`, `GameGlobals.h/.cpp`, `ShipSpawn.cpp`, `NameTables.cpp`, `CityQueries.cpp`; `src/town/TownUtf8Chain.h`, `TavernUtf8Chain.h`, `TownGossip.cpp`; `src/render/HudDraw.h/.cpp`; `src/ui/FFont.h/.cpp`; `src/platform/WinMain.cpp`; `src/menu/PauseMenu.cpp` (negative caller check); `localization/ru/text.ini`; pinned resources `Assets/Pak/text.ini` (gitlink `9670b872…`); `linux/tests/CMakeLists.txt` and test listings; docs: `formatter-migration-roadmap.md`, `formatter-package-3-inventory.md`, `formatter-compatibility-audit.md`, `testing-baseline.md`, `name-lifecycle-audit.md`, `utf8-text-core-api.md`.

*End of report — submitted for owner review; no implementation has begun.*

---

## Revision 2 — analytic gate closeout and current-main revalidation (2026-12-29)

**Current-main revalidation:** commit 40bdef0aa5447ada927070a808b34df5954dbf8b was checked independently of the historical baseline. The current source blob is identical to the audited blob: bc4b0afbc11695c0969f6bd7d455d53a2098b1ef (46,610 bytes; 983 source lines). The lexical inventory remains **49 call sites (36 SetText + 13 AppendText)**. VQ-42/VQ-43 are mutually exclusive Modern/Matching source alternatives; both remain in the lexical inventory. Package 3 remains 325 operations, unaffected by this separate consumer. No source, test, CMake, resource, asset, save-format, branch or runtime change is included.

### Gate disposition

| Gate | Revision 2 status | Accepted finding / remaining boundary |
|---|---|---|
| 1. External callers | **Resolved for five functions; one non-blocking location remains open** | GetVillainQuestInfo and GetClosestVillainQuestInfo are called from Tavern barmaid rumour paths; the latter also calls the former internally. SummarizeVillainQuest has exactly one caller, RunVillainQuestSummary. ShowVillainQuestSummary has three Tavern callers (bartender, barmaid and traveler-family paths). ShowVillainQuestPage is called by TreasureMaps.cpp::ShowTreasureMapsPage for the Modern Quests tab; PauseMenu reaches the page through that function and does not call VQ directly. The caller of ShowDefeatedTopPirateAnimation was not found in the examined candidate files, but this is non-blocking because VQ-49 overwrites its own buffer, wraps it, then copies the result to a local String for use across frames. |
| 2. Buffer reset/append ownership | **Resolved** | SummarizeVillainQuest is append-only. Its sole caller draws the name header, resets g_strBuffer[0]='\0', appends the summary, adds raw newline strcat calls and optional home-port/skill/last-seen fragments, then calls WordWrap(52,0) and draws the result. The caller owns reset, newline insertion, wrap and publication. GetVillainQuestInfo resets the global buffer itself on each attempt; Tavern publishes/resets, wraps at 52 and displays it. The screen rewrites the global buffer between labels, so a staging adapter must publish at each original DrawHudText boundary and reset around external rewrites. |
| 3. Exact Russian catalogue membership and placeholders | **Partially closed** | The hash/expansion method is verified by exact anchors, and representative VQ families are directly observed. Computed keys are recorded below. Full membership for all 49 sites and the complete cross-product remains unobserved. Inline LIST keys must be reconstructed from raw CP1251 text.ini values, not normalized catalogue.tsv. The proposed catalogue contract is not executed. |
| 4. g_sTmpShipName provenance | **Resolved** | ShipSpawn.cpp::GetShipName returns player-fleet names only for indices < FLEET_SIZE; villain target ships are NPC indices >= FLEET_SIZE and originate from validated g_shipNames entries. SetTmpShipName copies text/gender/plural into g_sTmpShipName, so Utf8FormatName::TryCreate(g_sTmpShipName) is the correct consumer bridge. The fleet-name/authoritative UTF-8 path is structurally excluded for these villain ships. The g_playerName bridge remains the accepted legacy mirror; non-CP1251 player-name lifecycle concerns belong to the separate name-lifecycle R3 analysis. |
| 5. Index domains and reachability | **Source domains resolved; two runtime questions remain open** | Villain classes: top pirates 1–9, criminals 30–34, evil villains 40–42 with the corresponding name-array offsets. ORDINAL: sentinel −1, otherwise 12 entries. UPGRADE: bits 0–7. CITYNAME: 0–127, guarded −1 paths. RELATIVE: 0–3; nRelativesFound==4 is a latent OOB case whose runtime reachability is unconfirmed. DUELINGSKILL: 0–9, with −1 guarded at the relevant call. A negative mission index producing a character below 'A' and VQF_ShipUpgradeKnown with targetShip==-1 are preserved quirks; reachability of the latter is unconfirmed. |
| 6. VQ-42/VQ-43 Modern/Matching relation | **Resolved** | The #ifdef PIRATES_MODERN / #else upgrade loop has one SetText per build. Modern adds a two-column layout; Matching uses the single-column position. Both lexical sites remain in the 49-call inventory, while one logical call executes in each build. |

### Catalogue hash evidence

Four exact observed rows validate the legacy hash = hash*33 + (signed char)byte method, CP1251/ASCII handling and placeholder order: VQ-27 Wanted Criminal = 14822E12; VQ-45 Next = 002C831F; VQ-48 Exit = 0027E29A; VQ-35 Home port: @CITYNAME__MALE0 = 142D1E8F. Directly observed Russian families include hint name/ship/ordinal/city/skill forms, VQ-27, and summary-screen home-port, Next and Exit labels. These anchors validate the method, but do not establish exhaustive membership.

Representative computed keys (a computed value is not proof of an observed row):

~~~text
VQ-32                 F59E383E
VQ-34                 5EBCC801
VQ-33                 3823F2D6
VQ-47 MALE/FEMALE     923D9607 / 06889432
VQ-37 MALE/FEMALE     C9DADA6B / 6C33CB76
VQ-38 MALE/FEMALE     354655E5 / A7008A70
VQ-28 MALE/FEMALE     C6CF0C4D / DDF29F98
VQ-36                 72AAD879
VQ-42/43 UPG[0..7]    3754067C 53AB59DA D33F3047 71EF709A
                      AEEA38CA 776871C4 BA7F9A3C 7F05414F
VQ-26 ORD variants    CB76C261 / 16DE4A65 / CF6BF068
VQ-29 REL[0..3]       448A7FAF FDEBCA2C FDF24B41 EC3AD0C8
VQ-49                 BEAC9E6A
VQ-39 / VQ-40         AFAA2C6A / FFC5AD64
~~~

**Raw inline-LIST requirement:** VQ-41's source-less row 025B3FF1 could not be reconstructed from the normalized catalogue.tsv ship-type value. The key hashes raw Value bytes from text.ini; case or form can differ. The supplementary catalogue test must load text.ini as CP1251. It must also cover the NUM==1 literal rule for VQ-38/VQ-40, and all name/number/string placeholder multisets and source-order argument indices.

### Proposed production-linked coverage (not executed)

Target: villain_quests_utf8_check compiling the real VillainQuests.cpp, text stack, ShipSpawn.cpp, NameTables.cpp, Utf8Names* and CityQueries.cpp, with Modern/Russian resources, legacy CP1251, deterministic PiratesRand and narrow SceneModel/render/input/audio/pause-menu stubs.

- **VQ-A:** hint producer and summary fragments (VQ-01…31; 31 operations), real producer paths, scripted RNG, caller-owned buffer publication and whole-chain fallback without repeating quest/state/RNG effects.
- **VQ-B:** screen labels (VQ-32…48; 17 operations), publish/reset at every original DrawHudText boundary, preserve raw flag-name scratch and raw newline concatenation, exercise pages/hover/standalone/timing boundaries.
- **VQ-C:** defeated pirate (VQ-49; 1 operation), preserve local-copy lifetime, wrap/measure behavior and manual visual review.
- Supplementary source/catalogue contracts must enumerate 49 sites, preserve one Modern and one Matching alternative per conditional site, keep raw strcat newlines, compute h33 keys from raw text.ini, and verify placeholder multisets/order plus ORDINAL/RELATIVE/UPGRADE/DUELINGSKILL domains.

### Remaining questions and risk boundary

1. Exhaustive Russian catalogue membership for all 49 sites and full cross-product remains unobserved; the test proposal is not evidence that it passed.
2. The caller location of VQ-49 remains unlocated but is non-blocking for buffer ownership.
3. Runtime reachability of nRelativesFound==4 and VQF_ShipUpgradeKnown with targetShip==-1 remains unconfirmed. Preserve both quirks; do not fix them during migration without separate authorization.
4. Keep R-A append/reset and per-frame publication, R-C RNG/state non-reentry, R-D wrap/measurement and manual visual parity, English pirate-day decorations, and city-store reconciliation ordering as implementation constraints.

This revision supersedes the older unresolved-caller and generic-catalogue statements above where explicitly listed. The original source inventory, line references and historical baseline remain intact. No proposed test is claimed as executed and this audit does not authorize implementation.
