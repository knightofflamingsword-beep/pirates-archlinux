# UTF-8 Migration Audit

**Status:** living audit; not an implementation specification yet  
**Last updated:** 2026-12-23  
**Main at the time of this revision:** `c0a4d94c4c967ed23c275f7974c677265fa2eb77`  
**Latest shared audit baseline:** `448b6a9bbf8aca4a883a82b876ca8fd37a23c1d6`  
**Resources repository baseline used by the font and text-file audits:** `9670b872380232611887a65837e1841314b07fe7`

This document consolidates the UTF-8 migration findings received so far. It is intentionally a working record: verified source facts, agent-reported findings that still need revalidation, recommendations, and open questions are kept separate. Update it when additional audit reports arrive.

## 1. Repository and migration state

The project is not yet using UTF-8 as its general runtime string representation.

Current foundations merged into `main`:

| Change | Result | Commit |
|---|---|---|
| PR #77 — UTF-8 primitives | Strict UTF-8 scalar decode/encode, validation, code-point count and code-point-index-to-byte-offset helpers | `6fb02e6e843e414ecddf2c22c18c4346ba6a7573` |
| PR #78 — CP1251 compatibility | Explicit Unicode-code-point-to-CP1251 byte mapping, preserving legacy Ё/ё and dash normalization rules | `448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6` |
| PR #79 — StringTable integration | Reuses the shared UTF-8 decoder before converting catalogue text to legacy CP1251 runtime bytes | `2652aafb86fd52621cdc445b8f03fa15b1489471` |

PRs #77, #78 and #79 were squash-merged. PR #79 changes `StringTable` only; it does not migrate `String`, `WideString`, fonts, input, saves, or other runtime consumers.

**Current conceptual model:**
- Localization catalogues are UTF-8 source data.
- The current catalogue import path converts supported text into the legacy narrow-string representation.
- `String` remains byte-oriented; for Russian runtime text this is currently CP1251-oriented.
- Existing bitmap fonts and multiple UI/text paths assume one byte per glyph.
- UTF-8 primitives are available, but most existing text consumers have not been migrated.

## 2. String and encoding foundations

### 2.1. `String` and `WideString`

Source: `src/core/String.h`, `src/core/String.cpp`.

Verified on audit baseline `448b6a9`:
- `String` is `BasicString<char>`; `WideString` is `BasicString<wchar_t>`.
- A string allocation has a preceding `{capacity, length}` header and a NUL-terminated character buffer.
- `String::Length()` returns the stored narrow-element count, which is a byte count for `String`, not a Unicode code-point count.
- Generic slicing/indexing/copy operations work in stored elements. For narrow `String`, those are bytes.
- The project uses a 16-bit `wchar_t` ABI on Linux builds (`-fshort-wchar` is part of the existing build configuration); `WideString` therefore represents UTF-16 code units there, not a guaranteed one-unit-per-scalar Unicode string.
- Narrow/wide conversions use `%S` formatting and the CRT/winshim conversion behavior. They are not a UTF-8 conversion contract.

Useful source locations:
- `src/core/String.h:11-27` — storage header and NUL-termination contract.
- `src/core/String.h:66` — stored-element `Length()`.
- `src/core/String.h:247-259` — strlen/wcslen and aliases.
- `src/core/String.cpp:774-781` — `String::AssignWide`.
- `src/core/String.cpp:1087-1094` — `WideString::AssignNarrow`.

### 2.2. UTF-8 and CP1251 helpers

Merged source:
- `src/core/Utf8.h`, `src/core/Utf8.cpp`
- `src/core/Cp1251.h`

UTF-8 helpers are strict: malformed, truncated, overlong, surrogate, and out-of-range sequences are rejected. They operate on Unicode scalar values and expose byte offsets separately from code-point counts.

**Important boundary warning:** `Cp1251::EncodeCodePoint` is not a lossless persistence conversion. Its existing compatibility behavior folds Ё/ё to Е/е and selected dash characters to ASCII hyphen, and rejects unsupported scalars. This is appropriate only where those legacy catalogue/font compatibility rules are explicitly required. Do not reuse it for user names or save data where exact spelling must survive.

PR #79 now routes the StringTable UTF-8 import through `Utf8::DecodeNext` and then the compatibility CP1251 mapping. The runtime catalogue representation remains legacy narrow bytes.

## 3. Font and rendering audit

**Agent report baseline:** main commit `f5c5e451829d5e03be512a3a3f4a9cc7132b8471`; resources commit `9670b872380232611887a65837e1841314b07fe7`. These findings are useful but must be checked against the current main before implementation.

Reported findings:
- The actual wrapping implementation is in `src/core/TextWrap.cpp`; `WrapText` is in `src/ui/FFont.cpp`.
- Existing `.fnt` binary layout is unversioned: a count, 16-bit character identifiers, dimensions/line-height fields, then glyph records. The audited size formula was `40 + 26*n`.
- Existing glyph identifiers fit the legacy byte-oriented scheme. Current fonts cover Russian Cyrillic letters but omit Ё/ё as individual glyphs, European diacritics, and some punctuation.
- Rendering and layout functions such as `BuildFontText`, `MeasureText`, `WrapText`, `CountGlyphs`, and `VisibleCharacters` are byte-oriented.
- A Unicode-aware mapping alone is insufficient if iteration, measuring, wrapping, truncation, markup, and glyph lookup still operate on bytes.
- The agent recommended a code-point-keyed glyph map and a versioned new font format while retaining the old loader. Initial support should use precomposed glyphs; combining-mark positioning and complex shaping are separate work.

Migration implications:
1. Do not switch rendering to UTF-8 merely by changing glyph identifiers.
2. Keep the existing font loader for existing assets.
3. Define initial glyph coverage explicitly (Cyrillic including Ё/ё, Latin with European diacritics, typographic punctuation).
4. Treat full Unicode scalar handling as an architecture requirement, not a promise that every script will render correctly without shaping support.

**Revalidation needed:** repeat the audit against current main and confirm the exact set of shipped font resources before changing the format.

## 4. Text input audit

**Agent report baseline:** `f5c5e451829d5e03be512a3a3f4a9cc7132b8471`. Some source findings were later discussed against `448b6a9`, but the complete audit must be revalidated against current main.

Reported findings:
- The active player/ship name input path is in `src/menu/NewGame.cpp`, functions `EnterPlayerName` and `EnterShipName`.
- It consumes `g_lastCharTyped` into `String`, and uses narrow-string length/append/delete operations. Those operations currently assume byte-oriented characters.
- The SDL3 `SDL_EVENT_TEXT_INPUT` path in `src/platform/SdlHost.cpp` was reported to decode only two-byte UTF-8 sequences and replace/reject longer sequences; Cyrillic input was consequently lost.
- `SDL_EVENT_TEXT_EDITING` / IME composition was reported as unhandled.
- The Windows path uses `WM_CHAR`; the actual ANSI/code-page behavior must be traced rather than assuming it is always CP1251.
- `FxEditBox` and `NameKeyboard` were reported as unused/dead for the active name-entry flow; do not migrate them instead of the real `NewGame.cpp` path without confirming new call sites.

Migration implications:
1. Separate physical key events from committed text input.
2. Handle UTF-8 text input and IME composition explicitly on SDL.
3. Store/edit text by an appropriate Unicode-aware unit; code points may still be insufficient for user-perceived grapheme editing.
4. Keep keyboard navigation and control keys independent from inserted text.

**Revalidation needed:** inspect `SdlHost.cpp`, `Input.cpp`, and `NewGame.cpp` at current main; confirm whether the reported SDL behavior is still present.

## 5. Save-game and binary serialization audit

**Agent report baseline:** `448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6`. The most important findings below were spot-checked against the exact source at that commit.

### 5.1. Save-game strings

Source: `src/game/SaveGame.cpp`, `src/game/SaveGame.h`.

Verified:
- `LoadOrSaveStrings` writes an `int` length followed by exactly that many bytes from `String::m_chars`, then two integer metadata fields (`gender`, `plural`). No NUL terminator is written.
- The stored length is `String::Length()`, hence bytes for narrow strings.
- On read, the payload is copied into a `String` buffer and then assigned through its NUL-terminated pointer. Embedded NUL in a payload therefore truncates the effective string.
- The save header stores description length plus description bytes, player position, and `SAVE_FORMAT_MARKER = 100`. The loader treats a different first word as the old format.
- Save description length is capped at 4095 bytes. The player name is parsed from the description using `|` as a delimiter.
- The save code explicitly documents that saves should remain loadable by the original game.

Important source locations:
- `src/game/SaveGame.cpp:283-320` — `LoadOrSaveStrings`.
- `src/game/SaveGame.cpp:426-475` — save header and write path.
- `src/game/SaveGame.cpp:479-536` — load header and old-format detection.
- `src/game/SaveGame.h:14-18` — old/new save format marker.

String-bearing save fields include city names, player ship names, and the player name in the save description. The iron-man save name is stored in a fixed-size 64-byte buffer in the P64X extension.

### 5.2. Existing layout quirks that must not be casually fixed

Reported and source-checked:
- `g_elapsedGameTicks` is serialized twice in the current layout.
- `LoadOrSaveChampions` loops `count` times and calls `LoadOrSaveStrings(names, count)` each time. That creates a repeated whole-array layout; changing it would break existing champions files.
- P64X is an extension with chunks `(tag, byte count, payload)`; unknown chunks are skipped by the loader.
- The iron-man fight chunk is expected to be the last chunk before the END marker. `PatchIronManFightInSave` patches it positionally from the end of the file.
- The iron-man name is a fixed-size byte buffer; forced NUL termination can cut a future multibyte UTF-8 sequence.
- Save names also form filesystem paths, so changing their bytes affects filenames.

### 5.3. FxText and NiStream

Source:
- `src/ui/FxText.cpp`
- `src/ui/FxWidgetBase.cpp`
- `third_party/gamebryo-1.2.2/source/CoreLibs/NiMain/NiStream.cpp`
- `third_party/gamebryo-1.2.2/source/CoreLibs/NiMain/NiStream.inl`

Verified:
- `FxText::SaveBinary` writes a float version, font path length and bytes, text length and raw `m_text` bytes, then flags.
- `FxText::LoadBinary` reads the version but does not check it. It reads a font path into a 512-byte stack buffer without checking the incoming length against that capacity.
- `NiStream::SaveCString` writes a length and raw bytes from a NUL-terminated `char*`; `LoadCString` reads bytes and appends NUL. The string format contains no encoding marker.
- `FxWidget::SaveBinary` writes `m_kfmPath` as a fixed-size buffer.
- The NiStream string helpers are used for engine strings/identifiers as well as object-related data. Do **not** globally convert every NiStream CString to CP1251 or UTF-8 without classifying the field.

The actual presence of serialized `FxText` objects in shipped NIF assets was not established by the audit. Runtime save-call reachability was also not fully established.

### 5.4. File I/O and byte order

Verified from `src/core/FileStream.cpp`:
- `FileStream::Read/Write` and the buffered stream copy raw bytes; they do not decode or encode text.
- The narrow path route uses ANSI Win32 APIs such as `CreateFileA`; `OpenWide` formats a wide path into a narrow buffer through `%S`.
- Therefore UTF-8 file contents and UTF-8 filesystem paths are separate migration concerns.

Still unresolved:
- The full `NiBinaryStream` implementation was not traced, so cross-platform byte-order behavior for all NiStream scalar fields is not yet established.
- The exact `FileStream` buffering details were not relevant to text encoding, but malformed/short-read handling should be characterized separately.

### 5.5. Network

The serialization audit reported no active game networking implementation in the searched source paths and no Steam rich-presence text transmission. This was not a complete inspection of every third-party or winshim stub, so the safe statement is: **no active game text protocol was identified in the audited source**, not that every possible networking-related symbol is absent.

## 6. Other reported risks and recommendations

- `String::Encrypt/Decrypt` is a reversible byte-wise +1/-1 transform used in the configuration/persistence area. Its exact caller/file format path still needs verification; it is not an encoding conversion.
- The asset-name hash/CRC path may depend on CP1251 bytes and ASCII case normalization. This must be audited before changing bytes used as resource lookup keys.
- Do not use the catalogue CP1251 compatibility encoder for user-entered names or save-game text because it is intentionally lossy.
- Do not add heuristic encoding detection to persisted formats. Use explicit known format/version boundaries.
- Keep old save and resource formats byte-compatible unless there is an explicit new format/version.
- Separate text payload encodings from resource identifiers, paths, internal keys, and binary structure fields.

Potential hardening issues found incidentally (separate from UTF-8 migration):
- `FxText::LoadBinary` trusts the serialized font-path length when writing into `char fontPath[512]`.
- `LoadOrSaveStrings` trusts a serialized length when requesting a buffer/read; a corrupted file can request an unreasonable allocation. Add appropriate validation in a separate hardening task, with compatibility constraints understood first.

## 7. Provisional migration constraints

These are constraints inferred from the received audits, not a final implementation plan.

1. **Do not change `String` representation yet.** The active runtime has multiple byte-oriented consumers.
2. Keep existing UTF-8 primitives as shared low-level utilities.
3. Keep UTF-8 catalogue input separate from the current lossy CP1251 compatibility adapter.
4. Do not globally convert every `char*`, NiStream CString, resource path, or hash key.
5. Define explicit adapters for each classified boundary: user-visible text, legacy save fields, font glyph lookup, filesystem paths, asset identifiers, and engine object names.
6. Existing save files and shipped binary resources must remain readable. New encodings require explicit versioning or new fields/chunks.
7. For persisted user names, use a lossless conversion policy; do not fold Ё/ё or punctuation.
8. Build golden-master byte fixtures before touching any existing binary layout.
9. Migrate one consumer group at a time and test each boundary independently.

## 8. Outstanding audits and verification work

| Area | Status | Required follow-up |
|---|---|---|
| Font/render pipeline | Agent report received on older baseline | Revalidate resource inventory, exact glyph map and rendering call graph on current main |
| Text input | Agent report received on older baseline | Revalidate SDL3 text input, Windows WM_CHAR/code-page behavior and active NewGame flow |
| Save-game / binary serialization | Agent report received on `448b6a9`; critical paths spot-checked | Finish NiBinaryStream byte-order, asset hash, .pse, and NIF/FxText consumer questions |
| Text-file encoding/import | Report received on main `448b6a9` and resources `9670b87`; source and pinned-resource inventory complete | Revalidate important consumers on current main; resolve external/third-party readers and the `waterheights.txt` format before migration |
| String/WideString API semantics | Report received on 448b6a9; source audit complete, runtime harness not completed | Revalidate key call sites and CRT behavior on current main; resolve %S policy and buffer-safety prerequisites |
| Localization system | Report received; findings recorded below (baseline `448b6a9`, resources `9670b87`) | Revalidate critical runtime paths on current main; resolve scope gaps caused by the truncated audit brief |
| Unified test plan | Pending | Merge recommendations from all reports into one prioritized regression plan |

## 9. Sources and relevant merged changes

- [PR #77 — UTF-8 primitives](https://github.com/knightofflamingsword-beep/pirates-archlinux/pull/77)
- [PR #78 — CP1251 compatibility](https://github.com/knightofflamingsword-beep/pirates-archlinux/pull/78)
- [PR #79 — shared decoder in StringTable](https://github.com/knightofflamingsword-beep/pirates-archlinux/pull/79)
- [Main commit when PR #80 was merged](https://github.com/knightofflamingsword-beep/pirates-archlinux/commit/c0a4d94c4c967ed23c275f7974c677265fa2eb77)
- [Serialization audit baseline](https://github.com/knightofflamingsword-beep/pirates-archlinux/commit/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6)
- [Font audit code baseline](https://github.com/knightofflamingsword-beep/pirates-archlinux/commit/f5c5e451829d5e03be512a3a3f4a9cc7132b8471)

## 10. Update rules

When a new audit arrives:
1. Record its exact main/resources commit baselines.
2. Separate verified source facts from agent interpretation and recommendations.
3. Revalidate older-baseline findings against current main before treating them as current facts.
4. Add high-impact findings to the relevant section and update the status table.
5. Record any superseded conclusions instead of silently deleting them.
6. Keep implementation decisions out of this audit until the cross-audit migration plan is agreed.


## 11. Localization system and translation compatibility audit

**Agent report received:** 2026-12-23  
**Main repository baseline:** `448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6`  
**Resources repository baseline:** `9670b872380232611887a65837e1841314b07fe7`  
**Submodule relation:** the `resources` gitlink in the main repository baseline points exactly to the resources commit above.  
**Audit mode:** read-only; no source, test, or resource changes were made.

The following records the findings delivered by the agent. They are attributed to that baseline and are not automatically claims about later code. The agent noted that the audit task text it received was truncated in the middle of its original section 4; the delivered report nevertheless covers localization architecture, catalogue inventory, formatting/token behavior, hash-key context, validation, and migration implications. Requirements not visible in the received brief must not be assumed to have been exhaustively audited.

### 11.1. Actual language/resource inventory

The code declares 11 language IDs:

| Language | ID |
|---|---:|
| Dutch | 4 |
| English US | 6 |
| English UK | 7 |
| English Canada | 9 |
| French | 13 |
| German | 17 |
| Italian | 23 |
| Russian | 25 |
| Portuguese | 30 |
| Brazilian Portuguese | 31 |
| Spanish | 36 |

The enum and `localization/README.md` describe the language scheme, not proof that all translations are shipped. In the audited main-repository tree, the only actual localization directory is `localization/ru`. The resources repository contains the English source assets under `Assets/lang0`; only one `.STR` file was found in the complete resource tree: `Assets/lang0/str_enc.str`, reported to contain five Canadian-English entries.

Actual audited situation:
- English US (ID 6) is the source language; source strings are embedded in code and no separate runtime translation table is required.
- Russian (ID 25) is the only full localized overlay in the audited repository tree.
- English Canada (ID 9) has a small dialect table, not a complete language catalogue.
- The other declared languages have IDs/documentation entries, but no corresponding language overlay or full `.STR` catalogue was found in the two audited repositories.

The main language enum is in `src/core/TextFormat.h`; the declared folder scheme is in `localization/README.md`.

### 11.2. Localization architecture

Localization is composed of multiple mechanisms, not one uniform catalogue:

| Subsystem | Source/resource | Role |
|---|---|---|
| Code-embedded strings | `strings.tsv` | Translations for strings passed through `g_textFormatter` |
| Dynamic strings | `strings-dynamic.tsv` | Translations for strings formed after localized `text.ini` values have been expanded |
| Runtime tokens | `text.ini` | Token names, argument types, and variant values |
| Legacy string table | `.STR` | Indexed legacy translation format |
| Loose-file overlay | `localization/<tag>/` | Replaces selected original game resources |
| Timed subtitles | `piratesopening*_enu.txt` | Intro-video subtitle records |
| Name lists | City/ship/pirate names and related files | Localized names and name data |
| Long text | `opedia_<lang>.txt`, `Credits_<lang>.txt` | Pirateopedia and credits |
| Pedia presentation assets | Language-suffixed assets | Localized helper images/assets |

The architectural center is the global `PiratesTextFormatter g_textFormatter`, defined in `src/core/TextFormat.cpp`. Important files are `src/core/TextFormat.h/.cpp` and `src/core/StringTable.h/.cpp`.

#### Language selection

The report traces selection through `TextFormatter::SelectDefaultLanguage()`, called from `InitEngine()` in `src/platform/WinMain.cpp` after the base asset index has been created.

Reported selection sequence:
1. Create the base `AssetIndex` for `resources/Assets`.
2. Read the system language.
3. Map it to a game language ID.
4. Mount the corresponding language loose-file overlay, when present.
5. Check for the translation table/locale resources.
6. Call `SetLanguage()`.
7. Load token definitions from `text.ini`.

Windows uses `GetUserDefaultLangID()`. On Linux, the shim checks `LC_ALL`, then `LC_MESSAGES`, then `LANG`, defaulting to `en_US` when unset. The report notes that the shim recognizes additional locales such as Japanese, Korean, Chinese, Traditional Chinese and Polish, while the game's language-selection switch has no matching branches for them; the game therefore falls back to English US.

No general `Language` setting was found in the game's `Config.ini`, and the Options menu has no general language selector. The separate `Canuck` flag relates to Canadian-English behavior, not arbitrary language selection. Language is selected at startup; changing the system locale and restarting is the normal route described by the audit.

#### Overlay precedence

The reported `AssetIndex` behavior searches additional mounted indexes from newest to oldest, then searches the base index. Thus a localized overlay can replace a subset of resources while missing files fall through to the original English assets.

This permits an incomplete overlay without requiring a full copy of every original resource. It also means overlay order is part of the localization contract and must not be changed casually.

#### Runtime table loading and missing-translation behavior

Two translation-table mechanisms coexist:
- UTF-8 TSV catalogues are read eagerly into the runtime lookup map. Loading `strings.tsv` also loads `strings-dynamic.tsv` into the same map.
- Legacy `.STR` data uses a separate indexed/lazy path with cached record loading.

For an absent hash entry, the reported `TextFormatter::Translate()` behavior keeps the input string after token expansion. It does not search another language catalogue. If the table cannot be opened, translation is disabled and original strings remain usable.

Because localized `text.ini` values may already have been expanded, an untranslated sentence can combine original English wording with Russian token values. This is a consequence of the current formatting order, not a secondary-language fallback mechanism.

### 11.3. TSV catalogue inventory and statistics

The agent parsed quoted, tab-separated, and multiline fields rather than treating physical lines as individual records.

| File | Records | Unique keys | Empty translations |
|---|---:|---:|---:|
| `strings.tsv` | 18,397 | 18,397 hash keys | 0 |
| `strings-dynamic.tsv` | 6,843 | 6,843 hash keys | 0 |
| `catalogue.tsv` | 662 | 662 composite `resource + key` pairs | 0 |

The two runtime hash catalogues contain 25,240 unique keys in total, with no overlap between static and dynamic files and no duplicate hashes reported.

`catalogue.tsv` is a different mechanism: it is used to generate translations for separate resources, not for direct runtime hash lookup.

| Resource in `catalogue.tsv` | Records |
|---|---:|
| `text.ini` | 636 |
| `piratesopening1_enu.txt` | 17 |
| `piratesopening2_enu.txt` | 9 |
| **Total** | **662** |

#### Static `strings.tsv`

Header fields: `hash`, `source`, `translation`, `source_encoding`.

| Property | Count |
|---|---:|
| Total records | 18,397 |
| Non-empty `source` | 5,545 |
| Missing `source` | 12,852 |
| `source_encoding=cp1251` | 5,211 |
| `source_encoding=cp1252` | 334 |
| Empty translations | 0 |
| Duplicate hashes | 0 |

There is one record whose translation consists only of a newline/whitespace. It is not an empty TSV field and should not be automatically treated as an invalid empty translation. Nine records have identical source and translation; examples include interface labels such as `Ctrl` and `Shift`, which may intentionally remain unchanged.

**Important limitation:** 12,852 static translations lack their source phrase. For those rows, automatic tooling cannot verify semantic correctness, original placeholder counts, source/hash consistency, or whether the translation still corresponds to the current game string.

#### Dynamic `strings-dynamic.tsv`

| Property | Count |
|---|---:|
| Total records | 6,843 |
| Records with `source` | 6,843 |
| `source_encoding=cp1251` | 6,819 |
| `source_encoding=cp1252` | 24 |
| Empty translations | 0 |
| Duplicate hashes | 0 |

Dynamic source phrases may already contain localized token expansions. For example, an English sentence template can contain a Russian city-type value after `__VAR` expansion. Therefore this catalogue is not a redundant copy of ordinary English source phrases; it describes expanded strings created at runtime.

#### `text.ini` structure

The source and Russian overlay were reported to have the same structural totals:
- 72 groups in each file.
- 72 `Type` declarations.
- 636 `Value` entries.
- Type distribution: 1 `__NUM`, 1 `__CHAR`, 5 `__MALE`, 2 `__PER`, and 63 `__VAR`.
- No missing `Type` declarations and no empty `__VAR` value lists were reported.

Equal structure/counts do not establish that every translation is semantically correct or that all individual source values still match.

#### Limits of source-vs-Russian catalogue comparison

No complete English US runtime hash catalogue was found in the audited repositories. English US source strings live in code. The five-entry Canadian `.STR` file is not an English reference catalogue.

Consequently, the audit cannot truthfully calculate the complete set of missing Russian hashes, extra/unused Russian hashes, or all stale translations by comparing against an English hash table. The 12,852 source-less rows also cannot be classified as used/unused based on the TSV data alone.

### 11.4. Token expansion, placeholders, and formatting contract

The runtime translation mechanism is not a general printf-placeholder substitution system. `SetText()` and `AppendText()` accept game-specific tokens; `ExpandTokens()` reads token types and values from `text.ini`.

Reported token types include:
- `__NUM` — numeric argument, represented during translation by placeholders such as `@__NUM0`.
- `__STR` — string argument.
- `__CHAR` — character argument.
- `__VAR` — a value selected from a list in `text.ini`.
- `__GEN` and `__PER` — gender-aware name/value forms.
- `__MALE`, `__FEMALE`, `__NEUTER` — explicit gender variants.
- `__MP`, `__FP`, `__NP` — gendered plural forms.
- `__SING`, `__PLUR` — singular/plural variants.

Arguments are passed positionally by the caller, but translations may reorder placeholders while retaining their indexes. A translation can therefore change word order without changing the order in which the source code passes arguments.

A special `__NUM` behavior is reported: the value 1 can be inserted literally as `1`, while other numeric arguments remain placeholders. This enables translations to distinguish singular forms from other quantities. Preserve this behavior during any translator refactor.

The reported formatting sequence is:

```text
SetText / AppendText
        |
        v
ExpandTokens
        |
        v
Translate
        |
        v
ResolvePlaceholders
        |
        v
OnTextFormatted
```

This order is a compatibility contract:
- `ExpandTokens` creates the expanded lookup input and captures arguments.
- `Translate` hashes/looks up that expanded input.
- `ResolvePlaceholders` inserts the captured values into the translated template.
- `OnTextFormatted` applies additional postprocessing, including reported Canadian-English and special-day behavior.

A UTF-8 migration must not silently change which byte/string sequence is hashed, move translation before token expansion, or resolve placeholders before lookup.

The translator's runtime placeholders are distinct from printf formats such as `%s`, `%d`, or `%f`. The audit found no separate printf-style placeholder substitution mechanism in the runtime translation path. Other formatting systems in the game remain separate.

### 11.5. Multiline records and resource-specific markup

`ParseTsv()` in `StringTable.cpp` supports quoted fields, doubled quotes, and physical newlines inside quoted fields. A TSV parser that assumes one physical line per record would corrupt valid catalogue entries.

Localization resources also use different grammars; they are not one generic markup format:
- Game strings use `@TOKEN` and translator placeholders such as `@__NUM0`.
- Pirateopedia uses article/section markers such as `%Title%`, `%%Section`, image descriptions beginning with `#`, and links such as `<L:target>label</L>`; `PediaText.cpp` has its own parser and formatting behavior.
- Credits use separate directives of the form `|100|...`; the build tool validates the pipe-delimited structure and numeric parameter.
- Intro subtitles are timed records; the translated text is the fifth field. The overlay generator checks that the original phrase still matches before replacing it.
- `text.ini` values may contain escapes that are processed by `Unescape()`.

The shared UTF-8 layer should not require prematurely merging these distinct resource formats or parsers.

### 11.6. Hash keys and contextual limitations

The report states that the runtime lookup key is computed from the expanded string, using a rolling hash equivalent to:

```cpp
hash = hash * 33 + *c;
```

Therefore the key is derived from the exact expanded text, not from a stable symbolic identifier such as `MENU_NEW_GAME`.

Consequences:
- Text, whitespace, punctuation, and newlines affect the key.
- Changes to token values or expansion order can change dynamic keys.
- Identical expanded strings in different call sites share one hash and cannot receive different context-specific translations through the current catalogue schema.
- Small edits to source wording can orphan an existing translation even when the meaning did not change.
- The TSV schema has no explicit screen/callsite/context namespace.

A full count of repeated call-site phrases cannot be established from the catalogue alone; it requires call-site/runtime instrumentation or systematic extraction of formatter inputs.

### 11.7. Validation already present and remaining blind spots

The audit identified existing validation scripts/tests covering:
- TSV syntax and duplicate hashes.
- Translation presence and source-encoding labels.
- Source hash correctness where a source phrase exists.
- Placeholder multiset compatibility.
- Valid token/group references in translations.
- Gender and plural suffix constraints.
- Selected numeric agreement rules and known Russian regression cases.
- Pirateopedia structure and internal links.
- Credits formatting directives.
- Name-list structure and gender markers.
- Required localization resource presence.

Reported placeholder comparison:
- `strings.tsv`: zero placeholder mismatches among the 5,545 entries with source text.
- `strings-dynamic.tsv`: zero placeholder mismatches among all 6,843 entries.

The agent also reports checking simple printf-like patterns for source-bearing rows, with no mismatches found; this is not evidence that printf placeholders are part of the runtime translation engine.

Blind spots:
1. 12,852 static rows have no source phrase, so source/hash and placeholder compatibility cannot be checked for them.
2. There is no complete English US runtime hash catalogue for set-difference analysis.
3. Static automation cannot prove semantic quality or that every translated source remains current.
4. The audit did not run the entire test suite or perform an end-to-end playthrough.
5. Some text appears only in external resources or rare gameplay situations; a full playthrough is needed to reveal all missing localization coverage.

### 11.8. UTF-8 migration constraints from this audit

1. **Do not change the hash-key algorithm as part of the encoding migration.** Keep the same expanded text as lookup input until a separate, explicit key migration is designed.
2. **Preserve the order** `ExpandTokens → Translate → ResolvePlaceholders → OnTextFormatted`.
3. **Preserve the distinction** between static and dynamic catalogues. Dynamic hashes depend on already-expanded localized token values.
4. **Do not treat the source-less static corpus as validated.** Keep its uncertainty visible; restoring source phrases or establishing actual runtime usage is a separate data-quality task.
5. **Do not merge resource grammars prematurely.** TSV, `.STR`, INI, timed subtitles, Pirateopedia and Credits have separate structures and consumers.
6. **Preserve fallback to the original expanded string** when a translation key is absent, unless a separately reviewed localization policy changes this.
7. Keep existing catalogue files as UTF-8 source data where they already are; the UTF-8 runtime migration need not change their schema by default.
8. Treat language inventory/packaging separately from the enum: declared language IDs do not prove that translation assets exist.

### 11.9. Follow-up items

- Revalidate `SelectDefaultLanguage`, locale mapping, overlay precedence, StringTable loading and missing-key behavior on current main.
- Decide whether the 12,852 source-less static rows can be linked back to source phrases or runtime call sites.
- Consider a report-only/runtime extraction tool for collecting the actual expanded strings and their call sites; do not alter the existing key algorithm during UTF-8 work.
- Preserve dynamic-catalogue generation inputs from localized `text.ini` values.
- Keep the separate resource overlay and its fallback behavior intact.
- Add a dedicated source/usage inventory before attempting to remove apparently unused translations.
- Confirm language-resource packaging separately from declared language IDs.

### 11.10. Source files and audit references

The agent's report identifies these relevant sources at the audited main baseline:
- `src/core/TextFormat.h` / `src/core/TextFormat.cpp` — language IDs, token types, formatter lifecycle, translation and placeholder resolution.
- `src/core/StringTable.h` / `src/core/StringTable.cpp` — TSV parsing, static/dynamic tables, legacy `.STR` loading, lookup.
- `src/platform/WinMain.cpp` — startup language selection and token loading.
- `linux/winshim/kernel.cpp` — Linux system-language mapping.
- `src/core/AssetIndex.cpp` — loose-file overlay mounting and asset lookup priority.
- `localization/README.md`, `localization/ru/README.md` — documented locales and RU resource notes.
- `tools/localization/test_full_localization_audit.py`, `tools/localization/test_ru_catalogue_regressions.py` — catalogue/translation regression validation.
- `PediaText.cpp` and localization build tools — resource-specific Pirateopedia/Credits grammar.

Useful baseline links:
- [Main audit baseline](https://github.com/knightofflamingsword-beep/pirates-archlinux/commit/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6)
- [Resources audit baseline](https://github.com/knightofflamingsword-beep/pirates-archlinux-resources/commit/9670b872380232611887a65837e1841314b07fe7)
- [TextFormat.h](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6/src/core/TextFormat.h)
- [TextFormat.cpp](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6/src/core/TextFormat.cpp)
- [StringTable.cpp](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6/src/core/StringTable.cpp)
- [AssetIndex.cpp](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6/src/core/AssetIndex.cpp)
- [Localization README](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6/localization/README.md)



## 12. String and WideString API semantics audit

**Agent report received:** 2026-12-23  
**Main repository baseline:** 448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6  
**Scope:** src/core/String.h, src/core/String.cpp, CRT/winshim conversion paths, and source-level consumer inventory.  
**Audit mode:** read-only. The auditor reports that no production code, tests, resources, documentation, branches, commits, or PRs were changed.  
**Evidence qualification:** findings marked verified were derived from the source at the exact baseline. The auditor attempted to build an empirical harness, but its run did not complete. No runtime measurements are claimed. Existing tests were inspected, not reported as executed in this audit.  
**Relationship to PR #79:** deliberately excluded. This audit describes the pre-PR-#79 state in which StringTable had not yet adopted the shared UTF-8 decoder.  
**Prior document note:** the agent found docs/string-usage-audit.md tied to a different commit (d8ce9db8…) and treated it as an unverified secondary source; the findings below are attributed to independent source inspection at this baseline.

### 12.1. Storage and API contract

Verified by the agent in String.h / String.cpp:
- String is BasicString<char>; WideString is BasicString<wchar_t>. Both use the same template implementation and a preceding allocation header containing capacity and length.
- Length and capacity are measured in stored elements. For narrow String, this means bytes; for WideString, it means wchar_t code units.
- The underlying m_chars buffer is public. The agent counted roughly 905 source-tree references, making direct buffer access the main route through which byte-oriented assumptions leak into consumers.
- There are no move operations, no implicit conversion to const char* or standard string types, and no direct String/WideString conversion operator. Bridges to std::string are written manually at call sites.
- InitFormat assigns the shared empty buffer without freeing an earlier allocation and is documented for uninitialized storage. Assign and AssignSub handle exact self-aliasing as a no-op, but do not provide general overlapping-source semantics.
- The report notes that the shared empty block is used by both narrow and wide specializations. This implementation detail should be retained in mind during any allocator or storage refactor.

### 12.2. Narrow String semantics

The narrow API is byte-oriented, not Unicode-aware:
- Constructors, append, copy, length, capacity, buffer access, slicing, insertion/deletion, replacement, tokenization, trimming, searching, comparison, and word wrapping all operate on bytes or NUL-terminated byte strings.
- Mid, Left, Right, Delete, and Insert can split a UTF-8 sequence when used with byte offsets.
- Find, FindOneOf, and ReverseFind return byte positions. ReverseFind temporarily writes a NUL in the buffer from a const method; its before boundary is exclusive.
- AppendChar('\0') is a no-op. ReleaseBuffer(-1) derives length using strlen, so embedded NUL terminates the logical string.
- Trim, FindWord, and punctuation/word-boundary decisions use CRT byte classification. The Linux build deliberately holds the C locale for narrow comparisons/classification, so Cyrillic bytes are not treated as letters by these CRT routines.
- WordWrap(width) interprets width in bytes, operates on ASCII spaces, and has byte-oriented punctuation logic. It is not a display-width or code-point-width API.
- Unescape converts hexadecimal/octal escapes to one byte. Encrypt/Decrypt add/subtract one from each byte and are transforms, not encoding conversions.
- Equality is strcmp: deterministic byte comparison, with no case folding or Unicode normalization. The class itself has no Unicode case-conversion or collation API.
- FormatV estimates an output buffer and then calls vsprintf; the report found no effective bound in the Linux winshim path.

The agent also reports that Replace(const char*, const char*) has a scan advancement based on strlen(start)+1 that may move beyond the logical string. The audit did not confirm an out-of-bounds read by runtime execution; treat this as a source-level concern requiring a focused follow-up, not as a reproduced defect.

### 12.3. WideString and conversion semantics

Verified at this baseline:
- Linux builds use -fshort-wchar; Windows x64 MSVC also uses 16-bit wchar_t. The report therefore identifies WideString as a sequence of UTF-16 code units on both platforms.
- The Linux compatibility layer substitutes project-specific wide CRT functions; using the native glibc wide-character ABI with this short-wchar build would be incompatible.
- Wide length, slicing, append, and comparisons are code-unit operations. Surrogate pairs are not combined into Unicode scalar values by the reported wide CRT paths. Wide case folding is limited to ASCII A–Z.
- Linux narrow/wide conversion explicitly interprets narrow bytes as CP1251 and maps unsupported wide units to '?'. A UTF-8 byte sequence passed to WideString::AssignNarrow is therefore interpreted as multiple CP1251 characters rather than decoded as UTF-8.
- Wide-to-narrow conversion processes 16-bit units independently; a supplementary-plane character represented by a surrogate pair is reported to become two '?' bytes in the audited path.
- On Windows, the corresponding %S conversion goes through the MS CRT and depends on the active C locale / ANSI code page. The agent therefore identified a platform-dependent conversion contract, unlike the explicit CP1251 behavior in the Linux shim.
- The conversion path is not a lossless UTF-8 bridge. The policy for unsupported characters and surrogate pairs remains unspecified.

### 12.4. High-impact consumer groups

The agent's source inventory identified these areas as the most exposed to byte/code-unit assumptions:
- **Pedia alphabet navigation:** the alphabet is treated as one byte per letter; indexing and one-element slicing will fail for multibyte UTF-8 letters.
- **Text truncation and wrapping:** code paths remove the final byte, use byte-based width limits, and copy through fixed buffers. A cut can leave an invalid UTF-8 prefix.
- **Name editing:** existing delete-last-character paths in NewGame operate on a byte offset.
- **Subtitles and formatted text:** width and capacity calculations use byte counts, while destination arrays are bounded or copied with C string functions.
- **Map city lists:** sorting and fixed-size name buffers are byte-based.
- **Pedia style ranges and token processing:** stored offsets and token boundaries are byte offsets. ASCII token syntax is much safer than arbitrary localized text.
- **Resource paths and persistent identifiers:** AssetIndex name hashing/CRC and encrypted FPK names are byte-sensitive. INI .pse data also uses the byte-wise transform.
- **CRT and platform boundaries:** narrow case folding, ctype, %S, ANSI Win32 paths, and the Linux winshim define important encoding boundaries.

The report gives approximate regex occurrence counts across src/** (including comments): m_chars 905, Length() 242, Format/InitFormat/FormatV 97, WideString 66, GetBuffer/ReleaseBuffer 33, plus multiple additional search/trim/printf/conversion families. These are inventory indicators, not verified counts of distinct live call sites.

### 12.5. UTF-8 migration classification

The agent proposed the following source-level classification:

| Class | Examples | Migration interpretation |
|---|---|---|
| Safe for valid UTF-8 when restricted to ASCII syntax | Byte equality, ASCII delimiters in tokenization/splitting, ASCII token-name comparison, raw byte append/copy, and the pre-translation hash over ASCII source strings | UTF-8 is self-synchronizing and ASCII bytes do not occur inside multibyte sequences. This does not make these operations Unicode-aware. |
| Needs review | Word-boundary and punctuation logic, trimming, case-insensitive map-name sorting, final-text hash behavior, and parsing helpers | Results can differ for non-ASCII text or by platform/locale even when byte sequences are valid. |
| Must change for UTF-8 user-visible text | Pedia alphabet iteration, text truncation by final byte, name deletion by byte, width/length assumptions, formatting buffer estimates, and fixed-buffer copies | These rely directly on one byte per character or on byte lengths as user-visible character limits. |
| Legacy byte boundary | FPK names and hashes, .pse encryption, CP1251 conversion tables, the one-byte ellipsis, and existing font keys | These bytes are part of existing resource/file identity or rendering contracts. Do not silently convert them with the runtime text representation. |

One reported safe island is especially relevant to localization: the translation hash is calculated from expanded English source text with numbered placeholders. As long as that input remains ASCII and the expansion order is unchanged, changing the storage encoding of translated output does not by itself change that lookup key. By contrast, the post-format pirate-day hash and AssetIndex name CRC are over final/name bytes and can change when byte representation changes.

### 12.6. Formatting and buffer-safety blocker

The most significant migration blocker reported by this audit is the interaction between String::FormatV and the current %S conversion:
- The format-length estimator counts wide input using wcslen, i.e. 16-bit code units.
- At the audited baseline, the Linux %S path emits one CP1251 byte per wide unit, so that estimate matches the current output model.
- If %S is changed to emit UTF-8, the estimate can undercount output by up to several bytes per unit. The report's example is six Cyrillic wide units: six estimated bytes versus twelve UTF-8 bytes.
- The formatter then passes the estimate to GetBuffer and calls vsprintf. The audited Linux winshim passes INT_MAX to its formatter, so it does not restore a meaningful destination bound.

**Do not change the %S encoding contract in isolation.** First define whether %S remains a legacy CP1251 boundary or becomes an explicit UTF-8 conversion, then make the estimator count the actual encoded output length and use a genuinely bounded formatting implementation. This finding is a source-derived risk; the auditor did not complete a runtime reproduction.

### 12.7. Existing tests and reported gaps

The agent inspected existing coverage in:
- tests/test_string_class.py
- tests/test_string_wide_16.py
- tests/test_cp1251_compat.py
- tests/test_utf8_primitives.py
- tests/test_text_wrap_contracts.py
- tests/test_string_catalogue_runtime.py
- linux/tests/crtcheck.cpp

The report says existing narrow-string tests intentionally treat UTF-8 as opaque bytes, and the wide tests stabilize some ASCII conversion behavior. The following gaps were identified for future regression work (recommendations, not implementation decisions):
1. UTF-8 fixtures for narrow WordWrap, Trim, FindWord, and CollapseRuns.
2. Non-ASCII case/search coverage for Ё/ё and European diacritics, on narrow and wide paths.
3. Explicit supplementary-plane/surrogate-pair behavior and malformed UTF-8 policy.
4. Real CP1251 table conversion tests for narrow/wide round trips rather than ASCII-only stubs.
5. Tests proving formatter capacity is sufficient for the actual encoded %S output.
6. Long localized text through g_strBuffer, formatter output, map-name arrays, and code-point-safe truncation.
7. Locale-difference tests for C locale and relevant legacy Windows code pages.
8. Mixed narrow/wide empty-string allocation tests.

No test execution result is attributed to this audit.

### 12.8. Migration recommendations and unresolved decisions

The agent recommended this order; it is recorded as a proposal, not an approved implementation plan:
1. Define separate contracts for UTF-8 text, legacy CP1251 byte blobs, and byte-oriented identifiers.
2. Resolve and harden formatting boundaries before changing %S; replace unbounded formatting and make size estimation reflect encoded byte output.
3. Add explicit narrow/wide conversion adapters and an explicit policy for unmappable characters.
4. Make text buffers and truncation code safe for multibyte sequences.
5. Migrate text-facing indexing/slicing and Pedia alphabet operations to code-point-aware APIs, keeping byte operations available for identifiers.
6. Only then change the runtime text source/storage encoding.
7. Preserve byte-sensitive FPK, .pse, CRC/hash, and legacy font-key contracts unless a separately versioned format is designed.

Open design questions retained from the report:
- Should %S remain a CP1251 compatibility boundary, or become UTF-8?
- What should wide-to-narrow conversion do with unmappable characters: reject, replace, or deliberately allow lossy output?
- Are surrogate pairs supported in WideString, or is a documented BMP-only contract intended?
- Is the absence of Cyrillic case folding under the Linux C locale an intentional limitation or a defect to fix independently?
- Should WordWrap(width) remain byte-based for legacy callers, or should text layout receive a separate display-width API?
- What encoding/shape will the Pedia alphabet resource use after migration?
- Should the InitFormat uninitialized-storage precondition be formalized with tests or assertions?
- The reported Replace(const char*, const char*) scan advancement needs an isolated bounds review.

### 12.9. Required revalidation

Before treating these findings as current-main facts or implementing migration work, re-check:
- String.h / String.cpp and all formatting estimator/CRT call paths after PR #79 and later changes.
- Linux winshim and Windows CRT conversion semantics, especially %S, locale use, and buffer bounds.
- High-impact Pedia, NewGame, TextWrap, subtitle, map-list, and TextFormatter consumers.
- Whether the source inventory counts still correspond to live consumers on current main.

Useful baseline links:
- [String API audit baseline](https://github.com/knightofflamingsword-beep/pirates-archlinux/commit/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6)
- [String.h at audited baseline](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6/src/core/String.h)
- [String.cpp at audited baseline](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6/src/core/String.cpp)
- [Linux CRT compatibility implementation](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6/linux/winshim/crt.cpp)



## 13. Text-file encoding and import-boundary audit

**Agent report baselines:**
- Main repository: `448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6`.
- Resources repository: `9670b872380232611887a65837e1841314b07fe7`.

The audit was read-only. No source, resource, test, or documentation files were changed by the auditor. The report inspected the implementation and the exact pinned resource trees; it did not claim that every encoding recognized by the detector occurs in shipped resources.

### 13.1. Actual encoding inventory

The project does not have one universal text-file encoding. The pinned repositories contain at least these distinct formats:

| Source | Observed format | Import path |
|---|---|---|
| Original English text assets under `Assets/lang0/` | UTF-16 LE with BOM | `TextFileStream` → `WideString` → CP1251 `String` |
| Russian runtime overlay under `localization/ru/` | CP1251 without BOM | `TextFileStream` → narrow `String` as raw bytes |
| `strings.tsv`, `strings-dynamic.tsv`, `catalogue.tsv` | UTF-8 | Localization tools and/or `StringTable`; runtime catalogue strings are converted to CP1251 |
| Original `Assets/Pak/text.ini` and the inspected INI/CSV/terrain files | ASCII-only, without BOM | Existing narrow text readers |
| `dist/KeyMap_WASD.ini` | UTF-16 LE with BOM | `IniFile` → `TextFileStream` |
| `dist/KeyMap_Vim.ini` | UTF-8 with BOM | Narrow `IniFile` path; BOM skipped, UTF-8 bytes retained |

ASCII-only files cannot identify a unique ASCII-compatible encoding from their contents: the same bytes are valid ASCII, UTF-8, CP1251, and many other encodings. Their format should be recorded as ASCII content, not overclaimed as a uniquely identified encoding.

The report identified nine Russian runtime files in the main repository as CP1251 without BOM, including `CityNames_ENU.txt`, `opedia_ENU.txt`, `Credits_ENU.txt`, `text.ini`, `Location_Names_ENU.txt`, `PirateNames_ENU.txt`, `ShipNames_ENU.txt`, and the two opening subtitle files under `localization/ru/lang0/`. The existing `tools/localization/test_runtime_text_encoding.py` checks their raw bytes and CP1251 decoding; the report says this test passed on the pinned baseline.

Eight original English files under the resources repository's `Assets/lang0/` were verified as UTF-16 LE with BOM by reconstructing their bytes and matching the Git blob hashes: city names, Pedia, credits, location names, pirate names, ship names, and both opening subtitle files. The inspected English text in this set is representable in CP1251, which explains why the current UTF-16 → CP1251 import does not lose characters in those particular files.

Additional resource findings:
- `Assets/Pak/text.ini`, `landscape.ini`, the inspected settings INIs, `Config.ini`, four audio CSV files, and all 58 referenced terrain `*_S.dat` files contain ASCII text without BOM.
- `Assets/lang0/keymap_enu.ini`, `dist/KeyMap_WASD.ini` are UTF-16 LE with BOM; `dist/KeyMap_Vim.ini` is UTF-8 with BOM.
- Four controller-anchor JSON files are ASCII and use their own `fopen("rb")`/JSON parsing path.
- `Assets/Pak/waterheights.txt` contains high bytes and was not identified as ordinary language text; no direct first-party reader was found in the inspected source. Do not convert it without establishing its format.

The inventory is a snapshot of the pinned resource repository, not proof that every user's installed original FPK has exactly the same contents.

### 13.2. `TextFileStream` is a two-mode reader, not a Unicode decoder

Source inspected: `src/core/TextFile.h`, `src/core/TextFile.cpp`, `src/core/FileStream.h/.cpp`, and the relevant asset-stream implementation.

`FileStream` reads and writes raw bytes. `TextFileStream` adds a BOM check and chooses between:
- a narrow byte buffer copied into `String`; or
- a wide buffer interpreted as 16-bit `wchar_t` units and exposed through `WideString`.

On Linux, `-fshort-wchar` makes the wide representation 16-bit. It is UTF-16-code-unit storage, not a sequence of Unicode scalar values. Surrogate pairs are not combined by this reader or by the audited `WideString` path.

The report's source-derived BOM behavior on the audited Linux configuration is:

| Input | Detector behavior | Actual consequence |
|---|---|---|
| UTF-8 with BOM (`EF BB BF`) | Narrow mode; skips 3 bytes under `PIRATES_BUGFIX` | Preserves remaining UTF-8 bytes; does not validate or decode them |
| UTF-8 without BOM | Narrow mode; skips nothing | Copies bytes without UTF-8 validation |
| UTF-16 LE (`FF FE`) | Wide mode; skips 2 bytes | Works for the little-endian 16-bit Linux representation |
| UTF-16 BE (`FE FF`) | Wide mode; skips 2 bytes | Does not byte-swap; code units are wrong on little-endian Linux |
| UTF-32 LE (`FF FE 00 00`) | Matches the UTF-16 LE prefix first; skips only 2 bytes | The remaining two BOM bytes enter the payload and the file is read as 16-bit units |
| UTF-32 BE (`00 00 FE FF`) | Wide mode; skips 4 bytes | Payload is still divided/read as 16-bit units, not UTF-32 |
| CP1251 or another 8-bit encoding without BOM | Narrow mode | All such inputs are indistinguishable to the reader |

The key distinction is between **recognition** and **decoding**: a BOM match does not mean that the corresponding encoding is correctly decoded. In particular, the current `m_bWide` flag does not encode endianness or distinguish UTF-16 from UTF-32.

Other source-derived edge cases reported:
- UTF-8 validity is not checked with or without a BOM.
- Wide loading uses a byte-count-to-16-bit-unit calculation; an odd trailing byte is discarded from the logical wide length.
- The result of the raw read in `LoadText` is not fully checked against the requested byte count.
- Unpaired UTF-16 surrogate units are not validated.
- A two-byte `FF FE` prefix is enough to select UTF-16 LE, including the prefix of a UTF-32 LE BOM.
- In the non-`PIRATES_BUGFIX` path, UTF-8 BOM handling differs and may interpret UTF-8 bytes as wide units; the report's current Linux build uses the fixed branch.

These are implementation findings, not claims that UTF-16 BE or UTF-32 files occur in the pinned resources. The reported real wide resources are UTF-16 LE.

### 13.3. Readers and conversion boundaries

The audit identified these main `TextFileStream` consumer groups:
- `IniFile`: configuration, language token files, keymaps, landscape/wake/water settings, and INI-like animation `.Time` files.
- `NameTables`: city, ship, location, and pirate names.
- `Pedia`: encyclopedia index, titles, and articles.
- Credits and opening subtitles: `ReadTextAssetLines` / `ReadTextLines`.
- `CsvTable`: the four inspected ASCII audio CSV files.
- Terrain surf lines: ASCII numeric `*_S.dat` files referenced from landscape configuration.

For wide files, common consumers convert through `String::AssignWide` or `%S` to the current narrow representation. On Linux, the audited winshim uses explicit CP1251 conversion (`Windows1251ToWide` / `WideToWindows1251`); it is not selected by the user's UTF-8 locale. Native Windows CRT behavior may depend on the machine's ANSI code page.

Not all text-like data uses `TextFileStream`:
- `StringTable` reads TSV as raw bytes and performs its own UTF-8 decoding/conversion to CP1251. This is a separate, explicit import path.
- Controller-anchor JSON uses `fopen("rb")` and a custom parser.
- Test/headless scripts use stdio.
- Font, `.STR`, FPK, and save-game data are binary formats and must not be swept into a generic text conversion.

A subtle resource naming detail was also recorded: the active `PiratesTextFormatter` adds the underscore to the language suffix, so generated names such as `_enu` match the actual resource filenames.

### 13.4. Additional stream semantics and compatibility risks

- `ReadLine` and `ReadLineWide` split on LF. LF and CRLF work; CR-only is not a line separator. The writer emits CRLF.
- `ReadLineNarrow` in wide mode reports the number of UTF-16 code units read, which is not necessarily the number of bytes in the resulting narrow `String`.
- `TextFileStream::Seek` and `GetLength` use byte units for narrow text and 16-bit code-unit units for wide text; `FileStream::Seek` itself uses byte offsets.
- `WriteLine` selects narrow or wide writing from the mode flag. It does not automatically add a BOM. A wide file written without a BOM may therefore not be recognized as wide when reopened.
- Raw buffers can contain NUL, but subsequent C-string operations and wide-string functions stop at the first NUL. Embedded NUL is not a safe text payload contract.
- The FFont path remains byte-oriented: glyph lookup uses a byte key and rendering iterates the narrow string by `char`. UTF-8 sequences would be looked up as multiple glyphs, not one code point.

### 13.5. Recommended import architecture

The auditor recommends **keeping the legacy `TextFileStream` behavior stable and introducing a separate UTF-8 reader/import boundary**, rather than extending the current `m_bWide` flag with another loosely defined mode.

The proposed reader should read raw bytes, receive the expected source encoding explicitly, validate any BOM against that declaration, decode strictly, and return a UTF-8-specific type rather than silently returning the legacy `String`. Import adapters should be explicit for known sources:
- CP1251 without BOM → UTF-8.
- UTF-16 LE with BOM → UTF-8.
- UTF-8 with BOM → validate and remove BOM.
- UTF-8 without BOM → strict validation.
- ASCII → UTF-8 unchanged.
- UTF-16 BE → support only when byte swapping and tests are implemented for a real requirement.
- UTF-32 → reject until a concrete source requires it.

Do not use heuristic encoding detection. ASCII bytes cannot distinguish encodings, CP1251/CP1252 overlap, and arbitrary byte data can coincidentally pass UTF-8 validation. For each file or file family, declare the expected encoding; use BOM as a consistency check, not as the only source of truth.

The recommended migration order is:
1. Preserve the observed file/BOM inventory and add fixtures from the exact pinned resources.
2. Add the separate strict UTF-8 reader and explicit import adapters without changing legacy readers.
3. Migrate selected consumers incrementally, allowing a temporary explicit UTF-8 → CP1251 adapter while the old renderer remains.
4. Migrate the text core, formatter, layout, and font renderer as a coordinated set before making UTF-8 the runtime representation.
5. Migrate remaining text-file writing/configuration paths and only then consider retiring CP1251 compatibility.
6. Keep binary formats, FPK identifiers, fonts, `.STR`, and save files outside automatic text conversion.

This is a proposal from the audit, not an approved implementation plan.

### 13.6. Test coverage and CI evidence

The report inspected existing coverage in:
- `tests/test_text_encoding.py`
- `tests/test_string_wide_16.py`
- `tests/test_cp1251_compat.py`
- `tools/localization/test_runtime_text_encoding.py`
- `tests/test_wasd_keymap.py`
- `tests/test_vim_keymap.py`

Reported gaps include actual UTF-16 BE decoding, UTF-32 rejection/handling, strict valid and malformed UTF-8, real pinned English UTF-16 LE assets as fixtures, real CP1251 resources through `TextFileStream`, odd-length UTF-16 and partial reads, unpaired surrogates, embedded NUL, CR-only/mixed line endings, byte/unit seek contracts, write/reopen BOM behavior, and integration tests for NameTables/Pedia/Credits/subtitles.

The auditor reports that the **existing** workflow run for baseline `448b6a9` succeeded, including Python tests, localization tests, Russian catalogue validation, Linux build, and CTest: [workflow run 51236962614](https://github.com/knightofflamingsword-beep/pirates-archlinux/actions/runs/51236962614). This was not a new CI run performed as part of the audit.

### 13.7. Open questions and required revalidation

Open questions:
- What exact external consumer or source specification defines `waterheights.txt`?
- Which XML, shader, `gamepad.ini`, `laptop_enu.ini`, and third-party/Gamebryo resources are consumed outside the searched first-party call sites?
- Do users' installed FPK packages match the pinned resource snapshot?
- What behavior should native Windows use when its ANSI code page differs from CP1251?
- Is there any concrete requirement for UTF-16 BE or UTF-32 support?
- What are the full inventory and encodings of dynamically generated `.Time` files?

Before treating these findings as current-main facts, revalidate `TextFileStream`, its active consumers, the CRT conversions, and resource paths against current main. Preserve the exact pinned resource hashes when creating regression fixtures.

Useful baseline links:
- [Text-file audit main baseline](https://github.com/knightofflamingsword-beep/pirates-archlinux/commit/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6)
- [Text-file audit resources baseline](https://github.com/knightofflamingsword-beep/pirates-archlinux-resources/commit/9670b872380232611887a65837e1841314b07fe7)
- [TextFile.cpp at audited baseline](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6/src/core/TextFile.cpp)
- [TextFile.h at audited baseline](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6/src/core/TextFile.h)
- [FileStream.cpp at audited baseline](https://github.com/knightofflamingsword-beep/pirates-archlinux/blob/448b6a9bbf8aca7a883a82b876ca8fd37a23c1d6/src/core/FileStream.cpp)
