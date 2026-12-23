# Unicode bitmap fonts

The modern renderer has an explicit Unicode bitmap-font path. It does not reinterpret existing \`.fnt\` resources or their text.

## Compatibility boundary

- \`.fnt\` remains the original unversioned format. \`FFont::GetGlyph(char)\` continues to index an unsigned byte, and all existing text measured through that font remains byte-oriented.
- \`.ufnt\` is a new, versioned descriptor. It maps Unicode scalar values (\`U+0000\` through \`U+10FFFF\`, excluding surrogates) to the same \`FontGlyph\` metrics used by the existing renderer.
- Only a caller that explicitly loads a \`.ufnt\` descriptor enters UTF-8 mode. This is deliberate: old Russian UI strings are still stored as CP1251 bytes, and transparently switching their font would make those strings invalid UTF-8.
- The UTF-8 renderer walks Unicode scalar values, not grapheme clusters. Combining marks are separate glyphs; shaping, bidirectional layout, and normalization are out of scope.
- Invalid UTF-8 is rendered as one \`?\` replacement glyph per invalid byte. The original source bytes are not silently rewritten in saved text.

## UFNT v1 file layout

All integers and floating-point values are little-endian. The format is fixed-size and has no implicit padding.

| Offset | Size | Meaning |
|---:|---:|---|
| 0 | 4 | ASCII magic \`UFNT\` |
| 4 | 2 | Version (\`1\`) |
| 6 | 2 | Header size (\`24\`) |
| 8 | 4 | Glyph record count |
| 12 | 4 | Atlas width in pixels |
| 16 | 4 | Atlas height in pixels |
| 20 | 4 | Line height (\`float32\`) |
| 24 | 28 × count | Glyph records |

Each glyph record is \`u32 code_point\` followed by six \`float32\` values in this order: \`u\`, \`v\`, \`width\`, \`uWidth\`, \`baseline\`, \`overhang\`. The metrics use the existing FFont coordinate conventions. A space glyph (\`U+0020\`) and a question-mark fallback glyph (\`U+003F\`) are mandatory. A space may have \`uWidth == 0\`, matching the old \`.fnt\` resources.

The loader rejects malformed headers, unsupported versions, non-exact file lengths, too many glyphs, duplicate scalar values, surrogates, out-of-range values, non-finite metrics, and invalid atlas dimensions or UV extents. A failed parse does not partially publish the new glyph map.

The texture name is the descriptor stem with \`.dds\`, falling back to \`.tga\`. The existing \`_hd.dds\` lookup is also available for \`.ufnt\`; high-density copies must preserve the descriptor's atlas coordinates and integer scale.

## Runtime behavior

For \`.ufnt\`, glyph-map keys are full 32-bit Unicode scalar values. The \`GetGlyph(char)\` API remains unchanged for legacy callers; \`GetGlyphCodePoint(unsigned int)\` is the explicit full-scalar lookup.

The renderer's UTF-8 path is used consistently for glyph counts, visible-character extraction, measurement, alignment, wrapping, and geometry construction. Wrapping only cuts at decoded code-point boundaries and retains existing color and gamepad-button tags. \`FxText::GetTextWidth(count)\` interprets \`count\` as a code-point count for Unicode fonts and as the old byte count for legacy fonts.

\`VisibleCharacters()\` returns a byte string. For a Unicode font that byte length is not a geometry-quad count, so \`FxText::SetColor()\` does not index quads with those byte offsets.

## Asset conversion

`tools/assets/ufnt_convert.py` converts a legacy descriptor without changing its atlas image:

```sh
python tools/assets/ufnt_convert.py \
    localization/ru/capt\ kidd\ 30pt.fnt \
    localization/ru/capt\ kidd\ 30pt.ufnt \
    --encoding cp1251
```

Use `--encoding latin1` for a descriptor whose legacy IDs already represent Latin-1 code points. A JSON glyph map can add code points from a regenerated atlas; each entry maps a `U+XXXX` key to `[u, v, width, uWidth, baseline, overhang]`, measured against the output atlas. Pass `--texture-width` and `--texture-height` when its dimensions change. If the new image preserves the old glyphs at their original pixel coordinates (for example, by adding a row below them), also pass `--preserve-existing-pixel-coordinates` so their normalized UVs are adjusted. The tool preserves the legacy map's last-entry-wins behavior for duplicate byte IDs and omits undefined CP1251 bytes.

The converter only writes the descriptor. It does not draw or invent glyph pixels: a glyph-map entry is valid only when the corresponding glyph is actually present in the texture.

## Current atlas coverage

This change establishes the format and renderer path; it does not pretend the current Russian atlases already contain every Unicode glyph. The five checked-in Russian \`.fnt\` maps (\`capt kidd 30pt\`, \`capt kidd 48pt\`, \`newfontwithbuttons_150\`, \`pirateshand\`, \`signupfont_48pt\`) still describe the legacy 186-entry byte repertoire. In particular, they do not contain independent \`Ё\`/\`ё\` glyphs, and they are not a complete extended-Latin repertoire.

A \`.ufnt\` atlas can only display code points that actually have glyph records and texture pixels; missing characters use \`?\`. The new Russian/English atlas artwork and regenerated descriptors for \`Ё\`/\`ё\`, extended Latin diacritics, and the required punctuation must be produced before switching any existing UI resources to Unicode fonts. Existing \`.fnt\` assets remain untouched until that artwork and the corresponding text-source migration are ready.
