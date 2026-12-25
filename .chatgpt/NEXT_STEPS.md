# Next steps

**Current phase: read-only analysis only. Do not start implementation.**

Before starting a task, read PROJECT_STATE.md and audits/INDEX.md. Revalidate the current source baseline and relevant PR head. Reuse accepted Package 3C findings; do not reopen them without a concrete source change or unresolved dependency.

## 1. Package 3D — Tavern (84 operations): audit accepted; B1 remains open

The read-only audit is accepted and recorded in [the full report](../docs/formatter-package-3d-tavern-audit.md) and [digest](audits/formatter-package-3d-tavern.md). Do not repeat the 84-call inventory or reopen accepted sections without a concrete discrepancy.

Remaining analytical dependency:
- Find the historical producer/authoritative legacy source for active `g_deliveryMissions` records, or a provenance-confirmed compatible save containing `MT_NationAttacksTown`.
- Establish the persisted `DeliveryMission::ship` domain for that record and whether the shared `SF_Rumoured` postlude applies.
- If no source/save evidence can be obtained, retain B1 explicitly unresolved; do not synthesize a fixture or invent a field contract.
- The 37 test scenarios are proposed only; no production-linked Tavern test has been implemented or executed.


## 2. Package 3E — Governor (83 operations)

Complete a read-only audit of all 83 operations:
- trace caller/callee chains, dynamic producers, token argument contracts and output consumers;
- document dialogue dispatch, state transitions, choice indices, random calls and side effects;
- map hooks, buffer and wrapping behavior, failure paths and whole-chain fallback;
- identify overlaps with accepted TownLeaders functions without silently expanding scope;
- propose production-linked test boundaries.

## 3. Package 3F — exceptional dialogue chains (33 operations): accepted

The read-only audit is accepted and recorded in [the full report](../docs/formatter-package-3f-exceptional-dialogues-audit.md) and [digest](audits/formatter-package-3f-exceptional-dialogues.md). Do not repeat the 33-operation audit without a concrete discrepancy. It is not implemented and does not authorize implementation.

Only two separately scoped residual operations remain:
- separate TradeScreen "Your fleet is full" message: 1;
- Shipwright refusal: 1.

Provide a documented disposition for these two operations. Do not assume that exclusion from Package 3 means permanent exclusion from UTF-8 migration.

## 4. Consolidation and exit gate

After the remaining audits:
- reconcile every raw inventory operation with an accepted disposition;
- resolve shared helper dependencies and caller ownership across packages;
- combine test strategy and migration invariants without duplicating accepted audits;
- record remaining uncertainties, evidence quality and risk decisions in the canonical report and audit register;
- present the consolidated analysis for explicit owner review.

**Implementation gate:** no implementation assignments, source edits or code PRs until the owner explicitly declares the overall analytical phase complete and approves the implementation plan.
