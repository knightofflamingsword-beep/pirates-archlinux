# Formatter Package 3C — TownGossip read-only audit

**Status:** accepted analytical audit; closed for this scope. No implementation has been authorized.  
**Repository:** knightofflamingsword-beep/pirates-archlinux  
**Source baseline:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5  
**TownGossip.cpp blob:** 5413c283848128dc0d158ae59e5ca4d7b24a6923  
**Russian strings.tsv blob:** 4e244cd41c1c9e1bf416dfed169af35a1ab6a932  
**Russian text.ini blob:** 7d5c482a0a7954c0fd935ef17c279ef1d6800ce8  
**Platform:** Linux/Arch only.

This document records the accepted source audit and test design. It is not an implementation specification approval and does not close the wider Package 3 analytical phase.

## 1. Inventory and exact scope

TownGossip contributes 10 raw formatter operations:

| Helper | Source area | SetText | AppendText | Total |
|---|---|---:|---:|---:|
| CommentAboutNearbyVillainQuests | around lines 145, 169, 173 | 0 | 3 | 3 |
| CommentAboutDaughterOrUpgradeOrGoods | around lines 246–302 | 6 | 1 | 7 |
| **Total** | | **6** | **4** | **10** |

The accepted scope is these two helpers and their complete known callers. No other TownMenu, Tavern, Governor or TradeScreen operations are silently included.

## 2. Callers, output ownership and publication

### 2.1 Nearby villain quest remarks

The helper has one caller: DoShipBattle in CityQueries.cpp around lines 235–239.

- The caller resets g_strBuffer[0] to NUL before invoking the helper.
- It tries one city and tries the second only when the first helper call returns false.
- A successful helper call appends exactly one branch-specific villain format, then appends the literal Hmmmm continuation.
- Successful completion records LE_VillainSeenInCity and may call UpdateVillainQuestInfo when questIndex is greater than zero.
- The caller subsequently performs WordWrap(44, 0) and ShowCenteredMessage.

Branch argument contracts are deliberately different:

| Branch | Source argument sequence | Semantic mapping |
|---|---|---|
| A, TownGossip.cpp around line 145 | name, cityIndex, startingCity, daysAgo | villain, destination/queried city, starting city, days |
| B, around line 169 | name, cityIndex, daysAgo, destinationCity | villain, starting/observed city, days, destination city |

Branch B is guarded by startingCity != cityIndex returning false, so a successful branch-B call guarantees cityIndex equals startingCity. Do not normalize the two source argument sequences or swap their city meanings.

### 2.2 Daughter / upgrade / goods remarks

The helper has one known caller in Tavern.cpp around lines 358–359, in the bartender branch.

- The caller initially sets an introductory prefix.
- A successful goods, upgrade or daughter branch may replace that prefix with SetText; this overwrite is intentional and must not be converted to append.
- If the helper reaches the city-based fallback, it appends the remark to the existing introduction.
- The caller may invoke the helper a second time through its existing short-circuit OR / retry structure. Preserve exact evaluation order and rand() consumption.
- Do not alter the caller's dialogue selection, random branch, choice indices or side effects.

### 2.3 Formatter mirror and buffers

TextFormat.cpp FormatV maintains m_text as the most recent fragment and mirrors the composed result into m_output, which points to g_strBuffer (4096 bytes in WinMain.cpp around lines 1193–1194).

- SetText overwrites the mirror.
- AppendText appends at the current NUL terminator.
- Legacy overflow silently truncates; do not invent a new output-capacity contract as part of this migration.
- Early helper return-0 paths that occur before a formatter call leave the buffer unchanged.
- For CommentAboutNearbyVillainQuests, the caller owns the initial reset.
- MessageBox.cpp saves g_strBuffer before presentation and restores it afterward; the leading-space behavior is significant to option detection.
- g_savedStrBuffer is independently used by the Continue tip path; do not conflate it with the TownGossip output mirror.

## 3. Behavior and state invariants

The following are accepted source-level constraints:

1. Preserve the exact branch predicates and evaluation order, including the strict cityIndex > MAJOR_CITY_COUNT comparison. Index 44 is not remapped by a strict greater-than check.
2. The two city-selection cases are not equivalent: case 2 has different current-city / NoHarbour filtering from case 1.
3. In the upgrade search, g_curUpgradeOffered is assigned for each candidate before the upgrade-bit and distance checks. It may therefore change even when the helper eventually returns 0, and later candidates may overwrite it after bestCity is selected.
4. The rendered upgrade text recomputes the offered upgrade from bestCity; it does not simply print the final g_curUpgradeOffered value.
5. A return-0 helper path can leave the output buffer unchanged while still preserving the legacy global-state mutations. Tests must compare both return value / buffer state and relevant globals.
6. The daughter formats around lines 290 and 293, guarded by romanceProgress != RP_None, are unreachable with valid current state because the production candidate scan filters below RP_DancedWell and RP_DancedWell is 1. Keep them in the static source inventory; synthetic negative-state fixtures may exercise them, but do not claim ordinary production reachability.
7. Preserve the original city-name remapping, gender metadata, item and upgrade selection semantics, all rand() calls and their exact order.

## 4. Russian catalogue coverage

The accepted audit identifies 87 applicable catalogue keys for the ten source operations:

| Family | Keys | Placeholder shape / notes |
|---|---:|---|
| Villain branch A | 12 | Three name-token families × four destination/starting city gender pairs |
| Villain branch B | 12 | Three name-token families × four observed/destination city gender pairs |
| Goods, local | 16 | Four goods × local/nonlocal city gender × price 1 or greater than 1 |
| Goods, non-local | 16 | Four goods × local/nonlocal city gender × price 1 or greater than 1 |
| Upgrade SetText | 16 | Eight upgrades × city gender |
| Upgrade AppendText | 8 | Eight upgrades; no placeholders in the appended fragment |
| Daughter dynamic | 4 | Two dynamic variants × city gender |
| Literals | 3 | Fixed continuation / introduction strings |
| **Total** | **87** | |

### 4.1 Per-key placeholder sequence result

Exactly **one** of the 87 translations changes textual placeholder order. The other 86 preserve the source sequence.

| Key | Source sequence | RU sequence | Result |
|---|---|---|---|
| 306D04D1 | EVILNAME0 → CITYNAME1 → CITYNAME2 → NUM0 | EVILNAME0 → CITYNAME1 → NUM0 → CITYNAME2 | Benign indexed reorder |

The 306D04D1 translation belongs to villain branch A, uses EVILNAME and the male/male city-gender pair. Its indexed mapping remains correct: EVILNAME0 is the villain, CITYNAME1 is the destination city, CITYNAME2 is the starting city, and NUM0 is daysAgo.

The branch-B key D17701D0 has the same visible RU token order but is not a reorder: its source branch already supplies name → CITYNAME1 → NUM0 → CITYNAME2. Its CITYNAME FEMALE1 is the starting/observed city and CITYNAME MALE2 is the destination city.

All 87 keys are present. The multiset of (base token, numeric index) pairs matches the reconstructed expanded source key for all 87. No missing, duplicated, unexpected or out-of-range placeholder indices, and no gender-suffix mismatches were found. Gender suffixes are stripped only for placeholder identity comparison and are validated separately against the source fixture.

### 4.2 Catalogue-specific invariants

- All 32 goods translations preserve the required control byte 0x01.
- The Hmmmm continuation retains its leading space and newline.
- Price 1 and price greater than 1 use distinct catalogue keys; the price-1 rows use literal 1, while greater-than-1 rows carry the indexed numeric placeholder.
- RU catalogue source fields are optional and may be empty. For source-less rows, source placeholder sequences are reconstructed from the expanded legacy source template and its hash preimage, not inferred from an empty TSV source column.
- text.ini token definitions and linked value lists remain authoritative for token kind, gender and item / upgrade argument interpretation.

## 5. Placeholder resolver contract

Production TextFormatter::FormatUtf8 resolves placeholders using their explicit numeric indices. The textual occurrence order does not select the argument.

- Numeric placeholders such as @__NUM0 resolve from numericValues[0] and must have the expected numeric kind.
- Name placeholders resolve from nameValues[index]; a recognized gender suffix is consumed as token syntax before parsing the numeric index.
- Therefore the single 306D04D1 reorder is benign and must pass a production FormatUtf8 test when indexed arguments are otherwise correct.
- The resolver rejects malformed/out-of-range indices and numeric-kind mismatches.
- The resolver does not track index consumption. Repeated valid placeholders are substituted repeatedly; a valid argument omitted by the translation is simply not emitted. Do not claim runtime rejection for duplicate or missing indices.
- The resolver builds the resolved text locally and assigns the caller's output only after successful UTF-8 validation. An invalid placeholder failure must leave the previous output object unchanged.
- Static catalogue-contract tests must separately reject duplicated, missing or invalid placeholders by comparing the translation's multiset with the reconstructed source multiset.

## 6. Accepted production-linked test design (not yet implemented)

Proposed native target: town_gossip_utf8_check. CTest namespace: game.formatter_package_3c.town_gossip.<case>.

The base target should compile the real TownGossip.cpp and production formatter / UTF-8 / text stack, including String.cpp, Utf8.cpp, Utf8Text.cpp, Utf8FormatName.cpp, TextFormat.cpp, StringTable.cpp, IniFile.cpp, TextFile.cpp and TextWrap.cpp, with narrow engine-boundary stubs.

Test requirements:

- TG-01: source / translated parity, real Russian catalogue coverage, branch returns, buffer unchanged on the documented early return-0 paths, and preserved state/global side effects.
- TG-02: production FormatUtf8 test of the 306D04D1 benign reorder with distinct villain, destination city, starting city and daysAgo; assert indexed bindings and byte-for-byte expected localized output. Add D17701D0 as an order-preserving branch-B control, with FEMALE starting/observed city and MALE destination city.
- TG-03: goods / upgrade / daughter branches, SetText overwrite vs AppendText append, exact token arguments, price 1 vs greater-than-1, item and upgrade mappings, and rand() call/evaluation-order invariants.
- TG-04: caller buffer composition / wrapping / save-and-restore byte contract, including leading-space option detection.
- TG-05: indexed placeholder reorder behavior plus resolver negative cases and static source-contract validation. Runtime invalid index / wrong numeric kind should return false without changing output. Runtime duplicate or missing valid indices should be documented as accepted resolver behavior. Python static catalogue-contract tests should reject duplicate / missing / invalid placeholders; these are not runtime failures.

Use the actual RU catalogue and production formatter. The source-contract scan must compare both placeholder multiset and ordered sequence per key, whitelisting exactly 306D04D1 as the known reorder.

### 6.1 Test-boundary limitations

- The base target compiles real TownGossip.cpp. It reproduces the relevant CityQueries.cpp caller and Tavern.cpp caller buffer orchestration in a harness; it does not claim to compile those complete caller translation units.
- ShowMessageBox is not compiled in the base target. Its saved-text / option-detection / restore contract is tested as a byte-level contract.
- Any future extended target compiling actual callers must justify the added engine dependency closure; it is not required for the accepted base design.
- Keep tests deterministic and isolated. Do not change rand() consumption, gameplay state or source behavior to simplify fixtures.

## 7. Analytical disposition

TownGossip's ten raw operations are fully inventoried and the read-only audit is accepted. This does **not** authorize migration or close the overall Package 3 analytical phase.

Still pending in the wider roadmap:
- Package 3D — Tavern, 84 operations;
- Package 3E — Governor, 83 operations;
- disposition of the 35 separately scoped residual operations;
- project-wide consolidation and explicit owner approval before implementation.

No production files, tests or runtime behavior were changed by this audit.
