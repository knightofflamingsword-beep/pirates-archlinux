# Formatter core — disposition of six historical compatibility gaps

**Status:** analytical dispositions complete; no source or test changes made  
**Source baseline:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5  
**Platform:** Linux / Arch Linux only  
**Purpose:** distinguish migration blockers from deferred test debt before continuing the UTF-8 transition.

## 1. Scope decision

The primary workstream is the UTF-8 text/formatter migration. Russian translation coverage is not part of this migration task. No Russian catalogue entries are being added for the nine shared refusal literals; their current English-source fallback remains unchanged. Translation review can be handled separately after the technical migration.

The six items below were historically listed together as open compatibility-test gaps. They do not have equal severity and should not be treated as one blanket gate.

## 2. Disposition summary

| # | Historical gap | Current disposition | What gates the work |
|---|---|---|---|
| 1 | Side-by-side legacy/new parity | **Defer the reusable global suite.** It is not a prerequisite for each incremental Russian consumer migration because the APIs have intentional semantic differences. | Before changing the default formatter or removing the legacy path, add a curated common-contract parity suite with an explicit allowlist of intentional differences. |
| 2 | OnTextFormatted divergence | **Defer core-wide characterization.** The normal Russian path does not use the English Pirate-Day or Canadian-English decorations. | Keep non-Russian/English consumers on the legacy path. Characterize the hook before migrating any English consumer or removing the legacy path. |
| 3 | m_output / g_strBuffer mirror contract | **Mandatory per consumer; no separate generic core suite required now.** The consumer must publish the complete UTF-8 result before a buffer-reading operation. | Every migration group must test publication, overwrite/append behavior, wrapping and whole-chain fallback. #131/#133 cover selected consumers, not every future caller. |
| 4 | Non-ASCII FormatUtf8Literal hashing | **Restrict the API by call-site policy.** Use FormatUtf8Literal only for pure-ASCII literals containing no @. For non-ASCII source text, use FormatUtf8(source, {}, output), which constructs the configured legacy-codepage lookup key. | Before introducing any non-ASCII FormatUtf8Literal caller, either make that API codepage-correct or reject non-ASCII input explicitly and test the restriction. |
| 5 | Legacy parser quirks | **Defer full legacy characterization until legacy-path retirement.** The new typed API deliberately rejects malformed token syntax and supports multi-digit/reusable placeholders; exact parity is not its contract. | During incremental migration, screen literal candidates for @, test the new path's failure atomicity, and preserve legacy fallback. Before removing legacy, pin every intentional old/new delta. |
| 6 | Invalid CP1251 __VAR value end-to-end | **Defer the extra negative fixture; current checked-in list data is clean.** The UTF-8 formatter strictly rejects a decoded U+FFFD value and returns failure without publishing partial output. | Add an explicit invalid-byte fixture (for example CP1251 byte 0x98, which decodes to U+FFFD) before accepting untrusted/edited list data or changing text.ini import semantics. |

## 3. Source and test evidence

### Gap 1 — parity is a curated contract, not byte-for-byte equivalence

The legacy and UTF-8 pipelines intentionally differ in several places: strict failure for malformed @ syntax, placeholder index width and reuse, typed argument validation, code-page conversion, catalogue projection, hook invocation, and output-buffer publication. A single unconditional equality assertion would either fail on approved differences or obscure them.

The merged Package 3A and 3B test groups provide production-linked consumer evidence (15 CTest scenarios each). They do not constitute a global legacy/new parity suite. For incremental migration, test each real consumer against its expected Russian output and fallback behavior. A curated parity suite becomes important before switching defaults or deleting the legacy implementation.

### Gap 2 — hook behavior is language-scoped

PiratesTextFormatter::OnTextFormatted() applies Pirate-Day transformations and a Canadian-English suffix. The normal Russian language-selection branch does not activate those modes. The new UTF-8 APIs do not call the legacy hook.

Therefore this is not a blocker for the established Russian-only migration gate while English and other non-Russian consumers remain on SetText / AppendText. It becomes a blocker as soon as an English consumer is moved to the UTF-8 API or the legacy path is retired. IntroScene Package 4A explicitly accounts for its own required hook; that is not proof for all consumers.

### Gap 3 — buffer publication remains a hard consumer contract

Legacy FormatV() copies its result to m_output; the new UTF-8 APIs return owning Utf8Text and do not publish into g_strBuffer automatically. Many downstream UI functions read the shared buffer rather than the returned value.

The general core-level mirror test can be deferred because the real failure mode is caller integration. Each consumer migration must prove that it publishes the full result, with capacity and NUL termination preserved, before WordWrap, measurement, drawing, MessageBox or another buffer consumer. The tests must also preserve SetText overwrite versus AppendText append semantics and replay the entire logical chain through legacy formatting on failure. The existing #131/#133 tests provide examples, not blanket coverage.

### Gap 4 — the two literal APIs have different safe usage

In TextFormat.cpp, FormatUtf8Literal() hashes the bytes supplied to it. The typed FormatUtf8() path converts source scalars into the configured CP1251/CP1252 legacy key before lookup. The token test TestNonAsciiLiteralUsesLegacyCodePageKey demonstrates the correct non-ASCII source-key path through FormatUtf8().

The standalone test_textformatter_utf8.py currently includes a synthetic table keyed by the raw UTF-8 bytes of "Текст" for FormatUtf8Literal(). That fixture demonstrates the method's current raw-byte behavior; it does not establish compatibility with the real legacy-codepage catalogue contract. The existing consumer-audit rule is therefore retained: literal helper callers must be pure ASCII and contain no @; use FormatUtf8(source, {}, output) for a non-ASCII source literal. The method currently accepts non-ASCII input, so the restriction is a call-site contract rather than a runtime guard.

### Gap 5 — intentional parser differences must not be mistaken for regressions

The legacy formatter passes some unknown/trailing @ text through and has single-digit, single-use placeholder behavior. The new typed formatter rejects malformed token syntax atomically and supports multi-digit/reusable placeholders. Those are known behavior differences, not evidence that the new path must reproduce every legacy parser quirk.

For current consumer migrations, audit the literal and token input, test typed argument/placeholder failures, and retain whole-chain legacy fallback. A dedicated legacy characterization suite is most valuable before the legacy parser is removed, when its old behavior can no longer be used as the fallback oracle.

### Gap 6 — invalid CP1251 list data is a defensive boundary

Cp1251::DecodeByte(0x98) maps to U+FFFD; TextFormatter::FormatUtf8() rejects that decoded value in its legacy-list conversion. It also rejects NUL. The current text.ini scan recorded in the formatter audit found no such undefined CP1251 values. Existing token tests cover a malformed NUL-containing legacy list and a separate undefined CP1252 byte, but do not include the CP1251 0x98 end-to-end fixture.

This is useful defensive regression coverage, but the known checked-in input does not make it a blocker for current consumer migration. Add it before broadening the accepted input domain or changing text.ini encoding/import behavior.

## 4. Binding migration rules from this disposition

1. Keep the current Russian-only UTF-8 gate where the consumer audit establishes it. Leave English/non-Russian behavior on the legacy path until hook and language-table behavior are explicitly addressed.
2. For every migrated caller, publish the complete UTF-8 result to the exact buffer consumed downstream. Test the real consumer's overwrite/append, wrapping and drawing/MessageBox order.
3. On any validation, formatting, conversion or publication failure, discard the whole staged result and replay the entire side-effect-free text chain through the legacy path. Never mix UTF-8 and CP1251 fragments.
4. Never repeat RNG, mission/ship creation, scene transitions or player-state mutations as part of a formatting fallback.
5. Use FormatUtf8Literal only for pure-ASCII source literals with no @. Use FormatUtf8(source, {}, output) for non-ASCII source text.
6. Do not add refusal translations or otherwise change catalogue wording in this migration. Preserve the current English fallback until a separate localization task is approved.

## 5. What is still required before wider migration

The six historical gaps do not form a single blocker for the existing incremental Russian migration. The hard requirements now are per-consumer publication/fallback tests and correct API selection. Before enabling UTF-8 formatting for English or removing legacy formatting, the project must separately close the language-hook and parity questions, characterize the old behavior that is intentionally retained, and verify every remaining consumer and catalogue format.

This report only disposes the six compatibility-test questions. It does not close unrelated UTF-8 foundation work in String/WideString, file import, fonts, text layout, rendering, localization loading or persistence. It does not authorize code or test changes. The Package 3 implementation assignments remain behind the owner's explicit acceptance of the consolidated analysis and implementation authorization.

## 6. Validation limits

This is a source-and-existing-test review at the pinned baseline. No source or test files were changed; no test, build, game run or visual check was performed. The references to #131/#133 describe existing merged test coverage, not test execution performed in this update.
