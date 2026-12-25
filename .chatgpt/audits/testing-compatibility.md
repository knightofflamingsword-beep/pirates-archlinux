# Audit digest — tests, compatibility and evidence limits

**Current migration reference baseline:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5.

## Canonical reports
- [Regression test baseline](../../docs/testing-baseline.md).
- [Formatter compatibility audit](../../docs/formatter-compatibility-audit.md).
- [Name lifecycle production-test report](../../docs/name-lifecycle-production-test-report.md).
- [TownGossip accepted test boundary](../../docs/formatter-package-3c-towngossip-audit.md).
- [UTF-8 migration audit](../../docs/utf8-migration-audit.md).

## Evidence rules

Every report must distinguish:
1. tests that exist and were actually executed;
2. production translation units compiled by those tests;
3. narrow stubs and substituted engine boundaries;
4. source-contract or Python checks that do not execute production behavior;
5. proposed tests not yet implemented;
6. runtime behavior not exercised by the harness.

A green API-level test does not establish consumer parity. A source assertion does not establish runtime behavior. A harness that reconstructs a caller's logic does not prove that it compiled the real caller translation unit.

## Production-linked coverage milestones

- Formatter Package 3A and 3B have production-linked consumer tests associated with their merged changes (#133 and #131).
- IntroScene #132 exercises six captions through shared production caption/formatter helpers; it does not compile the complete engine-heavy IntroScene.cpp translation unit.
- The name lifecycle report documents production implementations compiled and called, plus explicit stubs and omitted user journeys.
- TownGossip's proposed native target is town_gossip_utf8_check with CTest namespace game.formatter_package_3c.town_gossip.*. This remains a proposed test design, not an implemented target.

## Compatibility gaps and test requirements

- Side-by-side legacy/new parity over identical inputs is not established globally merely by successful consumer-specific tests.
- OnTextFormatted behavior must be traced by consumer and language; a single consumer's explicit handling does not characterize all formatter paths.
- Buffer ownership, append/overwrite behavior, complete-chain fallback, save-name bytes, list-token expansion, markup, wrapping order and language gates require consumer-level tests.
- Use the Linux/Arch build and relevant native CTest suites. Do not introduce Windows build or CI requirements.
- Keep old-format/save compatibility tests separate from display-text tests.

## TownGossip-specific test semantics

- Known benign reorder 306D04D1 must succeed because placeholders bind by numeric index.
- D17701D0 is the order-preserving branch-B control with starting/observed FEMALE city at index 1 and destination MALE city at index 2.
- Production FormatUtf8 rejects malformed/out-of-range indices and wrong numeric argument kinds before output publication. It accepts repeated valid placeholders and omitted supplied valid arguments.
- Static source-contract tests must reject duplicate/missing/invalid placeholders by comparing catalogue and reconstructed-source multisets separately from ordered sequences.


## Disposition of the six formatter-core gaps

The six historical compatibility-test gaps have individual statuses in [the canonical report](../../docs/formatter-core-six-gap-disposition.md). They are not six blanket blockers: complete buffer publication and whole-chain fallback are mandatory per migrated consumer; FormatUtf8Literal is restricted to ASCII/no-@ source; global parity, broad English hook and legacy-quirk characterization are deferred until language expansion or legacy retirement; the invalid CP1251 0x98 __VAR fixture is defensive coverage for an expanded input domain. Russian refusal translations remain out of scope for UTF-8 migration; current English fallback is preserved. Existing Package 3A/3B tests cover their own production consumers only.
