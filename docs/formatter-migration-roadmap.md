# Formatter migration roadmap — plan after analytical closure

**Status:** Formatter Package 3 has **217/325 operations migrated** on upstream `main` (66.8%). PRs #140 and #141 migrated the two separately scoped residual operations; PR #143 migrated the VisitMerchant selected-refusal formatter operation (six literal alternatives); PR #144 migrated Governor C07/O42–O43 (two operations). CI #853, #871, #867 and #875 all completed successfully. The Tavern 37-category audit matrix and full visual/gameplay parity remain partial.  
**Audit baseline:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5  
**Current upstream main:** `744e9ca94f635c14fc4fd90c72142128f8622114`  
**Resources submodule:** 9670b872380232611887a65837e1841314b07fe7  
**Platform:** Linux/Arch only.  
**Remaining Package 3 inventory:** 108 operations (Governor 76, Package 3F 32; no separate residuals remain).

## 1. Current inventory and status

Package 3 starts from the historical inventory of **325 raw formatter operations** across seven source files. PRs #131 and #133 have migrated 55 operations:

| Area | Raw operations | Current status |
|---|---:|---|
| Package 3A — TradeScreen + Shipwright labels/prompts | 35 | Complete, PR #133 |
| Package 3B — TownMenu::VisitTown | 20 | Complete, PR #131 |
| Package 3C — TownLeaders | 58 | Accepted | Complete, merged in PR #135 |
| Package 3C — TownGossip | 10 | Accepted | Complete, merged in PR #135 |
| Package 3D — Tavern | 84 | Accepted | 84/84 migrated in merged PR #136; 36 production-linked CTest scenarios + static source contract; CI #844 passed 110/110 native CTest, Linux/Arch build and package build; broader 37-category matrix remains partial |
| Package 3E — Governor | 83 | Accepted read-only audit; implementation remains task-scoped | C05/O29–O31, C06/O32–O33 and C07/O42–O43 migrated in merged PRs #137/#138/#144 (7 total); 76 operations remain legacy |
| Package 3F — VisitMerchant + DivideLoot + prize-ship panel | 33 | Read-only audit accepted | One VisitMerchant formatter operation (six selected refusal literals) migrated in PR #143; 32 remain: VisitMerchant 2, DivideLoot 20, prize-ship panel 10 |
| **Separately scoped residuals** | **2** | Both read-only dispositions accepted as UTF-8 candidates | Both migrated in PRs #140 and #141; focused production-linked tests and CI passed |

The current remaining raw count after PRs #131/#133, #135–#138, #140, #141, #143 and #144 is **108** (325 − 55 − 68 − 84 − 7 − 1 − 2). This is an inventory count, not blanket authorization to migrate every remaining operation.

Package 3F's accepted read-only audit covers 33 operations: TownMenu::VisitMerchant (3), TownMenu::DivideLoot (20), and the TradeScreen prize-ship panel (10). PR #143 migrated the single selected-refusal formatter operation in VisitMerchant, which covers six literal refusal alternatives; two VisitMerchant operations, all 20 DivideLoot operations, and all 10 prize-panel operations remain. See [the full Package 3F audit](formatter-package-3f-exceptional-dialogues-audit.md).
The two separately scoped residual operations are now migrated:
- TradeScreen "Your fleet is full" message: 1 — PR #140 uses the existing literal helper and preserves the legacy Pirate-Day path; [focused consumer audit](formatter-package-3-trade-fleet-full-audit.md).
- Shipwright PirateHunter/CaptainGrudge refusal: 1 — PR #141 uses the UTF-8 literal path for Russian and retains the non-Russian/Pirate-Day legacy path; [focused consumer audit](formatter-package-3-shipwright-refusal-audit.md).

PR #141 implements the separate non-Headless Shipwright helper harness and its source contract. Its tests exercise the production refusal helper and guard, not the complete interactive Run loop or rendered visual parity. Russian translations for the nine shared refusal literals remain deferred outside the UTF-8 migration; preserve the current English-source fallback.

## 2. Read-only analytical closure and owner review

The Package 3 read-only analysis remains reconciled in [docs/formatter-analytical-closure.md](formatter-analytical-closure.md). Its immutable audit baseline is historical; the current implementation ledger is 217 migrated and 108 remaining after PRs #131/#133, #135–#138, #140, #141, #143 and #144. The closeout continues to record shared migration invariants, test designs and evidence limits.

Accepted analytical inputs include:
- **Package 3C — TownLeaders (58) and TownGossip (10):** implementation complete and merged in PR #135; required Linux CI checks were green at merge. The `@TOP10` producer bounds, upgrade-list alignment and test scene boundaries are documented.
- **Package 3D — Tavern (84):** all 84 original operations (55 `SetText`, 29 `AppendText`) are migrated through typed staging on `feat/formatter-package3d-tavern`. EventLog, delivery and Raymondo helpers accept optional text sinks; gameplay/state/RNG work remains in the one-shot producers, while only formatting participates in fallback. Raw newline appends and the English event suffix use `AppendRawLiteral`, preserving raw-`strcat` behavior and formatter-hook semantics. The production-linked target compiles the real `Tavern.cpp`, real formatter/resources and narrow headless UI seams; 36 production-linked Package 3D CTest scenarios plus a static source contract are registered. CI #777 only validated the earlier 14-scenario snapshot; see PR #136 for current-head CI.
- **Package 3E — Governor (83):** C05/O29–O31, C06/O32–O33 and C07/O42–O43 are implemented in merged PRs #137, #138 and #144 (7 operations total). C07 adds six production-linked scenarios plus a source contract; CI #875 passed. The other 76 operations remain unimplemented; B14 buffer carry-forward and side-effecting helper ownership remain binding constraints.
- **Package 3F — VisitMerchant (3), DivideLoot (20), prize panel (10):** the audit remains accepted. PR #143 migrated one VisitMerchant operation covering six selected refusal literals; two VisitMerchant operations, all 20 DivideLoot operations and all 10 prize-panel operations remain.
- **Separate residuals (2):** TradeScreen fleet-full and Shipwright PirateHunter/CaptainGrudge refusal are implemented by PRs #140/#141. CI #853/#871 passed; the Shipwright test exercises the production helper/non-Headless guard but not the full interactive Run loop.

Do not repeat these accepted audits without a concrete source discrepancy. Preserve the distinction between static source evidence, upstream reverse-engineering notes, existing CI records and unexecuted test proposals.

### Remaining owner-review and implementation evidence

1. **Refusal translations are deferred.** They are not part of the UTF-8 migration. Do not add Russian rows for the nine shared refusal literals in these formatter PRs; preserve the current English-source fallback unchanged. A later localization task may revisit wording and coverage.
2. **The six formatter-core questions have dispositions.** See [the canonical gap-disposition report](formatter-core-six-gap-disposition.md). A generic legacy/new parity suite and broad hook/legacy-quirk characterization are deferred until language expansion or legacy retirement. Buffer publication is a mandatory test requirement for every migrated consumer. FormatUtf8Literal is restricted to ASCII/no-@ sources; use FormatUtf8(source, {}, output) for non-ASCII source text. A negative invalid-CP1251 list fixture is defensive hardening, not a blocker for the currently checked-in clean text.ini.
3. **Package test evidence is focused, not exhaustive.** Package 3D has 36 production-linked Tavern runtime scenarios plus a static source-scope contract; its accepted 37-category matrix remains only partially covered. Package 3E has production-linked C05/C06/C07 coverage; C07's six scenarios and source contract passed CI #875. Package 3F has production-linked helper coverage for the selected VisitMerchant refusal operation, but the full VisitMerchant scene, DivideLoot and prize-ship panel remain unimplemented. PRs #140/#141 also added their focused residual test harnesses. Gameplay-state snapshots, broad RNG parity and in-game visual sign-off remain outstanding and must not be described as tested.

The analytical material remains reconciled. The merged implementation now covers Package 3A–3D, Governor C05/C06/C07, one VisitMerchant refusal operation, and both separately scoped residuals. The remaining 76 Governor operations and 32 Package 3F operations remain task-scoped and are not implicitly authorized by the completed migrations.

## 3. Package status and remaining implementation sequence

The provisional order follows the accepted Package 3 inventory. Once the owner authorizes implementation, adjust sequencing only for a concrete dependency or risk found during implementation review; do not reopen accepted audits without a source discrepancy.

### Stage 3C — TownLeaders + TownGossip (complete, PR #135)

- TownLeaders: 58 operations; all operations migrated through the town-only typed UTF-8 chain adapter.
- TownGossip: 10 operations; all operations migrated with independent typed lookups and preserved helper return/buffer semantics.
- Combined inventory: 68 operations, implemented and merged in PR #135. The production-linked native CTest suite and static catalogue/source-scope contracts passed the required Linux/Arch CI.

Detailed TownGossip audit: [formatter-package-3c-towngossip-audit.md](formatter-package-3c-towngossip-audit.md). The implementation was completed and merged in upstream PR #135 after its Linux CI jobs passed. TownLeaders TL-A / TL-B / TL-C remain internal coverage groupings, not separate PRs. The target compiles the real two production TUs with narrow scene/UI/gameplay seams; TownScene and PirateCaptainEncounter renderers remain outside the test.

### Stage 3D — Tavern (complete, PR #136)

- Inventory: 84 original operations; read-only audit accepted at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.
- Full evidence: [formatter-package-3d-tavern-audit.md](formatter-package-3d-tavern-audit.md).
- B1 is closed for unmodified stock-game reachability; no active `MT_NationAttacksTown` `DeliveryMission` producer is established. External edited/modded record semantics remain unknown; OOB is not confirmed.
- Merged upstream PR #136 at `a6b592a3cb53844fd5ad6ebd97779789758912b2`; final CI #844 passed the complete workflow.
- 84/84 original formatter operations are migrated (55 `SetText`, 29 `AppendText`); no direct legacy formatter calls remain in `VisitTavern`. Two additional raw newline appends use `AppendRawLiteral` (typed staging in Modern, original `strcat` in Matching). All 17 `WordWrap` and seven `WordWrapToThreeLines` sites publish atomically through the adapter.
- `DescribeLogEvent`, `DescribeNearbyDeliveryMission` and `CreateRaymondoQuest` use optional text sinks; only their formatter operations are replayable. Event selection, delivery launch/name/rumour mutations, Raymondo ship/quest creation, RNG and log mutations stay outside fallback callbacks. `CommentAboutDaughterOrUpgradeOrGoods` retains its original one-or-two call short-circuit and independent buffer ownership.
- The Linux production-linked target compiles and executes the real `Tavern.cpp`, `TextFormatter`, `WordWrap`, EventLog/delivery producers and real Russian resources through narrow headless seams. Thirty-six production-linked Package 3D CTest scenarios cover typed names/raw separators, event and delivery chains, delivery-type/side-effect behavior, non-Russian replay, actual scene leave, hostile-haven refusal, the four intro variants, five bartender remarks, captain refusal and barmaid apology. CI #844 passed 110/110 native tests, Linux/Arch build and package build. No visual parity check or full 37-category matrix is claimed.
- Do not invent a stock `DeliveryMission` fixture or infer a modded field contract. The 37-category matrix remains partial; `docs/testing-baseline.md` maps every audit ID to existing evidence and remaining gaps. PR #136 is merged; no complete visual/gameplay parity is claimed.

### Stage 3E — Governor (partial: 7/83 operations migrated)

- Inventory: 83 operations; read-only audit accepted at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.
- Full evidence: [formatter-package-3e-governor-audit.md](formatter-package-3e-governor-audit.md).
- The shared B1 producer question is resolved for stock-game reachability; preserve defensive behavior for nonstandard edited/modded records without inventing a value domain. B14's conditional overwrite/unconditional consumer and buffer carry-forward must be preserved.
- DescribeNearbyDeliveryMission, CreateMendozaQuest and ReceiveGiftFromDaughter owner chains remain legacy until a one-shot action / pure replay boundary exists.
- C05/O29–O31 is merged in PR #137 (six production-linked scenarios; CI #846 passed). C06/O32–O33 is merged in PR #138 (five production-linked scenarios plus source contract; CI #849 passed). C07/O42–O43 is merged in PR #144 (six production-linked scenarios plus source contract; CI #875 passed). The remaining 76 Governor operations are not implemented by those bounded PRs. C08/O53–O58 (six operations, the jewelry request/response chain) remains a discrete next candidate; preserve B14 and the side-effecting helper constraints.

### Stage 3F — Exceptional dialogues (partial: 1/33 operations migrated)

The accepted audit covers 33 operations: VisitMerchant (3), DivideLoot (20), and the TradeScreen prize-ship panel (10). PR #143 migrated one VisitMerchant selected-refusal operation, covering six refusal literals; it did not migrate six separate operations. Two VisitMerchant operations remain: the generic `NATIONALITY` fallback in the Modern and non-Modern branches. Its token argument is `g_player.allegiance`, not the current city's nation. Preserve its distinct message-box geometry (`g_hudWidth / 4`, `g_hudHeight / 12`), scene setup/cleanup order, Spanish heretics condition, and original English source fallback. Do not switch to the generic refusal when selected-refusal UTF-8 formatting fails.

All 20 DivideLoot operations and all 10 prize-ship-panel operations remain. They retain their accepted read-only audit scope; do not batch them into the bounded VisitMerchant task. DivideLoot requires its own arithmetic, choice, age, morale, RNG and side-effect parity matrix.

### Separately scoped residuals (complete in PRs #140 and #141)

The two raw residual operations remain separately accounted for and are now implemented: TradeScreen fleet-full warning in PR #140, and Shipwright's dynamic PirateHunter/CaptainGrudge refusal in PR #141. Their focused audits remain linked above; CI #853 and #871 passed. The Shipwright harness exercises the production helper and non-Headless guard, not the full interactive Run loop. Refusal translations remain deferred; the current English fallback is unchanged.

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

**Implementation authorization is task-scoped.** Package 3A–3D, Governor C05/C06/C07, one VisitMerchant refusal operation, and both separately scoped residuals are merged. The remaining 76 Governor operations and 32 Package 3F operations remain separately scoped. Refusal translations remain deferred; preserve the English-source fallback. The six formatter-core gaps retain their individual dispositions. The broader 37-category Tavern matrix and in-game visual sign-off remain outstanding.

## 7. Related records

- docs/formatter-package-3-inventory.md — line-level 325-operation inventory and current package status.
- docs/formatter-analytical-closure.md — owner-review synthesis of all Package 3 audits, residual dispositions, shared invariants, test evidence and remaining decisions.
- docs/utf8-migration-audit.md — consolidated UTF-8 migration findings and invariants.
- docs/testing-baseline.md — existing production-linked test coverage and CI evidence.
- docs/formatter-compatibility-audit.md — legacy/modern formatter compatibility gaps.
