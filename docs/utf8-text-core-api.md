# UTF-8 text core API

Utf8Text is an owning value for validated, user-visible UTF-8 text. It is
intentionally separate from the byte-oriented game String, legacy CP1251
bytes, resource identifiers, filesystem paths and UTF-16 values.

## Contract

- TryCreate accepts only well-formed UTF-8 and leaves its output unchanged
  on failure.
- Embedded U+0000 and an initial U+FEFF byte-order mark are rejected.
  An interior U+FEFF is retained as an ordinary scalar value.
- The exact input bytes are retained. No Unicode normalization or case folding
  is performed.
- All indexed operations use Unicode code points (Unicode scalar values), not
  UTF-8 byte positions. ByteOffsetForCodePoint is the explicit conversion
  between the two coordinate systems.
- Iteration yields char32_t code points. It does not segment grapheme
  clusters: combining marks, emoji modifiers and ZWJ sequences may consist of
  multiple iteration elements.
- The type has no implicit conversion to the legacy String, std::string,
  a filesystem path or UTF-16. Bytes() is the explicit read-only UTF-8 byte
  view.

## Example

    Utf8Text name;
    if (!Utf8Text::TryCreate("Капитан Ёж", name)) {
        // Reject malformed or forbidden user text.
    }

    for (char32_t codePoint : name) {
        // Process one Unicode scalar value.
    }

    std::size_t byteOffset = 0;
    if (name.ByteOffsetForCodePoint(8, byteOffset)) {
        // byteOffset is measured in UTF-8 bytes, not code points.
    }

    name.AppendCodePoint(0x1F600);
    name.PopBackCodePoint();
    name.TruncateCodePoints(5);

This API is a storage and text-coordinate primitive only. It does not alter
legacy string semantics, rendering, input handling, save formats or resource
lookup.

## StringTable catalogue lookup

The UTF-8 TSV catalogue loader keeps two parallel views of each translation:

- `StringTable::Lookup(unsigned int, String*)` remains the legacy CP1251-oriented API. For translations representable by the game's legacy code page, its bytes and historical conversion rules are unchanged.
- `StringTable::LookupUtf8(unsigned int, Utf8Text*)` returns the exact validated UTF-8 bytes from the static or dynamic TSV catalogue. It does not normalize, case-fold, replace or convert the text.

A valid UTF-8 translation that cannot be represented in CP1251 remains available in the UTF-8 view. The legacy lookup does not invent a lossy substitute for such an entry and returns `false`; callers that need the original Unicode text must use `LookupUtf8`. A failed lookup, a null output pointer, or a call against a non-TSV STBL table leaves the output unchanged.

The static/dynamic merge order, duplicate-hash rejection, key hashes, TSV schema and catalogue lookup policy are unchanged.

## UTF-8 literal localization

`TextFormatter::FormatUtf8Literal(std::string_view, Utf8Text*)` is an additive,
lossless entry point for literal source strings. It is separate from the legacy
`SetText` / `AppendText` / `FormatV` pipeline.

- The source must pass strict `Utf8Text::TryCreate` validation.
- Any occurrence of the configured token prefix (normally `@`) is rejected.
  The method never expands tokens or resolves placeholders.
- Translation keys are calculated from the exact source bytes using the legacy
  `hash = hash * 33 + byte` contract. The source is not normalized or re-encoded
  before hashing.
- For non-English-US languages with an open string table, lookup uses
  `StringTable::LookupUtf8`. A missing entry falls back to the exact source text.
- English-US and no-table calls return the exact source text.
- Output is updated only after validation and lookup complete successfully.
- The method does not call `OnTextFormatted(String*)` or copy into the legacy
  output buffer; those interfaces remain byte-oriented.

The API is intentionally literal-only. Tokenized text must continue through the
existing legacy formatter until a separately specified UTF-8 token/placeholder
contract is implemented. The method is compiled only for `PIRATES_MODERN`; the
matching build retains the original `TextFormatter` interface and implementation.
