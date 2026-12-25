# Formatter Package 3C — `@UPGRADE` / `@UPGRADED` token alignment audit

**Status:** Focused read-only source audit complete; owner review pending  
**Source baseline:** `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`  
**Scope:** Verify the eight upgrade indices, their enum meaning, the Russian linked lists, and the source consumers/producers.  
**Method:** Static source and catalogue inspection only. No source, tests, assets, configuration or runtime behavior changed.

## Conclusion

For ordinary stock-game state, the pairing is **aligned by index 0 through 7**:

- `@UPGRADE[index]` is the Russian name of the upgrade represented by bit `1 << index`.
- `@UPGRADED[index]` is the corresponding Russian description of the effect.
- Both Russian lists contain eight entries in the same semantic order.
- TownGossip passes the same deterministic index to both tokens; Shipwright passes the same `m_upgrade` index to both; the additional `VillainQuests.cpp` consumer passes an index derived from the ship's upgrade bitmask to `@UPGRADE`.

The relationship is **not verified at runtime through the INI `Link` fields**. `TextFormatter::LoadTokens()` reads the `Type` and ordered `Value` keys but does not read or validate `Link`. Correct pairing therefore depends on both lists retaining the same eight-entry order. The typed UTF-8 formatter validates each list index against that list's own length, but does not validate the cross-list semantic pairing. The legacy formatter performs no list-index bounds check.

## Index-to-upgrade mapping

| Index | Enum / bit | Russian `@UPGRADE` | Russian `@UPGRADED` |
|---:|---|---|---|
| 0 | `SU_CopperPlating` = 0x01 | Медная обшивка | быстрее поворачивать |
| 1 | `SU_CottonSails` = 0x02 | Хлопковые паруса | ходить под парусами быстрее |
| 2 | `SU_TripleHammocks` = 0x04 | Тройные гамаки | брать на борт больше команды |
| 3 | `SU_IronScantlings` = 0x08 | Железный набор корпуса | лучше выдерживать повреждения |
| 4 | `SU_ChainShot` = 0x10 | Цепные ядра | повреждать паруса противника |
| 5 | `SU_GrapeShot` = 0x20 | Картечь | наносить урон команде противника |
| 6 | `SU_FinePowder` = 0x40 | Мелкозернистый порох | стрелять на большее расстояние |
| 7 | `SU_BronzeCannon` = 0x80 | Бронзовые пушки | стрелять точнее |

The source enum in `src/game/GameTypes.h` explicitly assigns successive powers of two to these eight flags (lines 119–131). Thus the token list index is the bit position, not the enum's flag value. `SU_AllUpgrades` combines all eight flags and is 0xFF.

## Russian token definitions and ordering

In `localization/ru/text.ini`:

- `[UPGRADE]` declares `Type = __VAR`, `Link = UPGRADED`, then eight ordered `Value` entries (lines 240–250).
- `[UPGRADED]` declares `Type = __VAR`, `Link = UPGRADE`, then eight ordered `Value` entries (lines 252–262).

The dynamic Russian catalogue independently corroborates the same semantic pair order in the eight complete shipwright-offer translations (lines 11855–11862 of `localization/ru/strings-dynamic.tsv`). Each translation pairs the name and effect shown in the table above.

### Runtime meaning of `Link`

`IniFile::Parse()` preserves key order when it appends parsed keys to the current INI group. `TextFormatter::LoadTokens()` then:
1. reads `Type`;
2. for `__VAR`, iterates the group's keys in their stored order;
3. selects keys named `Value` and appends them to that variable's value list.

The loader does not query the `Link` key and does not compare the two linked lists. The `Link` declarations document the intended relation, but do not enforce that relation at runtime.

For `FormatUtf8()`, `TTK_LIST` requires a typed `ListIndex` and checks that the index is smaller than the selected token's own list size. This makes out-of-range lookup fail cleanly for the modern typed path, but does not check that `UPGRADE[index]` and `UPGRADED[index]` remain a matching semantic pair. The legacy `ExpandTokens()` path computes `values->GetBase() + index` without checking either the lower or upper bound.

## Source consumers and producer paths

A focused scan of the relevant Town and Quest translation units found direct `@UPGRADE` / `@UPGRADED` call sites in **TownGossip, Shipwright and VillainQuests**. The previously accepted cross-cutting token table omitted the VillainQuests consumer; it is included here as a separate dependency, not as a new Package 3 inventory group.

### 1. TownGossip: paired name and effect

`src/town/TownGossip.h` defines `SHIP_UPGRADE_COUNT = 8`.

`GossipUpgradeOfferedIn(cityIndex)` returns:

`(g_cities[cityIndex].daughterBeauty + cityIndex) % SHIP_UPGRADE_COUNT`

The upgrade branch computes candidates with that helper, checks the player's ship using `1 << g_curUpgradeOffered`, then—after a valid `bestCity` is selected—calls `SetText` with `@UPGRADE` and `AppendText` with `@UPGRADED`, passing `GossipUpgradeOfferedIn(bestCity)` to both calls (TownGossip.cpp lines 182–186, 249–270).

For normal initialized game state, city indices are nonnegative and `daughterBeauty` is initialized to 0, 1 or 2 for major cities. The modulo-eight formula therefore yields 0..7. Both fragments independently recompute the same deterministic expression using the same `bestCity`, so the name and effect indices match. The earlier candidate scan's mutable `g_curUpgradeOffered` is not substituted for the final formatted value; the selected city's offer is recomputed at both formatting calls.

### 2. TownMenu → Shipwright: bit-position value

`VisitShipwright(cityIndex)` computes:

`(g_cities[cityIndex].daughterBeauty + cityIndex) % 8`

It passes this integer to `Shipwright`. A settlement substitutes the explicit no-upgrade sentinel `-1` (TownMenu.cpp lines 356–367). The constructor copies the integer into `m_upgrade` (Shipwright.cpp line 298); the header explicitly documents `m_upgrade` as the **bit number** of the offered upgrade, not the bitmask.

Shipwright uses `1 << m_upgrade` for bit tests and when applying the upgrade (Shipwright.cpp lines 518–520 and 1103–1108). Its token calls are guarded by `m_upgrade != SHIPWRIGHT_NO_UPGRADE` (line 610 onward), so the `-1` settlement sentinel does not reach the list formatter.

For the installed-upgrade description, the formatter passes `m_upgrade` twice to `@UPGRADE` and `@UPGRADED` (lines 612–623). Both the modern Russian UTF-8 path and its complete legacy fallback pass the same index twice (lines 626–674). The itemized list of upgrades owned by the shown ship iterates 0..7, tests `1 << upgrade`, and passes that zero-based index to `@UPGRADE` (lines 715–726). The upgrade-button description likewise passes `m_upgrade` (lines 833–840).

The source mapping in `GetUpgradeButtonModel()` uses `switch (1 << upgrade)` and maps the same eight indices to the eight enum flags (lines 1560–1579).

### 3. VillainQuests: lowest known upgrade and summary list

`src/quest/VillainQuests.cpp` defines `s_villainUpgradeCount = 8`.

In `GetVillainQuestInfo()`, the `VQF_ShipUpgradeKnown` case reads the ship's upgrade bitmask. When the mask is nonzero, it scans indices 0..7 and stops at the first set bit, then passes that bit-position index to `@UPGRADE` in the evil-villain, criminal, and pirate wording branches (lines 266–295). This chooses the lowest-index known upgrade, which matches the token's zero-based list order.

The villain-quest summary separately iterates upgrade indices 0..7, tests each `1 << upgrade` bit, and formats `@UPGRADE` for each present upgrade (lines 717–741). This also uses the list index, not the flag value.

The focused scan found no direct `@UPGRADED` use in VillainQuests: it consumes the upgrade-name list only.

## Bounds and malformed-state caveat

Normal source producers use the eight defined bits:
- the player ship reset assigns `SU_ChainShot | SU_GrapeShot`;
- villain ships use `SU_AllUpgrades`;
- other ship generation paths assign a random low-byte mask, OR named upgrade flags, or add `1 << (rand() % 8)`.

These paths support the ordinary-state domain of 0..7 for the list index.

There is one defensive edge in `GetVillainQuestInfo()`: if `Ship::upgrades` is nonzero but none of its low eight bits are set (for example, a malformed high-bit-only mask), the scan exits with `upgrade == 8` and passes that value to the legacy `@UPGRADE` list. The legacy formatter does not bounds-check the list index. This is not a valid `eShipUpgrades` mask and was not established as reachable through ordinary source-generation paths. It is recorded as a malformed-state hazard, not as a confirmed stock-game failure. This audit does not change or clamp it.

The modulo formulas in TownGossip and TownMenu also rely on normal city state; the inspected new-game initialization sets major-city `daughterBeauty` to `rand() % 3`. Arbitrary edited/corrupted city fields are outside the proven normal-state domain.

## Source evidence and blob SHAs

All files below were inspected at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.

| File | Blob SHA | Relevant lines |
|---|---|---|
| `src/game/GameTypes.h` | `d651048df9f3e808f25468682e243ba2474a25ba` | 119–132; 1064 |
| `src/game/GameState.cpp` | `2d727b7873081e62bc204c771045f1f0942d4aef` | 103–111 |
| `src/game/ShipSpawn.cpp` | `414a881790d590a4e08928f7cc285307e0f6c985` | 488–495, 622–643, 834–841, 871–875, 909–913 |
| `src/game/SaveGame.cpp` | `034983dfb2afc11392ef3f2b05cb05b743a88591` | 287–302 |
| `src/town/TownGossip.h` | `0390f7a05ca530cb5a8b7231e74a1c209ee6c48` | 17–20 |
| `src/town/TownGossip.cpp` | `5413c283848128dc0d158ae59e5ca4d7b24a6923` | 182–186, 249–270 |
| `src/town/TownMenu.cpp` | `f47d0e7427a8fde22727e9a54b8e4df0158b6257` | 62, 356–367, 810–813 |
| `src/town/Shipwright.h` | `54854481902f67dcdb2d72942d65caf77cf512ec` | 62–89 |
| `src/town/Shipwright.cpp` | `70dc8a18faf852b45a53d7f339572a70bc18a8d0` | 144, 298, 518–520, 610–674, 715–726, 833–840, 1103–1108, 1560–1579 |
| `src/quest/VillainQuests.cpp` | `bc4b0afbc11695c0969f6bd7d455d53a2098b1ef` | 40, 216, 266–295, 717–741 |
| `src/core/TextFormat.cpp` | `b645ace493752c935ac24b2be9ab3cfaffa81189` | 74–107, 684–689, 946–948, 1131–1136 |
| `src/core/IniFile.cpp` | `b0112cd3ba1e47ac8e751585e0c32970b624baba` | 118–140 |
| `localization/ru/text.ini` | `7d5c482a0a7954c0fd935ef17c279ef1d6800ce8` | 240–263 |
| `localization/ru/strings-dynamic.tsv` | `a8f4d7614c3911345ad1b5747f432fc15ef0848c` | 11855–11862 |
| `src/quest/Missions.cpp` | `7029ce5d53949d9ce77df76f348d06f51abf9ae8` | 38–41, 218 |

## Disposition

The eight-entry `@UPGRADE` / `@UPGRADED` semantic alignment is **confirmed for ordinary stock-game indices 0..7**. The open Package 3C producer-to-entry alignment check is closed.

The documentation must also record:
- `VillainQuests.cpp` is an additional direct `@UPGRADE` consumer, outside the previously listed TownGossip / Shipwright pair.
- The `Link` keys are not enforced by `LoadTokens()`; list order is the runtime contract.
- The typed UTF-8 formatter validates each list index separately; legacy list expansion does not validate bounds.
- The high-bit-only malformed upgrade-mask edge in `GetVillainQuestInfo()` is a caveat, not a confirmed normal-game defect.

This was a static audit. No tests, build, runtime or visual verification were executed. Harness choices and the Russian refusal-catalogue product decision remain separate and open; this audit does not authorize implementation.
