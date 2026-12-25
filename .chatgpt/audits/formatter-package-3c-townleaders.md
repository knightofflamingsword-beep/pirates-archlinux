# Formatter Package 3C — TownLeaders audit record

**Status:** accepted analytical audit; closed for this scope. Implementation has not started.  
**Repository:** knightofflamingsword-beep/pirates-archlinux  
**Project baseline:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5  
**Platform:** Linux / Arch Linux only.  
**Canonical project inventory:** [docs/formatter-package-3-inventory.md](../../docs/formatter-package-3-inventory.md)  
**Consolidated migration ledger:** [docs/utf8-migration-audit.md](../../docs/utf8-migration-audit.md)

## Scope and counts

TownLeaders contributes 58 raw formatter operations. The accepted grouping is:

| Group | Operations |
|---|---:|
| TL-A | 17 |
| TL-B | 21 |
| TL-C | 20 |
| **Total** | **58** |

All 58 operations are migration candidates. Do not split the four literal-only calls into a deferred or excluded group.

## Literal-only calls

The four literal-only formatter calls at TownLeaders.cpp lines 173, 175, 322 and 452 must be included through FormatUtf8Literal. They are static literal formats without token placeholders. The audit found no basis for treating them as a separate non-migratable category.

## Accepted analysis boundary

- This is a read-only source audit result, not an implementation authorization.
- Preserve exact caller semantics and output-chain behavior as documented in the Package 3 inventory.
- Do not silently expand this TownLeaders scope to TownGossip, Tavern, Governor, TownMenu::VisitMerchant, DivideLoot or other residuals.
- Reuse this accepted analysis; do not re-audit TownLeaders absent a concrete source change or a specific unresolved question.
- Implementation, when eventually authorized, must use a production-linked test strategy and remain within the Linux/Arch project target.

## Relationship to the rest of Package 3

TownLeaders (58) and TownGossip (10) together make up the accepted Package 3C analytical scope (68 operations). Neither helper's acceptance closes the overall Package 3 gate. Tavern (84), Governor (83), and the 35 separately scoped residual operations remain outstanding.

## Source of truth

This file records the accepted TownLeaders result that was previously available in project-session analysis. The full 325-operation source inventory and package context remain in [docs/formatter-package-3-inventory.md](../../docs/formatter-package-3-inventory.md). If a future source-level correction changes a call count or candidate disposition, update both records against the new explicit source baseline.
