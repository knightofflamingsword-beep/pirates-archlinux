# Next steps

**Current phase: read-only analysis only. Do not start implementation.**

Before starting a task, read PROJECT_STATE.md and audits/INDEX.md. Revalidate the current source baseline and relevant PR head. Reuse accepted Package 3C findings; do not reopen them without a concrete source change or unresolved dependency.

## 1. Package 3D — Tavern (84 operations): audit accepted; B1 closed for stock-game reachability

The read-only audit and follow-up are recorded in [the full Tavern report](../docs/formatter-package-3d-tavern-audit.md), [the provenance supplement](../docs/deliverymission-provenance-audit.md) and [digest](audits/formatter-package-3d-tavern.md). B1 is closed for unmodified stock gameplay: invasion creates a `Mission`, not a `DeliveryMission`. Do not fabricate a vanilla fixture or repeat the accepted 84-call inventory. External edited/modded records remain outside the established field contract.
- The 37 test scenarios are proposed only; no production-linked Tavern test has been implemented or executed.


## 2. Package 3E — Governor (83 operations): audit accepted

The full read-only audit and digest are recorded in [the full report](../docs/formatter-package-3e-governor-audit.md) and [digest](audits/formatter-package-3e-governor.md). Do not repeat the O01–O83 inventory or reopen accepted findings without a concrete source discrepancy.

Implementation constraints that must remain visible:
- Shared B1: the MT_NationAttacksTown DeliveryMission case is stock-game-unreachable; preserve it defensively only for nonstandard edited/modded records. The helper's side-effect/replay constraint remains independent.
- B14: retain conditional O75/O76 replacement and unconditional active-mission WordWrap/ShowGovernorBox/route consumer; unknown detailedType can display carried-forward buffer text.
- Keep DescribeNearbyDeliveryMission, CreateMendozaQuest and ReceiveGiftFromDaughter owner chains legacy until one-shot side-effect / pure-text replay boundaries exist.
- G3E-01–G3E-35 are proposed only; no tests, build, runtime or visual validation were executed.
- Acceptance of this audit does not authorize implementation.

## 3. Package 3F — exceptional dialogue chains (33 operations): accepted

The read-only audit is accepted and recorded in [the full report](../docs/formatter-package-3f-exceptional-dialogues-audit.md) and [digest](audits/formatter-package-3f-exceptional-dialogues.md). Do not repeat the 33-operation audit without a concrete discrepancy. It is not implemented and does not authorize implementation.

Two separately scoped residual operations remain in the raw inventory:
- TradeScreen "Your fleet is full" (1): read-only audit complete; accepted as a UTF-8 migration candidate using the existing literal helper. The HUD test belongs in the existing Headless Package 3A target. See [the focused report](../docs/formatter-package-3-trade-fleet-full-audit.md). No implementation has started.
- Shipwright refusal (1): read-only audit accepts a UTF-8 literal candidate with a legacy guard for `g_bTalkLikeAPirateDay`; see [the focused report](../docs/formatter-package-3-shipwright-refusal-audit.md). The separate Headless=false helper-test design is documented, but no helper, target or test is implemented.

Both residuals now have technical candidate dispositions, not implementation authorization. The remaining refusal-catalogue decision—whether to add Russian translations for the shared refusal literals—is an owner/product decision. Do not assume that exclusion from Package 3 means permanent exclusion from UTF-8 migration.

## 4. Consolidated owner review and exit gate

The read-only Package 3 analytical work is consolidated in [docs/formatter-analytical-closure.md](../docs/formatter-analytical-closure.md). The report reconciles the 325-operation inventory, 55 merged migrations and all 270 remaining raw operations; it also records shared formatter invariants, accepted package findings, residual candidate dispositions and test-evidence limits.

The remaining owner-review items are:
- Decide whether to add Russian translations for the nine shared refusal literals or preserve the current English-source fallback.
- Decide whether to close the six general formatter-core compatibility gaps in `docs/formatter-compatibility-audit.md` before consumer implementation, or explicitly defer any of them with accepted risk.
- Review and explicitly accept the consolidated analytical report and implementation sequence.

All Package 3C–3F and residual implementation tests remain proposals/designs; no new CMake target or test was implemented or run in this analysis. The overall gate therefore remains open.

**Implementation gate:** no implementation assignments, source edits or code PRs until the owner explicitly declares the overall analytical phase complete and approves the implementation plan.
