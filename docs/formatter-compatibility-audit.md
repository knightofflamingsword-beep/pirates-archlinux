# `formatter-compatibility-audit.md`

> **Historical snapshot:** This audit was performed against baseline
> `f5ee0c5a000a922c2d6a4d9f387b8c30fa2cca3d`. Since then:
> - **Formatter Package 1 complete:** PRs #115, #119 (146 active migrations, 13 frozen).
> - **Formatter Package 2 complete:** PRs #123, #124 (209 active migrations, three exclusions).
> - **Formatter Package 3 inventoried:** PR #122 (325 operations; implementation pending).
>
> The legacy/UTF-8 compatibility contracts below remain relevant to Package 3. This historical audit is not a current-main call-site inventory.


> **Current-status addendum — 2026-12-25 (not part of the historical audit above):** current main is `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`. PR #133 completed Package 3A (TradeScreen 17 + Shipwright 18 = 35 operations); PR #131 completed Package 3B (TownMenu::VisitTown, 20 operations); PR #132 separately completed six IntroScene narrative captions (Package 4A). The original compatibility findings and baseline below remain historical evidence and have not been rewritten.

**What the new consumer tests establish:**

- Package 3A registers 15 production-linked CTest scenarios through `formatter_package_3a_check`; it exercises real TradeScreen and Shipwright consumer paths, the production formatter, StringTable, wrapping and Russian catalogue data, including whole-chain legacy fallback cases.
- Package 3B registers 15 production-linked CTest scenarios through `townmenu_visit_utf8_check`; it exercises the real `TownMenu::VisitTown` path, including town-card composition and notification branches.
- IntroScene Package 4A exercises six captions through production shared caption/formatter helpers. It does not compile the full engine-heavy `IntroScene.cpp` translation unit.
- Read-only Package 3C (68 operations), 3D (84), 3E (83), 3F (33) and the two separately scoped residuals now have accepted audit/disposition records. This is analytical coverage only: these groups are not implemented and their proposed tests have not been executed. Package 3D B1 is closed for unmodified stock-game reachability; external edited/modded records remain outside that contract. Both residuals are UTF-8 candidates. Russian refusal translations are deferred outside this migration; preserve the current English-source fallback.
- These consumer tests are meaningful integration evidence, but they are not a general formatter-core parity suite and do not prove complete visual/runtime behavior.

**Remaining compatibility gaps after #131–#133:**

| Historical gap | Current status |
|---|---|
| 1. Side-by-side legacy/new parity on the same inputs | **Open.** Package 3A/3B tests exercise migrated consumers and expected results, but do not constitute a reusable core harness that drives both formatter pipelines over the same matrix and compares output. |
| 2. `OnTextFormatted` divergence tests | **Open at formatter-core level.** IntroScene #132 explicitly handles its required hook, but this does not characterize all legacy/new English pirate-day and Canadian-English differences. |
| 3. `m_output` / `g_strBuffer` integration contract | **Partially covered at consumer level.** #131/#133 exercise selected consumer publication and fallback paths; a dedicated reusable core test for the general mirror/buffer contract remains open. |
| 4. Real-catalogue non-ASCII `FormatUtf8Literal` test | **Open.** The synthetic-table test does not resolve the raw-UTF-8 versus legacy-code-page hash asymmetry. |
| 5. Legacy-quirk characterization | **Open.** No dedicated characterization suite pins stray-`@` passthrough, single-digit placeholder limits and single-use placeholder behavior in the legacy implementation. |
| 6. Invalid CP1251 `__VAR` value end-to-end | **Open.** The current catalogue is clean, but a negative production-linked fixture has not been added. |

Do not describe the Package 3 consumer tests as closing all six historical gaps. Preserve the original test matrix and implementation constraints below; the addendum only updates what later merged consumer work demonstrates.

**Analyst 3 — UTF-8 Formatter Semantic and Compatibility Audit**
Read-only analysis. No source, tests, resources, docs or CI were modified; no branch or PR created.

## 0. Baseline

| Item | Value |
|---|---|
| Repository | `knightofflamingsword-beep/pirates-archlinux` |
| `main` commit at audit time | `f5ee0c5a000a922c2d6a4d9f387b8c30fa2cca3d` — historical baseline (PR #111, merged) |
| `resources` submodule (gitlink) | `9670b872380232611887a65837e1841314b07fe7` |
| Merged work accounted for at current main | #104, #107, #109, #111, #115, #119, #123, #124 |
| Scope | Linux/Arch only; Windows input/IME/ACP out of scope |

### Files and functions inspected (current source, not the audit snapshot)

- `src/core/TextFormat.h` (full): `eTextTokenKind`, `eNameGender`, `Utf8FormatArgument`, `TextVariable` (`valuesAreUtf8`), `TextFormatter`, `PiratesTextFormatter`.
- `src/core/TextFormat.cpp`: `TextTranslates` (29), `LoadTokens` (74), `SetLanguage` (200), `FindVariable` (350), `SetTextArgs/AppendTextArgs` (361/371), `FormatV` (380), `FormatUtf8Literal` (420), `GenderSuffix`/`NamePlaceholderSuffix` (461/474), `FormatUtf8` (507), `ExpandTokens` (885), `Translate` (1001), `PlaceholderSuffixLength` (1016), `ResolvePlaceholders` (1039), `PiratesTextFormatter::OnTextFormatted` (1175), `SelectDefaultLanguage` (1234), `ParseNameRecord` (1257).
- `src/core/StringTable.h/.cpp`: `Open` (274), `Close` (391), `Lookup` (439), `LookupUtf8` (469), `LoadCatalogue` (139), `LoadDynamicCatalogue` (201), `Utf8ToCp1251` (117), `IsValidCatalogueUtf8` (104), `SuspendStringTables`/`ResumeStringTables` (597/607).
- `src/core/Cp1251.h`: `DecodeByte`, `EncodeByte`, `EncodeCodePoint`.
- `src/core/IniFile.h/.cpp`: `m_isUtf8` BOM flag (consumed by `LoadTokens`).
- `src/ui/PadGlyphs.h`, `src/platform/Gamepad.cpp` (`ShowGamepadReconnectScreen`, 549+), `src/ui/MessageBox.cpp` (Continue tip, ~402), `src/menu/OptionsMenu.cpp`, `src/platform/WinMain.cpp:1190` (`m_output = g_strBuffer`).
- Tests: `tests/test_textformatter_utf8_tokens.py`, `tests/test_textformatter_utf8.py`, `tests/test_string_table_utf8_lookup.py`.
- Data: `localization/ru/strings.tsv` (18 397 rows), `strings-dynamic.tsv` (6 843 rows), `text.ini`, `catalogue.tsv`.

---

## 1. Verified compatibility contracts

These hold identically in the legacy path (`FormatV → ExpandTokens → Translate → ResolvePlaceholders`) and the new `FormatUtf8`:

1. **Pipeline order.** Expand tokens → (if translating) hash expanded key → catalogue lookup → resolve generated placeholders. `FormatV` (380–392) and `FormatUtf8` (776–873) agree. On a lookup miss both fall back to the expanded source and still resolve placeholders.
2. **Token matching.** Longest token-name wins, ASCII case-insensitive prefix match. Legacy: `m_variables` qsorted descending (`CompareVariableNamesDescending`) + `FindVariable` `_strnicmp` (350–358). New: scan all, pick longest via `asciiEqualAt` (531–542, 618–627). Equivalent for the `[A-Za-z0-9_]` token names in `text.ini`.
3. **Placeholder spelling.** `@__NUM<n>`, `@__STR<n>`, `@__CHAR<n>`, `@<TOKEN><genderSuffix><n>`. Identical in `ExpandTokens` (916–982) and `FormatUtf8` (644–761). Verified against real catalogue rows (e.g. `@NPCNAME__MALE0`, `@__NUM0/@__NUM1`).
4. **Shared numeric counter.** `__NUM` and `__CHAR` share one index space (legacy `m_numbers`, new `numericValues`+`numericKinds`). Index assigned before insertion in both.
5. **`number == 1` stays literal** in both the expanded text and the lookup key (legacy 911–912; new 637–639), so translations can agree with "1".
6. **Name gender suffix is syntax, not data.** Resolver accepts any of the six suffixes for a name token and selects the argument by index only (legacy `PlaceholderSuffixLength` 1016–1036; new 806–866). `TTK_PERSON` + `NG_NEUTER` emits **no** suffix in both (legacy `NamePlaceholderSuffix` returns NULL; new leaves `suffix` empty).
7. **`__VAR` list values are inlined into the hashed key** (not placeholdered) in both paths (legacy 946–948 appends raw value; new 684–704 appends to `expanded` and `legacySourceKey`).
8. **Hash recurrence.** `hash = hash*33 + (signed char)byte`, unsigned 32-bit wrap. Legacy `Translate` (1006–1009), new `FormatUtf8` (780–781), new `FormatUtf8Literal` (441–444). **Empirically verified:** all 5 545 catalogue rows with a non-empty `source` match `h33(source.encode('cp1251'))` with signed-byte semantics; 0 mismatches.
9. **Lookup key is the configured legacy code page, not UTF-8 output bytes.** `FormatUtf8` builds `legacySourceKey` via strict `Cp1251::EncodeByte` / `Cp1252::EncodeByte` (558–574) selected by `PIRATES_LEGACY_CODEPAGE`. This is the contract that keeps catalogue hashing compatible while output is UTF-8.
10. **Empty translation is a successful lookup**, distinct from a miss (both `LookupUtf8` and `Lookup` return true with empty text; tests assert this).
11. **Pad-button markup (`<A>`, `<LB>`, …) is inert to the formatter.** Tags use `<…>`, not the `@` token prefix (`PadGlyphs.h`), so both paths pass them through verbatim; rendering is done later by `MeasureText`/`WrapText`/`DrawHudText`. No formatter-side insertion or collision.

**Conclusion:** for the Russian UTF-8 TSV catalogue and ASCII source literals, `FormatUtf8` reproduces the legacy lookup contract exactly. The compatibility surface that remains is in *side effects*, *failure policy*, and a *literal-path hashing asymmetry* — not in the token/hash core.

---

## 2. Behavior differences (old vs new) and affected Package 1 consumers

| # | Difference | Legacy | New | Package 1 impact |
|---|---|---|---|---|
| **D1** | Unknown / trailing `@` token | Emits literal `@`, keeps scanning, consumes no argument (900–901, 1069–1070) | **Hard fail**, output unchanged (628, 852) | Any consumer whose literal text contains a stray `@` (e.g. an email, or a malformed token) silently worked before and now fails. Rare in Package 1 literals; must be screened. |
| **D2** | `__CHAR` argument width | Single **byte**: `AppendChar((char)va_arg(int))` (943, 1065) | Full Unicode **scalar** via `AppendCodePoint` (669) | Only differs for non-ASCII char args. Package 1 uses ASCII chars (if any); low impact. |
| **D3** | `__NUM`/`__CHAR` kind check in resolver | No kind check; both index `m_numbers` (1060–1066) | Kind-tagged; mismatch → fail (823–831) | Only triggers if a translation swaps `@__NUM`↔`@__CHAR`. Real catalogue uses matching kinds; latent. |
| **D4** | `__VAR` index safety & encoding | **No bounds check** (947, OOB read on bad index); raw bytes appended, invalid CP1251 bytes tolerated | Bounds-checked; strict decode rejects `0x00`/`0xFFFD` (595, 686–703) | New is safer. A `text.ini` list value containing byte `0x98` (→U+FFFD) would now fail. Verified: current `text.ini` has **0** such bytes. Latent. |
| **D5** | Placeholder index width | **Single digit** (`text[5]-'0'`, 1056/1061/1075); ≥10 args misparse | Multi-digit `parseIndex` (791–805) | Package 1 calls have few args (<10). Differs only for ≥10 same-kind args; latent. |
| **D6** | Placeholder reuse | `RemoveAt` deletes the entry (1056, 1075); a repeated placeholder reads a removed/NULL slot | Values reusable (vector index) | New supports translations that repeat an argument; legacy could not. Improvement; tested. |
| **D7** | Resolver name-token kind filter | `FindVariable` matches **any** token kind (1068) | Restricted to `TTK_GENERIC..TTK_PLURAL` (843–844) | Edge case where a translation references a non-name token as a name placeholder. Latent. |
| **D8** | Catalogue projection | `Lookup` returns the **CP1251 projection**; rows not representable in CP1251 are absent → miss → English fallback (439–447, 190–195) | `LookupUtf8` returns exact UTF-8 for **all** rows (469–480) | For a translation containing out-of-CP1251 scalars, legacy shows English, new shows Russian (possibly with unrenderable glyphs). **Current catalogue: 0 such rows** → latent. |
| **D9** | En/em-dash folding | CP1251 projection folds `–`/`—` → `-` (`EncodeCodePoint`, Cp1251.h) | Exact `–`/`—` preserved | Visible punctuation change *if* a translation uses dashes. **Current catalogue: 0 dashes** → latent. Rendering of the preserved dash depends on the font bridge (Analyst 4). |
| **D10** | `OnTextFormatted` decorations | Always called (393): pirate-day word swap + interjection (English, Sep 19), Canadian ", eh?" (1175–1224) | **Never called** by either new API | **Russian: no-op** (decorations are English-only; `g_bTalkLikeAPirateDay` set only for English variants, 1236–1243). **English US/Canada consumers lose the easter eggs.** Affects any Package 1 English literal ≥32 chars (pirate) or ≥21 chars (Canadian). |
| **D11** | `m_output` / `g_strBuffer` mirror | `FormatV` copies result into `m_output` (394–413); `WinMain.cpp:1190` sets `m_output = g_strBuffer` | New APIs **do not write `m_output`** | **Highest-impact difference.** Many consumers read `g_strBuffer`, not the return value (e.g. `MessageBox.cpp` Continue tip: `SetText("Continue"); MeasureTextScaled(NULL, g_strBuffer); DrawHudText(NULL, g_strBuffer,…)`). Migrating such a call without copying the result into `g_strBuffer` draws stale text. |
| **D12** | Formatter state mutation | Mutates `m_text/m_format/m_names/m_strings/m_numbers`; not reentrant; returns `char*` into `m_text` | `const`, local buffers, returns owning `Utf8Text`; reentrant | Improvement. New calls do not corrupt legacy state, so incremental migration is safe. Consumers must not hold the legacy `char*` across calls. |
| **D13** | Non-TSV string tables | `Lookup` reads original `.STR`/STBL (449–465) | `LookupUtf8` returns false for non-TSV (470) → no translation | New API translates **only** the Russian TSV catalogue. Other languages (French/German/… using `.str`) would show English. Package 1 is RU+EN; acceptable but a hard constraint. |
| **D14** | **Literal-path hashing asymmetry** | `Translate` hashes the legacy-codepage bytes of the source | `FormatUtf8Literal` hashes the **raw UTF-8 source bytes** (442), *not* a CP1251 key | For **ASCII** literals UTF-8==CP1251 → fine. For a **non-ASCII** literal, the hash will not match the real catalogue (keyed by CP1251 bytes) → silent fallback to source. `FormatUtf8(source, {}, out)` does **not** have this problem (it builds a CP1251 key). The unit test `test_textformatter_utf8.py:90–96` bakes in UTF-8-byte hashing with a *synthetic* table, masking the real-catalogue mismatch. |
| **D15** | `@` in literal text | Passthrough | `FormatUtf8Literal` rejects **any** `@` (432), incl. `mail@example.com` (test 150) | Screen Package 1 literals for `@`. |
| **D16** | Empty source | `FormatV` skips expansion but still calls `OnTextFormatted` + mirrors empty | New returns true with empty output, no hook/mirror | Minor; combine with D10/D11. |

---

## 3. Risks by severity and confidence

| Risk | Severity | Confidence | Basis |
|---|---|---|---|
| **R-A (D11): stale `g_strBuffer` after migration** — wrong text drawn in menus/HUD/MessageBox | **High** | **Confirmed in source** | `WinMain.cpp:1190–1191`; `MessageBox.cpp:~402–418`; `OptionsMenu.cpp` `DrawHudText(NULL, g_strBuffer,…)` pattern. Reachable on every affected screen. |
| **R-B (D10): loss of pirate-day / Canadian decorations for English consumers** | Low–Medium | Confirmed in source; reachability of pirate-day requires Sep 19 runtime | `OnTextFormatted` 1175–1224; `SelectDefaultLanguage` 1234–1255. Russian unaffected (no-op). |
| **R-C (D14): `FormatUtf8Literal` non-ASCII literal silently untranslated** | Medium (latent) | Confirmed in source + test | 441–444 vs `FormatUtf8` 558–574; real catalogue keyed by CP1251 (verified 5 545 rows). Package 1 literals are ASCII → not currently triggered. |
| **R-D (D1/D15): stray `@` causes hard fail where legacy passed through** | Medium (latent) | Confirmed in source | 628/852/432. Requires a Package 1 literal containing `@`; none identified yet (Analyst 2 inventory to confirm). |
| **R-E (D8/D9): projection vs exact-UTF-8 divergence** | Low (latent) | Confirmed at StringTable level; **0 affected rows in current catalogue** | `Utf8ToCp1251`/`EncodeCodePoint`; scan: 0 projection failures, 0 dashes, 0 Ё/ё in `strings*.tsv`. Becomes live only when translations add such scalars. |
| **R-F (D13): non-Russian languages untranslated via new API** | Low for Package 1 | Confirmed in source | `LookupUtf8` 470. Package 1 scope is RU+EN. |
| **R-G (D4/D5/D6/D7): legacy resolver quirks** | Low (latent) | Confirmed in source | New is stricter/safer; real catalogue and Package 1 arg counts don't trigger. |
| **R-H: global `g_pStringTable` vs member `m_stringTable`** | Very low | Confirmed; production uses a single formatter | `Translate` uses global (1010); new uses member. `SetLanguage`/`Close` keep them consistent; `SuspendStringTables` only closes file handles, maps persist. |

No **confirmed reachable functional defect** was found in the formatter core for the Russian Package 1 path. The only **confirmed reachable** consumer-visible hazard is **R-A** (a migration-integration hazard, not a formatter bug).

---

## 4. Existing test coverage (already present)

- `tests/test_textformatter_utf8_tokens.py` — production-linked (compiles real `TextFormat.cpp`): all 14 token kinds; EN direct expansion; translation reorder/repeat + gender-suffix variants; no-table fallback; **real `strings.tsv` `__VAR` hash `0x0051D252`**; UTF-8-BOM vs CP1251 list values; non-CP1251 (emoji) fallback with no lookup; missing-translation fallback resolves placeholders; empty translation; `number==1`; PERSON-neuter; CP1252 list + legacy-key hash; and full failure-atomicity suite (missing/mismatched/extra args, unknown token, trailing `@`, malformed UTF-8, invalid scalars, list OOB, invalid gender, null output, out-of-range/malformed/family-mismatch/multi-digit placeholders).
- `tests/test_textformatter_utf8.py` — `FormatUtf8Literal`: valid literal, multibyte source (synthetic UTF-8-keyed table), miss, empty translation, English/no-table no-lookup, malformed/NUL/BOM rejection, `@` rejection, null output.
- `tests/test_string_table_utf8_lookup.py` — projection vs exact: Ё/ё preserved + dash folding (`– —`→`- -`); diacritics/non-BMP/combining marks → `legacy_found=false`, `utf8_found=true`; empty translation; dynamic catalogue; failed lookup atomicity; malformed/NUL/BOM rejection; duplicate-hash rejection; TSV-only specificity.

### Missing test coverage (gaps this audit identifies)

1. **No side-by-side legacy↔new parity test.** Existing tests exercise `FormatUtf8` in isolation; none drives `FormatV`/`ExpandTokens`/`Translate`/`ResolvePlaceholders` and `FormatUtf8` on the *same* inputs and asserts equal visible output (modulo D8/D9/D10).
2. **No `OnTextFormatted` divergence test** (D10): nothing asserts Russian is a no-op and English pirate/Canadian decorations are dropped by the new path.
3. **No `m_output`/`g_strBuffer` integration test** (D11/R-A): the consumer-side buffer contract is untested.
4. **No real-catalogue test for `FormatUtf8Literal` non-ASCII** (D14): the synthetic UTF-8-keyed table hides the CP1251-key mismatch.
5. **No legacy-quirk characterization** for D1/D5/D6 (stray `@` passthrough, single-digit index, single-use placeholders) to pin the *old* behavior the migration is allowed to change.
6. **No `__VAR` value with an invalid CP1251 byte** (D4) end-to-end (current `text.ini` is clean; a regression fixture would lock the stricter policy).

---


**Gap status as of baseline `39882858`:** Gaps 1, 2, 3, 4 and 6 remain open and require Package 3 production-linked coverage. Gap 5 is only partially mitigated at frozen Package 1/2 sites because they retain the legacy fallback; this is not a dedicated legacy-quirk characterization test and does not close the documented gap.

## 5. Production-linked test matrix (proposed; not created here)

All tests must compile and call the **production** functions (`TextFormatter::FormatV`, `ExpandTokens`, `Translate`, `ResolvePlaceholders`, `FormatUtf8`, `FormatUtf8Literal`, `StringTable::Lookup`, `LookupUtf8`, `PiratesTextFormatter::OnTextFormatted`) — not source-text assertions. Use a real `text.ini` token set and the real `strings.tsv` where a hash is asserted.

| ID | Case | Inputs | Expected |
|---|---|---|---|
| P1 | RU literal parity | ASCII literal present in catalogue, lang=RU | `FormatUtf8Literal` == `FormatV` result decoded from CP1251 |
| P2 | RU number parity | `"@NUM"` with n∈{1,2,42}, real token | identical text; n==1 literal in key (hash asserted) |
| P3 | RU list parity | `"@LIST"` index 0..N-1, CP1251 `text.ini` | identical; key includes CP1251 list bytes |
| P4 | UTF-8-BOM list | `valuesAreUtf8=true` fixture | new validates UTF-8; key re-encoded to CP1251; legacy bytes differ as documented |
| P5 | Placeholder reorder/repeat | translation with `@__STR1 … @__STR0 … @__STR0` | new resolves; legacy characterization shows single-use limit (D6) |
| P6 | Gender/plural variants | `__GEN/__PER/__SING/__PLUR` with M/F/N × S/P | suffix spelling + index identical; PERSON+N no suffix |
| P7 | Non-ASCII dynamic arg | `Utf8FormatArgument::String("Ёж 🌍")` | output valid UTF-8; if key unrepresentable → no lookup, fallback (assert `lookupCalls==0`) |
| P8 | CP1251 vs CP1252 hashing | same source under both `PIRATES_LEGACY_CODEPAGE` builds | key bytes + hash differ per code page; each matches its catalogue |
| P9 | Unrepresentable source scalar | literal with `🌍` via `FormatUtf8(src,{},out)` | `legacyKeyRepresentable=false`, fallback, output preserved |
| P10 | **Literal non-ASCII asymmetry** | `FormatUtf8Literal("Текст")` vs `FormatUtf8("Текст",{},out)` against a **CP1251-keyed** table | documents D14: literal misses, tokenized hits (or both miss if no such key) |
| P11 | Pirate-day decoration | lang=EN, `g_bTalkLikeAPirateDay=true`, text ≥32 chars | `FormatV` applies word swap/interjection; `FormatUtf8` does not (D10) |
| P12 | Canadian decoration | lang=EN_CANADA, text ≥21 chars | `FormatV` appends ", eh?"; new does not |
| P13 | RU no-op decoration | lang=RU, same texts | `OnTextFormatted` changes nothing; parity holds |
| P14 | Pad-tag passthrough | `"<A> SELL ALL"` + translation preserving `<A>` | tags byte-identical through both paths |
| P15 | Stray `@` | `"mail@example.com"`, `"@UNKNOWN"` | legacy passthrough; new hard-fail, output unchanged (D1/D15) |
| P16 | Failure atomicity | each invalid input | output sentinel unchanged; no partial publication |
| P17 | **Buffer contract** | consumer pattern `SetText → read g_strBuffer` vs `FormatUtf8 → (no copy)` | demonstrates D11: without explicit copy, `g_strBuffer` stale |
| P18 | Empty translation vs miss | catalogue row with empty translation | both return true/empty; distinct from fallback |
| P19 | Projection divergence | synthetic row `"Ёж – —"` and `"Café 🌍"` | `Lookup` folds dashes / misses non-CP1251; `LookupUtf8` exact (D8/D9) |
| P20 | Non-TSV table | original `.STR` fixture | `Lookup` translates; `LookupUtf8` false → new falls back (D13) |

---

## 6. Implementation constraints for Developers 1 & 2 (Package 1)

These are binding constraints to preserve user-visible behavior; they do **not** require formatter changes.

1. **Preserve the `g_strBuffer` contract (R-A, highest priority).** For every migrated call whose consumer reads `g_strBuffer` (MessageBox tips, menu labels, HUD), either:
   - keep `g_textFormatter.SetText(...)` for the buffer side effect, **or**
   - call `FormatUtf8`/`FormatUtf8Literal` and **explicitly copy** the resulting bytes into `g_strBuffer` (bounded, NUL-terminated) before `MeasureTextScaled`/`DrawHudText`.
   Do not assume the return value replaces the buffer. Audit each site for the save/restore pattern (`g_savedStrBuffer`) too.
2. **Literal path = ASCII only.** Use `FormatUtf8Literal` only for pure-ASCII literals with no `@`. For any non-ASCII literal, use `FormatUtf8(source, {}, out)` (correct CP1251 key) — never `FormatUtf8Literal` (D14). Screen literals for `@` (D15).
3. **Expect hard failures; provide a fallback.** The new APIs fail atomically where legacy never failed. Package 1 sites must guarantee valid tokens/args, or fall back to the legacy path / validated source on `false`. Do not publish partial output.
4. **English decorations (D10).** If a Package 1 English consumer must retain pirate-day/Canadian behavior, either keep the legacy path for that site or apply `OnTextFormatted` explicitly to the result. For Russian this is unnecessary (no-op). Flag any such site to the owner rather than silently dropping the easter egg.
5. **Do not touch the formatter core, `String`/`WideString`, the legacy save format, or `text.ini` encoding** as part of Package 1. The CP1251 `text.ini` + strict `EncodeByte` key path is the compatibility contract; leave it intact.
6. **Pad tags pass through.** Do not strip or re-encode `<A>`-style markup; it is renderer-owned (`PadGlyphs.h`). Ensure the UTF-8 result preserves the tag bytes verbatim.
7. **No `m_output` reliance in new code.** New APIs don't mirror to `m_output`; any shared helper that assumed the mirror must be updated on both sides together (keep helper + callers with one owner — coordinate with Analyst 2's partition).
8. **Reentrancy is safe but don't mix buffers.** New calls don't corrupt legacy formatter state (D12), but a legacy `char*` result is invalidated by the next legacy call; copy before reuse.
9. **Per-group acceptance:** each migrated screen renders identically in RU (byte-for-byte after CP1251 decode of the legacy result) and EN, with pad glyphs, widths and wrapping unchanged; add the parity tests P1–P3, P14, P17 for the group's sites; CI green (`python` + `linux-build`).

---

## 7. Unresolved questions and confidence

| Question | Status | Confidence |
|---|---|---|
| Does any Package 1 literal contain `@` or non-ASCII (triggering D1/D14/D15)? | Needs Analyst 2's verified inventory to cross-check | Medium — none found in spot checks (`MessageBox` "Continue", menu labels are ASCII) |
| Is `ShowGamepadReconnectScreen` reachable on the SDL3 Linux path? Source comment says PC "never reports" pad removal (Gamepad.cpp ~564) | Requires runtime reproduction | Low — comment may predate SDL3 hotplug; affects whether its formatting matters |
| Will future catalogue translations introduce dashes / out-of-CP1251 scalars (activating D8/D9)? | Latent; current scan = 0 rows | High for *current* state; unknown for future edits |
| Do any Package 1 English consumers actually depend on pirate-day/Canadian output? | Requires runtime (Sep 19) + consumer review | Medium |
| Exact font rendering of a preserved `–`/`—` scalar on the UTF-8 bridge | Owned by Analyst 4 (font/glyph audit) | Deferred |

**Overall confidence:** High for the token/hash/pipeline compatibility core (verified against source and 5 545 real catalogue hashes). High that **R-A (`g_strBuffer`)** is the dominant reachable migration hazard. The remaining differences are confirmed in source but **latent** for the current Russian catalogue and ASCII Package 1 literals. No formatter-core defect requiring a code fix was demonstrated; the recommended work is consumer-side integration discipline plus the parity/integration tests in §5.

---

## Current disposition of the six historical gaps — 2026-12-25

The six items above were originally recorded as missing formatter-core tests. They have now been individually assessed as migration gates or deferred test debt. They are not six identical blockers; this current disposition supersedes the earlier blanket-open wording for planning.

See [the canonical gap-disposition report](formatter-core-six-gap-disposition.md). In summary: reusable global parity, broad OnTextFormatted characterization, legacy-parser characterization and an invalid-CP1251 __VAR fixture are deferred until their relevant expansion or retirement gates; buffer publication is mandatory per consumer; and FormatUtf8Literal is restricted to pure-ASCII literals without @, with FormatUtf8(source, {}, output) used for non-ASCII source text.

The current strategy remains incremental: prove the real caller's complete buffer publication and whole-chain fallback, keep non-Russian paths on the legacy formatter, and do not confuse intentional API differences with parity failures. No source or test change was made by this disposition.
