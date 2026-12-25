# Next steps

**Current phase: read-only analysis only. Do not start implementation.**

## 1. Package 3D — Tavern (84 operations)

Produce one comprehensive source audit before any implementation planning:
- enumerate all 84 operations and map every call to its complete caller/callee chain;
- trace dynamic string producers, token types and indexed arguments;
- document all dialogue/state-machine branches, random calls, choices and gameplay side effects;
- map SetText/AppendText ownership, prefixes, buffers, WordWrap and publication boundaries;
- inspect OnTextFormatted and language gates;
- classify early returns, fallback behavior and complete logical output chains;
- identify test seams and a production-linked native test design with explicit limitations.

Baseline must be revalidated against current main before source conclusions are finalized. Reuse TownLeaders and TownGossip findings rather than reopening them without a specific dependency.

## 2. Package 3E — Governor (83 operations)

After or alongside Tavern analysis, complete a read-only audit of all 83 operations:
- trace caller/callee chains, dynamic producers, token argument contracts and output consumers;
- document dialogue dispatch, state transitions, choice indices, random calls and side effects;
- map hooks, buffer and wrapping behavior, failure paths and whole-chain fallback;
- identify overlaps with already accepted TownLeaders functions without silently expanding scope;
- propose production-linked test boundaries.

## 3. Separately scoped residuals (35 operations)

Provide a documented, evidence-based disposition for each group:
- TownMenu::VisitMerchant: 3;
- TownMenu::DivideLoot: 20;
- TradeScreen prize-ship panel: 10;
- separate TradeScreen \`Your fleet is full\` message: 1;
- Shipwright refusal: 1.

Do not assume that "excluded from Package 3" means permanently excluded from UTF-8 migration.

## 4. Consolidation and exit gate

After the remaining audits:
- reconcile every raw inventory operation with an accepted disposition;
- resolve shared helper dependencies and caller ownership across packages;
- combine test strategy and migration invariants without duplicating accepted audits;
- record remaining uncertainties and risk decisions;
- present the consolidated analysis for explicit owner review.

**Implementation gate:** no implementation assignments, source edits or code PRs until the owner explicitly declares the analytical phase complete and approves the implementation plan.
