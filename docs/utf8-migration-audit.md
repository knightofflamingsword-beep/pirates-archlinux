# UTF-8 Migration Audit

**Status:** living audit; not an implementation specification yet  
**Last updated:** 2026-12-23  
**Main at the time of this revision:** `c0a4d94c4c967ed23c275f7974c677265fa2eb77`  
**Latest shared audit baseline:** `448b6a9bbf8aca4a883a82b876ca8fd37a23c1d6`  
**Resources repository baseline used by the font audit:** `9670b872380232611887a65837e1841314b07fe7`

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
| Text-file encoding/import | Task assigned; report pending | Audit TextFileStream, BOM/no-BOM handling, text asset inventory and active readers |
| String/WideString API semantics | Task assigned; report pending | Map byte-oriented API assumptions and high-impact consumer groups |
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

