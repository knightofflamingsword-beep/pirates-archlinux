# Formatter migration roadmap — plan after analytical closure

**Status:** provisional implementation roadmap; implementation is **not authorized yet**.  
**Current planning baseline:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5  
**Resources submodule:** 9670b872380232611887a65837e1841314b07fe7  
**Platform:** Linux/Arch only.

This document records the intended implementation approach so the decisions and sequencing are not lost. It does not replace the read-only audits, does not declare the remaining consumers ready for migration, and does not authorize code changes. The analytical stage must be completed and explicitly accepted by the project owner before implementation tasks or implementation PRs begin.

## 1. Current inventory and status

Package 3 starts from the historical inventory of **325 raw formatter operations** across seven source files. PRs #131 and #133 have migrated 55 operations:

| Area | Raw operations | Current status |
|---|---:|---|
| Package 3A — TradeScreen + Shipwright labels/prompts | 35 | Complete, PR #133 |
| Package 3B — TownMenu::VisitTown | 20 | Complete, PR #131 |
| Package 3C — TownLeaders | 58 | Read-only audit accepted; not implemented |
| Package 3C — TownGossip | 10 | Read-only audit accepted; not implemented |
| Package 3D — Tavern | 84 | Read-only audit accepted; B1 resolved for stock-game path; external edited/modded records unknown |
| Package 3E — Governor | 83 | Read-only audit accepted; implementation not authorized |
| Package 3F — VisitMerchant + DivideLoot + prize-ship panel | 33 | Read-only audit accepted; not implemented |
| **Separately scoped residuals** | **2** | Both read-only dispositions accepted as UTF-8 candidates; not implemented |

The remaining raw count is **270** (325 − 55). This is an inventory count, not a claim that all 270 calls must be migrated.

Package 3F has an accepted read-only audit for 33 operations: TownMenu::VisitMerchant (3), TownMenu::DivideLoot (20), and the TradeScreen prize-ship panel (10). See [the full Package 3F audit](formatter-package-3f-exceptional-dialogues-audit.md).
The two separately scoped residual operations in the raw inventory both have accepted read-only UTF-8 candidate dispositions:
- separate TradeScreen "Your fleet is full" message: 1 — existing literal helper; [focused consumer audit](formatter-package-3-trade-fleet-full-audit.md);
- Shipwright refusal: 1 — dynamic PirateHunter/CaptainGrudge source literals, UTF-8 literal path for Russian with legacy pirate-day guard; [focused consumer audit](formatter-package-3-shipwright-refusal-audit.md).

The Shipwright non-Headless helper-test design is also documented separately; neither helper nor target is implemented. Whether to author Russian translations for the nine shared refusal literals remains an owner/product decision. Both residual candidates are analytical dispositions only; the project-wide exit gate and explicit owner approval still apply.

## 2. Mandatory analytical closure — before implementation

The following work remains read-only:

1. **Package 3C analysis accepted.** TownLeaders (58 operations) and TownGossip (10 operations) have both completed read-only audits. The accepted TownGossip findings, edge cases and proposed production-linked test boundary are recorded in [formatter-package-3c-towngossip-audit.md](formatter-package-3c-towngossip-audit.md). Do not repeat these audits without a specific unresolved question. Package 3C is not implemented, and its implementation remains blocked by the project-wide analytical exit criteria and explicit owner approval.
2. **Package 3D — Tavern (84 operations): read-only audit accepted; B1 closed for stock-game reachability.** The complete audit and [historical provenance supplement](deliverymission-provenance-audit.md) are recorded. Invasion creates a `Mission` in `g_missions`, not a `DeliveryMission`; the upstream image-scan note reports no active table writes in the examined compiles. External edited/modded records remain unknown. The 37-scenario test proposal is not executed and does not authorize implementation.
3. **Package 3E — Governor (83 operations): read-only audit accepted.** The shared B1 producer/reachability question is resolved for stock gameplay by the [DeliveryMission provenance supplement](deliverymission-provenance-audit.md); external edited/modded records remain outside the established contract. B14 requires preserving conditional O75/O76 replacement and unconditional active-mission consumers. Side-effecting helper owner chains remain legacy until safe cached replay boundaries exist. The proposed G3E-01–G3E-35 matrix is not executed.
4. **Both separate residual consumer audits are complete.** TradeScreen `Your fleet is full` is a UTF-8 candidate through the existing literal helper ([audit](formatter-package-3-trade-fleet-full-audit.md)); Shipwright's PirateHunter/CaptainGrudge refusal is a UTF-8 literal candidate with a legacy pirate-day guard ([audit](formatter-package-3-shipwright-refusal-audit.md)). The separate non-Headless Shipwright test seam is specified in [its harness audit](formatter-package-3c-shipwright-refusal-harness-audit.md). The remaining refusal-catalogue wording/coverage decision is an owner/product choice, not an analyst gap. Package 3F (33 operations) is already accepted analytically; do not repeat its audit.
5. **Consolidate the cross-package findings.** Update the inventory and UTF-8 audit with exact source baselines, counts, dependencies, shared helpers, confirmed invariants, unresolved questions, proposed tests and accepted exclusions.

Each audit must distinguish source facts from hypotheses and static reachability from runtime-proven behavior. Existing accepted audits should be reused; do not repeat them without a specific missing question.

### Analytical exit criteria

Implementation remains blocked until all of the following are true:

- Every remaining raw operation has a unique inventory entry and a documented disposition.
- Every multi-fragment chain and shared helper has a traced owner and complete caller set.
- Dynamic format producers and their encoding/lifetime contracts are identified.
- The Russian-language gate, non-Russian behavior, OnTextFormatted behavior and whole-chain fallback policy are explicit for each consumer.
- Token argument types, list-index bounds, gender/plural fallbacks and catalogue misses have testable expected behavior.
- Buffer publication, overwrite/append semantics, NUL termination, capacity limits and WordWrap order are specified.
- Known hazards that are not part of the migration are recorded and protected from accidental scope expansion.
- A production-linked native test design exists for each proposed implementation group, including narrow and justified engine-boundary stubs.
- The project owner has reviewed and explicitly accepted the consolidated analysis and implementation sequence.

## 3. Provisional implementation sequence after approval

The current proposed order follows the existing Package 3 inventory. It may be adjusted only when the remaining audits expose a concrete dependency or risk.

### Stage 3C — TownLeaders + TownGossip

- TownLeaders: 58 operations; accepted read-only audit.
- TownGossip: 10 operations; accepted read-only audit.
- Combined inventory: 68 operations; both audits accepted, no implementation started.

Detailed TownGossip audit: [formatter-package-3c-towngossip-audit.md](formatter-package-3c-towngossip-audit.md). The accepted audit and shared test boundary are inputs to a future implementation plan, not permission to begin implementation. Package 3C must remain blocked until all project-wide analytical exit criteria are met and the owner explicitly approves implementation. When authorized, keep it as one coherent change; TownLeaders internal TL-A / TL-B / TL-C steps are implementation stages, not separate PRs.

### Stage 3D — Tavern

- Inventory: 84 operations; read-only audit accepted at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.
- Full evidence: [formatter-package-3d-tavern-audit.md](formatter-package-3d-tavern-audit.md).
- B1 is closed for unmodified stock-game reachability; no active `MT_NationAttacksTown` `DeliveryMission` producer is established. External edited/modded record semantics remain unknown; OOB is not confirmed.
- 37-scenario production-linked test matrix is proposed, not executed. No implementation task is authorized. Any later migration must first resolve or explicitly disposition B1 and pass the project-wide analytical exit gate.

### Stage 3E — Governor

- Inventory: 83 operations; read-only audit accepted at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.
- Full evidence: [formatter-package-3e-governor-audit.md](formatter-package-3e-governor-audit.md).
- The shared B1 producer question is resolved for stock-game reachability; preserve defensive behavior for nonstandard edited/modded records without inventing a value domain. B14's conditional overwrite/unconditional consumer and buffer carry-forward must be preserved.
- DescribeNearbyDeliveryMission, CreateMendozaQuest and ReceiveGiftFromDaughter owner chains remain legacy until a one-shot action / pure replay boundary exists.
- G3E-01–G3E-35 are proposals only; no production-linked test, build or runtime check is claimed. Acceptance does not authorize implementation.

### Separately scoped residuals

The two raw residual operations are not silently folded into 3C/3D/3E/3F. Both now have accepted read-only UTF-8 candidate dispositions: TradeScreen fleet-full warning using the existing literal helper and Shipwright's dynamic PirateHunter/CaptainGrudge refusal using the Russian literal path with a legacy pirate-day guard. Their focused audits and test requirements are linked above. No source or tests are implemented. Russian refusal-catalogue coverage remains an owner/product decision. All implementation remains blocked by the project-wide analytical exit gate and explicit owner approval.

## 4. Shared implementation contract

Subject to the final audit and owner approval, every consumer migration should follow these rules:

- Use the established UTF-8 formatter APIs; do not redefine global String / WideString semantics or redesign the formatter core as part of a consumer migration.
- Preserve the established Russian-only UTF-8 gate where the consumer audit confirms it. Keep non-Russian behavior on the legacy path unless an explicit, separately reviewed decision changes that contract.
- Stage UTF-8 output and publish only complete logical chains. On conversion, formatting, validation or publication failure, discard the staged chain and replay the entire chain through the legacy path. Never mix UTF-8 and CP1251 fragments or expose partial output.
- Preserve SetText overwrite and AppendText append semantics, output buffer ownership, NUL termination, capacity handling and the exact placement of WordWrap.
- Use typed token APIs and validate indices before conversion to unsigned sizes. Preserve current missing-key, gender and plural fallbacks; do not invent catalogue entries in a formatter migration.
- Audit OnTextFormatted per consumer. Do not assume the legacy hook is irrelevant without tracing its language/date/global-state conditions.
- Preserve selection indices, cancel/Escape paths, gameplay side effects, mission/state transitions and all non-formatting behavior.
- Keep existing known hazards out of scope unless a separate task explicitly authorizes their correction.

## 5. Test and PR strategy

For each approved coherent migration group:

1. Add a native CTest target that compiles and exercises the actual production consumer and formatter implementation.
2. Use only narrow link-time stubs at engine/render/audio/world boundaries. Do not replace production formatting behavior with test-only reimplementations.
3. Cover real Russian catalogue data, translated and missing-key cases, gender/plural fallbacks, literal-only formats, complete append chains, wrapping order, non-Russian legacy behavior and whole-chain fallback after injected failures.
4. Keep Python/source assertions supplementary; they do not substitute for production-linked behavior tests.
5. Run the Linux/Arch build and the group's native CTest suite. Report skipped checks accurately.
6. Put consumer implementation, its production-linked tests and directly related documentation in one PR for that coherent migration group. Do not split internal stages into separate PRs, and do not combine unrelated consumer migrations merely to reduce PR count.
7. Do not merge until reviewed and required CI checks are green.

## 6. Explicit project guardrail

**No implementation starts merely because this roadmap exists.** The immediate next work remains completion and review of the read-only audits in §2. Only after analytical exit criteria are met and the project owner explicitly approves the transition may implementation tasks be issued.

## 7. Related records

- docs/formatter-package-3-inventory.md — line-level 325-operation inventory and current package status.
- docs/utf8-migration-audit.md — consolidated UTF-8 migration findings and invariants.
- docs/testing-baseline.md — existing production-linked test coverage and CI evidence.
- docs/formatter-compatibility-audit.md — legacy/modern formatter compatibility gaps.
