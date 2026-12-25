# Project state

**Last updated:** 2026-12-25  
**Repository:** \`knightofflamingsword-beep/pirates-archlinux\`  
**Platform:** Linux / Arch Linux only  
**Main baseline used by current formatter migration docs:** \`e5c2cc66c9fa67a8c6df719efb137b207a1d45a5\`  
**Resources submodule:** \`9670b872380232611887a65837e1841314b07fe7\`

## Current objective

Complete the UTF-8 text/formatter migration analysis while preserving legacy behavior and avoiding unrelated gameplay, graphics, global string, save-format or asset changes.

The active project phase is **read-only analysis**. Do not create implementation tasks or implementation PRs until every remaining audit and cross-package dependency has been reviewed and the owner explicitly approves the complete implementation plan.

## Formatter Package 3 status

Historical inventory: 325 raw formatter operations across seven \`src/town/\` files. After 55 migrated operations in PRs #131 and #133, 270 raw inventory operations remain; this is not a claim that all 270 must be migrated.

| Area | Raw operations | Analysis status | Implementation status |
|---|---:|---|---|
| 3A — TradeScreen + Shipwright labels/prompts | 35 | Completed | Merged, PR #133 |
| 3B — TownMenu::VisitTown | 20 | Completed | Merged, PR #131 |
| 3C — TownLeaders | 58 | Accepted | Not implemented |
| 3C — TownGossip | 10 | Accepted | Not implemented |
| 3D — Tavern | 84 | Pending | Not started |
| 3E — Governor | 83 | Pending | Not started |
| Separately scoped residuals | 35 | Pending disposition | Not started |

Package 3C analysis is closed for its two helpers (68 operations total), but this does not close the overall Package 3 analysis gate.

## Accepted TownGossip findings

Detailed report: [docs/formatter-package-3c-towngossip-audit.md](../docs/formatter-package-3c-towngossip-audit.md).

- 10 raw operations in two helpers; complete known caller and buffer-owner chains are documented.
- 87 catalogue keys checked: 86 preserve source placeholder order; exactly one benign reorder exists, \`306D04D1\`.
- Branch-B control \`D17701D0\` preserves its source order. Its FEMALE \`CITYNAME1\` is the starting/observed city; MALE \`CITYNAME2\` is the destination city.
- Placeholder argument binding is index-based in production \`FormatUtf8\`.
- Runtime resolver behavior and static catalogue-contract validation are separate: invalid/out-of-range index or wrong numeric kind fails before output publication; repeated or omitted valid indices are accepted by the runtime resolver, while static source-contract checks should reject multiset mismatch.
- The proposed native test target and caller-harness limitations are documented; the tests are **not implemented**.

## Open documentation PR

PR #134: [docs: sync formatter migration status](https://github.com/knightofflamingsword-beep/pirates-archlinux/pull/134).

This branch is the active documentation PR for formatter migration status. Keep related Markdown knowledge updates in this PR rather than opening duplicate documentation PRs. Do not merge it without the owner's direction. Verify the current PR head before editing.

Current PR head is recorded in the PR metadata; do not rely on a hardcoded SHA in this file.

## Source-of-truth documents

- [UTF-8 migration audit](../docs/utf8-migration-audit.md) — main migration ledger and project-wide invariants.
- [Package 3 inventory](../docs/formatter-package-3-inventory.md) — historical 325-operation inventory and status.
- [TownGossip audit](../docs/formatter-package-3c-towngossip-audit.md) — accepted detailed source audit.
- [Formatter roadmap](../docs/formatter-migration-roadmap.md) — provisional sequence and analytical exit criteria; not implementation authorization.
- [Testing baseline](../docs/testing-baseline.md) — existing tests and proposed test boundaries, with limitations.
