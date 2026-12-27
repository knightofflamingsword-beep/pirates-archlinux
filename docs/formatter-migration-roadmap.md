# Formatter migration roadmap — plan after analytical closure

**Status:** Formatter Package 3 has **212/325 operations migrated** on current upstream main. PR #136 merged all 84 Tavern operations; PR #137 merged Governor C05/O29–O31 (3); PR #138 merged Governor C06/O32–O33 (2). Final CI runs #844, #846 and #849 passed all checks, including native CTest (110/110, 116/116 and 122/122 respectively) and package build. Tavern's 37-category audit matrix and visual/gameplay parity remain partial.  
**Audit baseline:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5  
**Current upstream main:** `deac8b149560a2ccb413d6aa9f96a85921897cdf`  
**Resources submodule:** 9670b872380232611887a65837e1841314b07fe7  
**Platform:** Linux/Arch only.  
**Remaining Package 3 inventory:** 113 operations (Governor 78, Package 3F 33, separate residuals 2).

## 1. Current inventory and status

Package 3 starts from the historical inventory of **325 raw formatter operations** across seven source files. PRs #131 and #133 have migrated 55 operations:

| Area | Raw operations | Current status |
|---|---:|---|
| Package 3A — TradeScreen + Shipwright labels/prompts | 35 | Complete, PR #133 |
| Package 3B — TownMenu::VisitTown | 20 | Complete, PR #131 |
| Package 3C — TownLeaders | 58 | Accepted | Complete, merged in PR #135 |
| Package 3C — TownGossip | 10 | Accepted | Complete, merged in PR #135 |
| Package 3D — Tavern | 84 | Accepted | 84/84 migrated in merged PR #136; 36 production-linked CTest scenarios + static source contract; CI #844 passed 110/110 native CTest, Linux/Arch build and package build; broader 37-category matrix remains partial |
| Package 3E — Governor | 83 | Accepted read-only audit; implementation remains task-scoped | C05/O29–O31 and C06/O32–O33 migrated in merged PRs #137/#138 (5 total); 78 operations remain legacy |
| Package 3F — VisitMerchant + DivideLoot + prize-ship panel | 33 | Read-only audit accepted; not implemented |
| **Separately scoped residuals** | **2** | Both read-only dispositions accepted as UTF-8 candidates; not implemented |

The current remaining raw count after PRs #131/#133, #135, #136, #137 and #138 is **113** (325 − 55 − 68 − 84 − 3 − 2). This is an inventory count, not authorization to migrate all remaining operations.

Package 3F has an accepted read-only audit for 33 operations: TownMenu::VisitMerchant (3), TownMenu::DivideLoot (20), and the TradeScreen prize-ship panel (10). See [the full Package 3F audit](formatter-package-3f-exceptional-dialogues-audit.md).
The two separately scoped residual operations in the raw inventory both have accepted read-only UTF-8 candidate dispositions:
- separate TradeScreen "Your fleet is full" message: 1 — existing literal helper; [focused consumer audit](formatter-package-3-trade-fleet-full-audit.md);
- Shipwright refusal: 1 — dynamic PirateHunter/CaptainGrudge source literals, UTF-8 literal path for Russian with legacy pirate-day guard; [focused consumer audit](formatter-package-3-shipwright-refusal-audit.md).

The Shipwright non-Headless helper-test design is also documented separately; neither helper nor target is implemented. Russian translations for the nine shared refusal literals are deferred outside the UTF-8 migration; preserve the current English-source fallback. Both residual candidates are analytical dispositions only; the project-wide gate and explicit owner approval still apply.

## 2. Read-only analytical closure and owner review

The Package 3 read-only analysis remains reconciled in [docs/formatter-analytical-closure.md](formatter-analytical-closure.md). Its immutable audit baseline is historical; the current implementation ledger is 212 migrated and 113 remaining after PRs #131/#133, #135, #136, #137 and #138. The closeout continues to record shared migration invariants, test designs and evidence limits.

Accepted analytical inputs include:
- **Package 3C — TownLeaders (58) and TownGossip (10):** implementation complete and merged in PR #135; required Linux CI checks were green at merge. The `@TOP10` producer bounds, upgrade-list alignment and test scene boundaries are documented.
- **Package 3D — Tavern (84):** all 84 original operations (55 `SetText`, 29 `AppendText`) are migrated through typed staging on `feat/formatter-package3d-tavern`. EventLog, delivery and Raymondo helpers accept optional text sinks; gameplay/state/RNG work remains in the one-shot producers, while only formatting participates in fallback. Raw newline appends and the English event suffix use `AppendRawLiteral`, preserving raw-`strcat` behavior and formatter-hook semantics. The production-linked target compiles the real `Tavern.cpp`, real formatter/resources and narrow headless UI seams; 36 production-linked Package 3D CTest scenarios plus a static source contract are registered. CI #777 only validated the earlier 14-scenario snapshot; see PR #136 for current-head CI.
- **Package 3E — Governor (83):** C05/O29–O31 and C06/O32–O33 are implemented in merged PRs #137 and #138, with six and five production-linked scenarios respectively (plus a C06 source-contract test). The other 78 operations remain unimplemented; B14 buffer carry-forward and side-effecting helper ownership remain binding constraints.
- **Package 3F — VisitMerchant (3), DivideLoot (20), prize panel (10):** exceptional-chain audit accepted; not implemented.
- **Separate residuals (2):** TradeScreen fleet-full and Shipwright PirateHunter/CaptainGrudge refusal are accepted as UTF-8 candidates. Their specific helper/test boundaries are documented; no implementation or tests exist.

Do not repeat these accepted audits without a concrete source discrepancy. Preserve the distinction between static source evidence, upstream reverse-engineering notes, existing CI records and unexecuted test proposals.

### Remaining owner-review and implementation evidence

1. **Refusal translations are deferred.** They are not part of the UTF-8 migration. Do not add Russian rows for the nine shared refusal literals in these formatter PRs; preserve the current English-source fallback unchanged. A later localization task may revisit wording and coverage.
2. **The six formatter-core questions have dispositions.** See [the canonical gap-disposition report](formatter-core-six-gap-disposition.md). A generic legacy/new parity suite and broad hook/legacy-quirk characterization are deferred until language expansion or legacy retirement. Buffer publication is a mandatory test requirement for every migrated consumer. FormatUtf8Literal is restricted to ASCII/no-@ sources; use FormatUtf8(source, {}, output) for non-ASCII source text. A negative invalid-CP1251 list fixture is defensive hardening, not a blocker for the currently checked-in clean text.ini.
3. **Package test evidence is focused, not exhaustive.** Package 3D now has a production-linked Tavern runtime harness with 35 CTest scenarios, in addition to the static source-scope contract. CI #777 passed the earlier 14-scenario snapshot only; the current 35-scenario branch requires green latest-head CTest and package build. The accepted 37-category audit matrix is only partially covered: villain quest/reward branches, the complete barmaid rumour/recruit/traveler matrices, gameplay-state snapshots, broad RNG parity and visual sign-off remain outstanding and must not be described as tested. Package 3E/3F and both residual harnesses remain designs only; no proposed scenario is claimed as existing evidence.

The analytical material remains reconciled. Implementation completed so far is limited to the explicitly merged Package 3 groups: 3A–3D, plus Governor C05 and C06. The remaining 78 Governor operations, Package 3F and residuals remain outside the scope of those migrations and require separate authorization.

## 3. Provisional implementation sequence after approval

The provisional order follows the accepted Package 3 inventory. Once the owner authorizes implementation, adjust sequencing only for a concrete dependency or risk found during implementation review; do not reopen accepted audits without a source discrepancy.

### Stage 3C — TownLeaders + TownGossip

- TownLeaders: 58 operations; all operations migrated through the town-only typed UTF-8 chain adapter.
- TownGossip: 10 operations; all operations migrated with independent typed lookups and preserved helper return/buffer semantics.
- Combined inventory: 68 operations; one coherent implementation PR with production-linked native CTest and static catalogue/source-scope contracts. Linux/Arch CI validation pending.

Detailed TownGossip audit: [formatter-package-3c-towngossip-audit.md](formatter-package-3c-towngossip-audit.md). The implementation was completed and merged in upstream PR #135 after its Linux CI jobs passed. TownLeaders TL-A / TL-B / TL-C remain internal coverage groupings, not separate PRs. The target compiles the real two production TUs with narrow scene/UI/gameplay seams; TownScene and PirateCaptainEncounter renderers remain outside the test.

### Stage 3D — Tavern

- Inventory: 84 original operations; read-only audit accepted at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.
- Full evidence: [formatter-package-3d-tavern-audit.md](formatter-package-3d-tavern-audit.md).
- B1 is closed for unmodified stock-game reachability; no active `MT_NationAttacksTown` `DeliveryMission` producer is established. External edited/modded record semantics remain unknown; OOB is not confirmed.
- Merged upstream PR #136 at `a6b592a3cb53844fd5ad6ebd97779789758912b2`; final CI #844 passed the complete workflow.
- 84/84 original formatter operations are migrated (55 `SetText`, 29 `AppendText`); no direct legacy formatter calls remain in `VisitTavern`. Two additional raw newline appends use `AppendRawLiteral` (typed staging in Modern, original `strcat` in Matching). All 17 `WordWrap` and seven `WordWrapToThreeLines` sites publish atomically through the adapter.
- `DescribeLogEvent`, `DescribeNearbyDeliveryMission` and `CreateRaymondoQuest` use optional text sinks; only their formatter operations are replayable. Event selection, delivery launch/name/rumour mutations, Raymondo ship/quest creation, RNG and log mutations stay outside fallback callbacks. `CommentAboutDaughterOrUpgradeOrGoods` retains its original one-or-two call short-circuit and independent buffer ownership.
- The Linux production-linked target compiles and executes the real `Tavern.cpp`, `TextFormatter`, `WordWrap`, EventLog/delivery producers and real Russian resources through narrow headless seams. Thirty-six production-linked Package 3D CTest scenarios cover typed names/raw separators, event and delivery chains, delivery-type/side-effect behavior, non-Russian replay, actual scene leave, hostile-haven refusal, the four intro variants, five bartender remarks, captain refusal and barmaid apology. CI #844 passed 110/110 native tests, Linux/Arch build and package build. No visual parity check or full 37-category matrix is claimed.
- Do not invent a stock `DeliveryMission` fixture or infer a modded field contract. The 37-category matrix remains partial; `docs/testing-baseline.md` maps every audit ID to existing evidence and remaining gaps. PR #136 is merged; no complete visual/gameplay parity is claimed.

### Stage 3E — Governor

- Inventory: 83 operations; read-only audit accepted at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.
- Full evidence: [formatter-package-3e-governor-audit.md](formatter-package-3e-governor-audit.md).
- The shared B1 producer question is resolved for stock-game reachability; preserve defensive behavior for nonstandard edited/modded records without inventing a value domain. B14's conditional overwrite/unconditional consumer and buffer carry-forward must be preserved.
- DescribeNearbyDeliveryMission, CreateMendozaQuest and ReceiveGiftFromDaughter owner chains remain legacy until a one-shot action / pure replay boundary exists.
- C05/O29–O31 is merged in PR #137 (six production-linked scenarios; CI #846 116/116 CTest, Linux/Arch build and package build passed). C06/O32–O33 is merged in PR #138 (five production-linked scenarios plus source contract; CI #849 122/122 CTest, Linux/Arch build and package build passed). The remaining 78 Governor operations are not implemented by those bounded PRs; preserve B14 and the side-effecting helper constraints.

### Separately scoped residuals

The two raw residual operations are not silently folded into 3C/3D/3E/3F. Both have accepted read-only UTF-8 candidate dispositions: TradeScreen fleet-full warning using the existing literal helper and Shipwright's dynamic PirateHunter/CaptainGrudge refusal using the Russian literal path with a legacy pirate-day guard. Their focused audits and test requirements are linked above. No source or tests are implemented. Refusal translations are deferred outside this migration; current English fallback remains. Implementation still requires explicit owner approval.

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

**Implementation authorization is task-scoped.** Package 3A–3D and Governor C05/C06 are merged. The remaining 78 Governor operations, Package 3F and the two residuals remain separately scoped and are not authorized by those bounded migrations. Refusal translations remain deferred; preserve the English-source fallback. The six formatter-core gaps retain their individual dispositions. The broader 37-category Tavern matrix and in-game visual sign-off remain outstanding.

## 7. Related records

- docs/formatter-package-3-inventory.md — line-level 325-operation inventory and current package status.
- docs/formatter-analytical-closure.md — owner-review synthesis of all Package 3 audits, residual dispositions, shared invariants, test evidence and remaining decisions.
- docs/utf8-migration-audit.md — consolidated UTF-8 migration findings and invariants.
- docs/testing-baseline.md — existing production-linked test coverage and CI evidence.
- docs/formatter-compatibility-audit.md — legacy/modern formatter compatibility gaps.
