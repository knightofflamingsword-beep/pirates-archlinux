# Audit digest — fonts, rendering and text input

**Status:** historical glyph/font audit plus later current-main revalidation.  
**Current migration reference baseline:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5.

## Canonical reports
- [Unicode font audit](../../docs/unicode-font-audit.md).
- [UTF-8 Migration Audit](../../docs/utf8-migration-audit.md), especially §§3–4 and §§15–16.
- [UTF-8 core API](../../docs/utf8-text-core-api.md).

## Font and rendering findings

- The font investigation inventories active font requests, descriptor layout, atlas coverage and glyph-demand from player-visible Russian text. Its original baseline is 127238952d6906f9800ae90d0e76251304fdc0f0; read the maintainer reconciliation and later UTF-8 audit revalidation before applying historical findings to current main.
- Historical coverage conclusions and later .ufnt loader work must not be conflated. A recommendation made before later .ufnt support is not a statement that the current tree has no .ufnt path.
- Preserve the legacy .fnt binary layout and glyph-map contracts unless a separately scoped change authorizes a format migration.
- UTF-8-aware rendering must preserve code-point measurement, wrapping, color/markup parsing and fallback to the legacy byte path. Code-point awareness does not imply grapheme-cluster support.
- Keep font descriptors, atlas naming, HD/non-HD selection, resource lookup and load-failure behavior explicit. A successful descriptor parse does not prove that the corresponding atlas exists or loaded.
- Do not infer glyph coverage from a file count alone. The active runtime font set, the exact pinned resources revision, the glyph map and the actual translated repertoire all matter.

## Text input

- Use the current Linux SDL text-input path as the project-relevant input contract; distinguish committed UTF-8 text from keyboard key events and gamepad navigation.
- Input validation, text-editor limits, paste handling and conversion to the legacy code page must be audited at the specific field boundary.
- Windows-specific IME, ACP and Windows input migration are out of scope. This is a Linux / Arch-only repository and Windows work must not become a build, CI or implementation requirement.

## Open-use rule

For a future font or input task, revalidate the actual active call path and current resources submodule before using any historical glyph-count or format recommendation. Do not reopen the whole font audit unless a concrete source/resource change affects its conclusion.
