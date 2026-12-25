# Audit digest — text representation, UTF-8 and localization

**Status:** consolidated from accepted and historical audits; see each source report for its exact baseline.  
**Current migration reference baseline:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5.

## Canonical reports
- [UTF-8 Migration Audit](../../docs/utf8-migration-audit.md) — especially §§1–2, 11–14, 16–17 and 20.
- [String / WideString usage audit](../../docs/string-usage-audit.md).
- [UTF-8 text core API](../../docs/utf8-text-core-api.md).
- [StringTable UTF-8 lookup](../../docs/stringtable-utf8-lookup.md).

## Accepted representation model

- The legacy String type is BasicString<char>; its Length and indexing are measured in stored bytes, not Unicode code points.
- WideString is BasicString<wchar_t>. The Linux build uses the existing 16-bit wchar_t ABI; do not assume it is a portable Unicode scalar string.
- UTF-8 primitives and the owning Utf8Text abstraction are additive. Utf8Text validates UTF-8 and exposes code-point operations; it does not normalize text, implement grapheme segmentation, or implicitly convert into legacy String.
- CP1251 compatibility remains an explicit boundary. Do not globally redefine String / WideString or silently convert legacy byte data during consumer migrations.

## Localization and lookup

- Localization source data includes static and dynamic UTF-8 TSV catalogues plus text.ini token definitions.
- StringTable retains the legacy lookup API and adds LookupUtf8 for exact validated UTF-8 text. Do not lose valid UTF-8 catalogue content by routing it through a lossy legacy conversion.
- Formatter token expansion, hash input bytes, placeholder indices, gender suffixes, and TSV lookup behavior are compatibility contracts. A consumer audit must inspect the real token definitions and producer arguments; token names alone do not establish argument meaning.
- Missing-key behavior and empty translations are distinct and must preserve the existing contract.
- Catalogue source columns may be absent for some rows. Reconstructing a key's source preimage from token-expansion rules is separate from reading the optional TSV source field.

## Text-file import

TextFileStream is an encoding-aware byte reader with BOM behavior, not a general-purpose Unicode decoder. UTF-8 / UTF-16 / UTF-32 handling and conversion belong at explicit import boundaries. Keep its read, line, BOM, fallback and error semantics under test; do not infer Unicode correctness from BOM detection alone.

## Migration safety

- Keep UTF-8 and CP1251 fragments out of the same logical output chain.
- Stage complete UTF-8 output and publish only after validation succeeds; otherwise replay the complete chain through the legacy path where that consumer's contract requires fallback.
- Preserve source byte hashing, control bytes, line endings, markup, token argument types and exact placeholder indices.
- Do not migrate save keys, identifiers, hashes, CRCs, FPK IDs or binary structures as ordinary display text.

## Evidence hierarchy

The consolidated UTF-8 audit contains historical sections and later revalidation. Use the current revalidation sections and §20 ledger for current status; never quote an early-baseline finding as current without checking its addendum. The String usage audit's original upstream baseline was d8ce9db8064ca4d7199d87da8f7e764f2db26c4f (2026-12-23).
