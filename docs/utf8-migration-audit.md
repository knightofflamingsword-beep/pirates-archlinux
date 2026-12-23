# UTF-8 Migration Audit

**Status:** living audit; not an implementation specification yet  
**Last updated:** 2026-12-23  
**Current repository main:** `2652aafb86fd52621cdc445b8f03fa15b1489471`  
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
| Localization system | Task assigned; report pending | Catalogue inventory, key/fallback behavior, placeholder compatibility and packaging |
| Unified test plan | Pending | Merge recommendations from all reports into one prioritized regression plan |

## 9. Sources and relevant merged changes

- [PR #77 — UTF-8 primitives](https://github.com/knightofflamingsword-beep/pirates-archlinux/pull/77)
- [PR #78 — CP1251 compatibility](https://github.com/knightofflamingsword-beep/pirates-archlinux/pull/78)
- [PR #79 — shared decoder in StringTable](https://github.com/knightofflamingsword-beep/pirates-archlinux/pull/79)
- [Current main commit](https://github.com/knightofflamingsword-beep/pirates-archlinux/commit/2652aafb86fd52621cdc445b8f03fa15b1489471)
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
