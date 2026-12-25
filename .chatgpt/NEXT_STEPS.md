# Next steps

**Current phase: read-only analysis only. Do not start implementation.**

Before starting a task, read PROJECT_STATE.md and audits/INDEX.md. Revalidate the current source baseline and relevant PR head. Reuse accepted Package 3C findings; do not reopen them without a concrete source change or unresolved dependency.

## 1. Package 3D — Tavern (84 operations)

Produce one comprehensive source audit before any implementation planning:
- enumerate all 84 operations and map every call to its complete caller/callee chain;
- trace dynamic string producers, token types and indexed arguments;
- document dialogue/state-machine branches, random calls, choices and gameplay side effects;
- map SetText/AppendText ownership, prefixes, buffers, WordWrap and publication boundaries;
- inspect OnTextFormatted and language gates;
- classify early returns, fallback behavior and complete logical output chains;
- identify test seams and a production-linked native test design with explicit limitations.

## 2. Package 3E — Governor (83 operations)

Complete a read-only audit of all 83 operations:
- trace caller/callee chains, dynamic producers, token argument contracts and output consumers;
- document dialogue dispatch, state transitions, choice indices, random calls and side effects;
- map hooks, buffer and wrapping behavior, failure paths and whole-chain fallback;
- identify overlaps with accepted TownLeaders functions without silently expanding scope;
- propose production-linked test boundaries.

## 3. Separately scoped residuals (35 operations)

Provide a documented disposition for each group:
- TownMenu::VisitMerchant: 3;
- TownMenu::DivideLoot: 20;
- TradeScreen prize-ship panel: 10;
- separate TradeScreen Your fleet is full message: 1;
- Shipwright refusal: 1.

Do not assume that exclusion from Package 3 means permanent exclusion from UTF-8 migration.

## 4. Consolidation and exit gate

After the remaining audits:
- reconcile every raw inventory operation with an accepted disposition;
- resolve shared helper dependencies and caller ownership across packages;
- combine test strategy and migration invariants without duplicating accepted audits;
- record remaining uncertainties, evidence quality and risk decisions in the canonical report and audit register;
- present the consolidated analysis for explicit owner review.

**Implementation gate:** no implementation assignments, source edits or code PRs until the owner explicitly declares the overall analytical phase complete and approves the implementation plan.
