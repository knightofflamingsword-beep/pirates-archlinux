# Audit digest — UTF-8 names, save lifecycle and P64X

**Status:** name lifecycle audited with production-linked test evidence; save/P64X compatibility constraints documented.  
**Current migration reference baseline:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5.

## Canonical reports
- [Name lifecycle audit](../../docs/name-lifecycle-audit.md).
- [Production-linked name lifecycle test report](../../docs/name-lifecycle-production-test-report.md).
- [P64X format proposal and compatibility record](../../docs/p64x-format-proposal.md).
- [UTF-8 Migration Audit](../../docs/utf8-migration-audit.md), especially §§5 and 18–19.

## Name lifecycle

The audited lifecycle spans validated name-table import, UTF-8 name storage, legacy projection/reconciliation, player and ship-name editing, fleet capture/removal, flagship promotion, and save/load. The name codec carries 137 strings (one player name, 128 city names and eight player ship names) without embedding the full legacy gender/plural metadata model.

Important constraints:
- Keep UTF-8 storage and legacy CP1251 projections distinct and reconcile them only through the established boundary.
- Preserve fleet slot movement, capture/removal, flagship promotion, metadata and lazy initialization semantics.
- Enforce name length and validity at the store/save boundary as well as at user input. Input acceptance is field-specific; do not apply player-name restrictions to unrelated legacy save fields.
- PR #114's player-name pipe handling is a later correction to the original lifecycle baseline. The audit documents the pre-#114 risk and the correction.
- The production-linked test report names the real production translation units it compiles and the file/render/audio/SDL boundaries it stubs. It explicitly does not claim to run the full NewGame or world-generation journey.

## Save and P64X

- The original legacy save core remains the compatibility boundary.
- P64X is an optional extension appended after the legacy payload; unknown data must not corrupt the legacy reader's ability to use the core save.
- The UTF-8 names payload is an explicitly versioned tag, with bounded lengths, validation and integrity checking.
- Extension reads must not publish partial state. Invalid/duplicate/corrupt extension data must follow the documented rejection and legacy fallback policy.
- Do not reorder legacy save fields, change the core marker, silently reinterpret existing fields, or redesign the P64X envelope as part of ordinary text migration.
- The P64X proposal is a compatibility/design record. A proposed future schema change is not approval to change the runtime format.

## Evidence rule

Use the production test report for what is actually executed. Distinguish those scenarios from proposed tests and from full gameplay journeys that the harness deliberately does not compile.
