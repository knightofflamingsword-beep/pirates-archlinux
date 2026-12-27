# Next steps

**Current phase: Package 3D Tavern and Governor C05/C06 are merged.** Main is `${base}`; 212/325 Package 3 operations are migrated and 113 remain (Governor 78, Package 3F 33, residuals 2). Final CI #844/#846/#849 passed 110/110, 116/116 and 122/122 native CTest tests respectively, including Linux/Arch and package builds. Tavern's 37-category audit matrix and in-game visual/gameplay parity remain partial.

Before starting a task, read PROJECT_STATE.md and audits/INDEX.md. Revalidate the current source baseline and relevant PR head. Package 3C is merged in PR #135; reuse its `TownUtf8Chain` contract and do not reopen it without a concrete source discrepancy.

## 0. Formatter Package 3C — complete, merged in PR #135

The 68-operation TownLeaders + TownGossip migration is complete in upstream PR #135. The PR contains the production changes, `formatter_package_3c_check`, static catalogue/source-scope contracts and related documentation. Both current-head CI jobs were green before the PR was merged.

Package 3C no longer has a pending implementation gate. Preserve its merged source/tests as the dependency for Package 3D.


## 1. Package 3D — Tavern (84 original operations): complete and merged in PR #136

The read-only audit and follow-up are recorded in [the full Tavern report](../docs/formatter-package-3d-tavern-audit.md), [the provenance supplement](../docs/deliverymission-provenance-audit.md) and [digest](audits/formatter-package-3d-tavern.md). B1 is closed for unmodified stock gameplay: invasion creates a `Mission`, not a `DeliveryMission`. Do not fabricate a vanilla fixture or repeat the accepted 84-call inventory. External edited/modded records remain outside the established field contract.

Merged upstream PR #136 at `a6b592a3cb53844fd5ad6ebd97779789758912b2`.
- 84/84 original formatter operations migrated: 55 `SetText` + 29 `AppendText`; no direct legacy formatter calls remain in `VisitTavern`.
- Two additional raw newline appends use `AppendRawLiteral` (typed staging in Modern; raw `strcat` in Matching). All 17 `WordWrap` and seven `WordWrapToThreeLines` sites publish atomically.
- `DescribeLogEvent`, `DescribeNearbyDeliveryMission` and `CreateRaymondoQuest` now write through optional sinks; their gameplay/RNG/state side effects stay in the one-shot producer. Gossip helper short-circuit and owner-buffer semantics remain unchanged.
- Added `TavernUtf8Chain.h`, registered it in `pirates.vcxproj`, and registered `game.formatter_package_3d.source_contract`. The real `Tavern.cpp` is part of the Linux game build.
- The production-linked target compiles and executes real `Tavern.cpp`, TextFormatter, WordWrap, EventLog/Missions, the UTF-8 name store and real RU resources through narrow headless seams. Thirty-six focused scenarios cover chain/producers, stock-reachable delivery types, intro and city remarks, gossip fallback, A–Z criminal initials, 12 villain travel combinations, daughter/prison and captain outcomes, traveler map/item/news/family paths, all barmaid rumor categories and recruit bands.
- CI #777 is historical evidence for the earlier 14-scenario snapshot only. CI #824/#828 exposed three CTest fixture expectation failures; later fixtures were corrected. CI #835/#836 exposed stale source-contract expectations after wrapper consolidation and rumour-loop cleanup; those were corrected. CI #837 on `f09cc87` passed Python/tool, localization and catalogue validation but Linux compilation failed because an extra brace closed the rumour `do` body before `PublishAndReset`; CTest and package build were skipped. CI #838 on the first squashed head then failed the new source-contract regex (it over-escaped the backslash in `\\0`); brace-depth validation itself passed. The assertion is corrected to compare the exact compact do/publish/while sequence. CI #839 on `8effa20` passed Python/tool, localization, Russian catalogue and Linux/Arch build but native CTest finished 106/109; gossip-helper, family-news mission creation and docked Top Pirate phrase expectations failed, so package build was skipped. Those fixture/expectation failures were fixed in the amended squash. CI #840 on `f73e508` and CI #841 on `2ba385d` passed Python/tool, localization, Russian catalogue and Linux/Arch build but CTest remained 108/109, with only `traveler_family_offer_accept` failing. Its source literal `'\\x01'` has one backslash and is valid C++; the aggregate assertion did not reveal whether the price, byte 0x01 or `Tell me more` was missing. The test now reports each condition separately and dumps the captured offer with control bytes escaped. Package build was skipped; a fresh complete CI is required. No local build or in-game visual parity check is claimed.
- The wider 37-category audit matrix remains partial. `docs/testing-baseline.md` maps every 3D-01…3D-37 category to current evidence and remaining gaps; do not claim full gameplay/RNG/visual parity. The stock-unreachable edited `DeliveryMission` test is intentionally not fabricated.
- CI #844 passed Python/tool, localization/catalogue, Linux/Arch build, 110/110 native CTest tests and package build. PR #136 is merged. No in-game visual parity or complete 37-category matrix is claimed.


## 2. Package 3E — Governor (83 operations): C05 and C06 merged; 78 operations remain

The full read-only audit and digest are recorded in [the full report](../docs/formatter-package-3e-governor-audit.md) and [digest](audits/formatter-package-3e-governor.md). Do not repeat the O01–O83 inventory or reopen accepted findings without a concrete source discrepancy.

Implementation constraints that must remain visible:
- Shared B1: the MT_NationAttacksTown DeliveryMission case is stock-game-unreachable; preserve it defensively only for nonstandard edited/modded records. The helper's side-effect/replay constraint remains independent.
- B14: retain conditional O75/O76 replacement and unconditional active-mission WordWrap/ShowGovernorBox/route consumer; unknown detailedType can display carried-forward buffer text.
- Keep DescribeNearbyDeliveryMission, CreateMendozaQuest and ReceiveGiftFromDaughter owner chains legacy until one-shot side-effect / pure-text replay boundaries exist.
- C05/O29–O31 is migrated in PR #137 (six production-linked scenarios; CI #846 passed 116/116 native CTest, Linux/Arch build and package build).
- C06/O32–O33 is migrated in PR #138 (five production-linked scenarios plus source contract; CI #849 passed 122/122 native CTest, Linux/Arch build and package build).
- O01–O28 and O34–O83 (78 operations) remain legacy-retained. The bounded C05/C06 merges do not authorize the other Governor chains.
- Acceptance of this audit does not authorize implementation.

## 3. Package 3F — exceptional dialogue chains (33 operations): accepted

The read-only audit is accepted and recorded in [the full report](../docs/formatter-package-3f-exceptional-dialogues-audit.md) and [digest](audits/formatter-package-3f-exceptional-dialogues.md). Do not repeat the 33-operation audit without a concrete discrepancy. It is not implemented and does not authorize implementation.

Two separately scoped residual operations remain in the raw inventory:
- TradeScreen "Your fleet is full" (1): read-only audit complete; accepted as a UTF-8 migration candidate using the existing literal helper. The HUD test belongs in the existing Headless Package 3A target. See [the focused report](../docs/formatter-package-3-trade-fleet-full-audit.md). No implementation has started.
- Shipwright refusal (1): read-only audit accepts a UTF-8 literal candidate with a legacy guard for `g_bTalkLikeAPirateDay`; see [the focused report](../docs/formatter-package-3-shipwright-refusal-audit.md). The separate Headless=false helper-test design is documented, but no helper, target or test is implemented.

Both residuals now have technical candidate dispositions, not implementation authorization. Russian translations for the shared refusal literals are deferred outside the UTF-8 migration; the current English-source fallback remains unchanged. They can be reviewed as a separate localization task after the technical migration.

## 4. UTF-8 migration preparation and implementation gate

The original 325-operation inventory is reconciled. PRs #131/#133 merged 55, PR #135 merged 68, PR #136 merged 84, PR #137 merged 3, and PR #138 merged 2; 212 are migrated and 113 remain unmigrated (Governor 78, Package 3F 33, residuals 2).

The six historical formatter-core gaps now have individual dispositions in [docs/formatter-core-six-gap-disposition.md](../docs/formatter-core-six-gap-disposition.md):
- Require complete UTF-8 buffer publication, SetText/AppendText semantics, wrapping order and atomic whole-chain fallback in each migrated consumer's production-linked tests.
- Use FormatUtf8Literal only for pure-ASCII source literals without @; use FormatUtf8(source, {}, output) for non-ASCII source text.
- Keep English/non-Russian paths on the legacy formatter until hook and language-table behavior are explicitly addressed.
- Defer reusable global parity, broad hook/legacy-quirk characterization and the CP1251 0x98 negative list fixture until their relevant expansion/retirement/input-domain gates.

Russian translations for the nine shared refusal literals are not part of the UTF-8 migration. Do not add catalogue rows in these formatter tasks; preserve the current English-source fallback. Translation can be reviewed separately after the technical migration.

Package 3D has a static source-scope contract plus 36 production-linked native CTest scenarios; final CI #844 passed. Governor C05 has six runtime scenarios and C06 has five runtime scenarios plus a source contract; CI #846/#849 passed. The 37-category Tavern audit matrix is not fully covered; see `docs/testing-baseline.md` for exact uncovered areas. The remaining 78 Governor operations, Package 3F and the two residual groups remain unimplemented and require separate authorization.

**Implementation guardrail:** Package 3A–3D and Governor C05/C06 are merged. The remaining 78 Governor operations, Package 3F and the two residuals are separate scopes; do not infer authorization from the completed C05/C06 work. Preserve the established Russian-only UTF-8 gates, non-Russian legacy behavior, side-effect ownership and English refusal fallback.
