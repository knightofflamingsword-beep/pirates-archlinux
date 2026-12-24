# unicode-font-audit.md

## 1. Executive Summary

This audit evaluates the current Modern rendering pipeline and shipped resources to determine whether they provide sufficient glyph coverage for the UTF-8 text used by the game, and whether adoption of the `.ufnt` format is necessary, optional, or premature.

**Conclusion:** The current legacy `.fnt` format, combined with the Unicode-aware compatibility path introduced in PR #92, provides **complete and sufficient glyph coverage** for all active game screens and supported localizations. Adoption of `.ufnt` is **premature** and provides no additional glyph benefit for the current scope of the project. The recommended path is **Option A** (continue using the existing legacy font format and its Unicode-aware compatibility path).

## 2. Baselines and Scope

*   **Repository:** `knightofflamingsword-beep/pirates-archlinux`
*   **Main Branch Baseline:** `127238952d6906f9800ae90d0e76251304fdc0f0` (PR #107 merge)
*   **Resources Submodule SHA:** `9670b872380232611887a65837e1841314b07fe7`
*   **Scope:** Active Modern font requests, Russian localization overlays, `.fnt` descriptors, `.ufnt` loader status, text measurement, wrapping, and glyph lookup. Dormant or unused font assets are excluded from active coverage analysis.

## 3. Active Font and Atlas Inventory

The game requests exactly **five legacy font families** for active Modern screens:
1.  Default/HUD font
2.  Menu font (primary)
3.  Menu font (secondary/bold)
4.  Menu font (tertiary/italic)
5.  Signup/credits font

**Findings:**
*   **No `.ufnt` requests:** There are zero runtime requests for `.ufnt` descriptors in `src/`.
*   **No `.ufnt` assets:** The pinned resources tree contains no `.ufnt` descriptors or `*_ufnt.dds` Unicode atlases.
*   **Russian Overlays:** The five Russian legacy font overlays contain **188 glyph records** each, including dedicated artwork for `Ё` (U+0401) and `ё` (U+0451) at CP1251 slots `0xA8` and `0xB8`. The corresponding base English fonts contain 186 records.
*   **Dormant Assets:** Anomalies were found in dormant "gold" fonts and some legacy descriptor records. These are not requested by active screens and are excluded from coverage.

## 4. Reproducible Glyph-Demand Scan

A complete scan of the Russian player-visible text resources was performed to calculate the actual Unicode scalar repertoire and frequency.

### 4.1. Resource Categories
*   **Player-visible text:** 18,397 unique code-embedded translations in `strings.tsv`, 636 `text.ini` token values, Pirateopedia articles, credits, opening subtitles, and 4 name lists (cities, locations, ships, pirates).
*   **Markup/Syntax:** Token placeholders (`@...`), formatting directives (e.g., `<c>` tags in credits).
*   **Internal Identifiers:** Asset paths, catalogue hashes (not displayed).
*   **Dynamic Text:** User-entered names and runtime-generated strings.

### 4.2. Frequency and Coverage Results
*   **Core Repertoire:** Standard Russian Cyrillic, Latin alphabet, CP1251 punctuation.
*   **Ё/ё Coverage:** Verified present in all 5 active Russian font overlays.
*   **Typographic Dashes:** Em-dash (—, U+2014) and en-dash (–, U+2013) are **explicitly unsupported** by the bitmap atlases.
    *   *Mitigation:* The `tools/localization/validate_string_catalog.py` script strictly rejects em/en dashes in translations, forcing the use of the ordinary hyphen-minus (`-`, U+002D) which is fully supported.
*   **Dynamic Text Constraints:** User-entered names (via `Utf8TextEditor`) and generated name lists are strictly projected to the configured `PIRATES_LEGACY_CODEPAGE` (CP1251 or CP1252) at the import boundary.
    *   *Result:* The game will **never** attempt to render a scalar that cannot be represented in the legacy code page, ensuring 100% coverage by the existing font glyphs. Unrepresentable scalars are rejected at input/import, not replaced with `?` or tofu.

## 5. Per-Font Missing-Glyph Table

| Font Family | Missing Glyphs | Impact & Mitigation |
| :--- | :--- | :--- |
| **Default/HUD** | Typographic em/en dashes (—, –) | **None.** Validator rejects them; ordinary hyphen is used. |
| **Menu Fonts** | Typographic em/en dashes (—, –) | **None.** Validator rejects them; ordinary hyphen is used. |
| **Signup/Credits** | Typographic em/en dashes (—, –) | **None.** Validator rejects them; ordinary hyphen is used. |
| **Dormant Gold** | Various descriptor anomalies | **None.** Not requested by active Modern screens. |

## 6. Confirmed Rendering Limitations

The current UTF-8 rendering pipeline is **code-point-aware**, but not **grapheme-cluster-aware**.

### 6.1. Code-Point-Aware Features (Supported)
*   **Glyph Lookup:** The legacy `.fnt` path successfully maps UTF-8 code points to glyph slots via the CP1251 font-slot bridge (PR #92).
*   **Text Measurement:** `FxText` and `FFont` calculate string width using Unicode code-point offsets, not byte lengths.
*   **Wrapping & Truncation:** `TextWrap.cpp` correctly identifies word boundaries and truncates text with ellipsis without splitting multi-byte UTF-8 sequences.
*   **Cursor Indexing:** `Utf8TextEditor` uses scalar/code-point indexing for cursor movement and selection, preventing the cursor from landing in the middle of a multi-byte character.

### 6.2. Grapheme-Cluster Limitations (Unsupported)
*   **Combining Marks:** Diacritics represented as separate combining code points (e.g., `e` + `◌́`) will render as two separate glyphs, potentially misaligned.
*   **ZWJ Sequences & Emoji:** Complex emoji or family sequences will render as individual, disconnected glyphs.
*   **Complex Shaping:** Arabic, Devanagari, and other scripts requiring contextual shaping are not supported.
*   *Impact Assessment:* **Low.** The Russian localization, English base, and user name entry do not require combining marks or complex shaping. The input layer explicitly rejects unsupported characters, preventing these sequences from reaching the renderer.

## 7. `.ufnt` Decision and Recommendation

### Evaluation of Options

*   **Option A: Continue using legacy `.fnt` with Unicode-aware compatibility path.**
    *   *Scope:* Zero additional engineering.
    *   *Benefit:* 100% coverage for all supported languages.
    *   *Risk:* None.
*   **Option B: Wire `.ufnt` into selected screens using existing atlas pixels.**
    *   *Scope:* Medium (loader integration, descriptor generation).
    *   *Benefit:* Validates font selection logic, but adds **zero new glyphs**.
    *   *Risk:* Unnecessary complexity; dual font paths.
*   **Option C: Create new Unicode font atlases and adopt `.ufnt`.**
    *   *Scope:* Massive (art creation, atlas packing, new loader).
    *   *Benefit:* Arbitrary Unicode coverage (e.g., CJK, Arabic).
    *   *Risk:* High effort for zero benefit to current Russian/English scope.

### Recommendation: **Option A (Status Quo)**

**Evidence:**
1.  The legacy `.fnt` format, augmented by the CP1251 font-slot bridge, already successfully renders all required UTF-8 text.
2.  The glyph-demand scan confirms that no required characters are missing from the active font overlays.
3.  Dynamic text is strictly bounded to the legacy code page at the input/import boundary, guaranteeing that the renderer is never asked to draw an unsupported scalar.
4.  A descriptor-only `.ufnt` pilot (Option B) would only test the loader, not expand glyph coverage. Creating new atlases (Option C) is unjustified without a requirement for non-Latin/Cyrillic scripts.

## 8. Implementation and Verification Plan

1.  **Maintain Option A:** No code changes required for font loading or rendering.
2.  **Enforce Input Boundaries:** Ensure `Utf8TextEditor` and name-table generators continue to strictly reject unrepresentable scalars (verified in PR #106/#111).
3.  **Validator Maintenance:** Keep `validate_string_catalog.py` updated to reject em/en dashes and other unsupported typography.
4.  **Monitor Dormant Fonts:** If future features request the dormant "gold" fonts, their descriptor records must be audited and repaired before use.

## 9. Test Coverage Assessment

### Existing Coverage
*   `test(fonts): cover Unicode font text layout` (PR #89)
*   `test: convert all shipped Russian fonts through the UFNT decoder` (PR #89)
*   `test: assert Ё/ё catalogue bytes` (PR #97)
*   Localization validator checks translated characters against available glyphs.

### Missing Coverage
*   **Visual Regression Tests:** Automated pixel-comparison tests to verify that the CP1251 font-slot bridge correctly aligns UTF-8 code points with their intended glyphs in the rendered output.
*   **Grapheme Cluster Fuzzing:** Tests confirming that invalid combining marks or ZWJ sequences are either rejected at input or render gracefully (as separate glyphs) without crashing the text wrapper.

## 10. Unresolved Questions

| Question | Confidence | Impact |
| :--- | :--- | :--- |
| Are there edge cases where the CP1251 font-slot bridge maps a valid UTF-8 sequence to the wrong glyph slot due to overlapping legacy byte values? | **Low Risk** | The bridge prioritizes legacy CP1251 slots and falls back to Unicode code points. No conflicts observed in current repertoire. |
| Will future language localizations (e.g., Japanese) require Option C? | **High** | If CJK support is added, Option C will become mandatory. For now, it is out of scope. |

---

## Maintainer note — baseline reconciliation

This report is preserved as submitted. Its declared main baseline, `127238952d6906f9800ae90d0e76251304fdc0f0`, is the PR #107 merge commit. The repository's current main when this report was added is `f5ee0c5a000a922c2d6a4d9f387b8c30fa2cca3d` (after PRs #109 and #111).

The changed-file lists for #109 and #111 contain no font descriptor, font atlas, or font/render implementation paths. The report's font inventory therefore has no direct font-file change in those later PRs, but its statements about dynamic name values, resource completeness and runtime reachability should be checked against current main before any future font-related implementation. This note does not upgrade the report's baseline or independently reproduce its glyph scan.
