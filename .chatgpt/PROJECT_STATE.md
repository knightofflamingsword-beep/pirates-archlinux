# Project state

**Last updated:** 2026-12-27  
**Repository:** knightofflamingsword-beep/pirates-archlinux  
**Primary runtime and CI platform:** Linux / Arch Linux; preserve the cl 13.10 / x86 matching-oracle compile path  
**Current upstream main after merged PR #138:** deac8b149560a2ccb413d6aa9f96a85921897cdf; Package 3D/Governor audit baseline: e5c2cc66c9fa67a8c6df719efb137b207a1d45a5  
**Resources submodule:** 9670b872380232611887a65837e1841314b07fe7

## Current objective and phase

Maintain the merged Formatter Package 3 consumer migrations and their evidence, preserving legacy behavior and keeping the remaining packages task-scoped; do not expand into unrelated gameplay, graphics, global string, save-format or asset changes.

Merged formatter consumer status on `main` (`${base}`): PR #136 completed the 84-operation Tavern migration (55 `SetText`, 29 `AppendText`); PR #137 completed Governor C05/O29–O31 (3); PR #138 completed Governor C06/O32–O33 (2). Tavern's 36 production-linked scenarios plus source contract are covered by CI #844 (110/110 native tests); C05's six scenarios by CI #846 (116/116); C06's five scenarios plus source contract by CI #849 (122/122). All three workflows passed Python/tool, localization/catalogue, Linux/Arch build, native CTest and package build. Package 3 totals 212/325 migrated and 113 remaining (Governor 78, Package 3F 33, separate residuals 2). Tavern's wider 37-category matrix remains partial; no exhaustive RNG/gameplay snapshot or in-game visual parity is claimed. The six formatter-core gaps retain their recorded dispositions. Russian refusal translations remain outside this migration; no catalogue rows are added and English-source fallback remains unchanged.

## PR and branch workflow

PRs #135, #136, #137 and #138 are merged. PR #136 merge commit is `a6b592a3cb53844fd5ad6ebd97779789758912b2`; #137 is `4c3905f906b0c73ca490ceb630c9eb8de5a5d5aa`; #138 is current main `${base}`. Their final CI runs #844/#846/#849 are green with 110/110, 116/116 and 122/122 native CTest results respectively, plus Linux/Arch and package build. The next implementation scope must be explicitly authorized; no remaining Package 3 group is automatically approved.

## Formatter Package 3 status

Historical inventory: 325 raw formatter operations across seven src/town/ files. PRs #131/#133 migrated 55, #135 migrated 68, #136 migrated 84, #137 migrated 3 and #138 migrated 2. Current status is 212 migrated and 113 remaining; this is an inventory count, not authorization to migrate every remaining operation.

| Area | Raw operations | Analysis status | Implementation status |
|---|---:|---|---|
| 3A — TradeScreen + Shipwright labels/prompts | 35 | Completed | Merged, PR #133 |
| 3B — TownMenu::VisitTown | 20 | Completed | Merged, PR #131 |
| 3C — TownLeaders | 58 | Accepted | Complete, merged in upstream PR #135 |
| 3C — TownGossip | 10 | Accepted | Complete, merged in upstream PR #135 |
| 3D — Tavern | 84 | Accepted read-only audit; B1 resolved for unmodified stock-game path; edited/modded record contract unknown | 84 migrated in PR #136; 36 production-linked scenarios + source contract; CI #844 passed 110/110 CTest, Linux/Arch and package build; broader 37-category matrix partial |
| 3E — Governor | 83 | Accepted read-only audit; shared B1 resolved for stock-game reachability; side-effecting helper ownership still constrains remaining chains | C05/O29–O31 and C06/O32–O33 (5) migrated in PRs #137/#138; 78 remain legacy |
| 3F — VisitMerchant + DivideLoot + prize-ship panel | 33 | Accepted read-only audit | Not implemented |
| Separately scoped residuals | 2 | Read-only UTF-8 candidate dispositions accepted; not implemented | — |

Package 3C (68) is complete in PR #135. Package 3D migrated all 84 original Tavern operations in PR #136; its CMake target registers 36 production-linked scenarios plus a static source contract. The final CI #844 passed 110/110 native tests, Linux/Arch build and package build. Package 3E has migrated C05/O29–O31 (3) in PR #137 and C06/O32–O33 (2) in PR #138; C05 has six runtime scenarios and C06 has five runtime scenarios plus its source contract. CI #846 passed 116/116 and CI #849 passed 122/122; both completed Linux/Arch and package builds. The earlier #837–#842 failures remain historical debugging evidence only. The wider 37-category Tavern matrix remains partial and is tracked in the testing baseline.

**Consolidated Package 3 analysis:** [docs/formatter-analytical-closure.md](../docs/formatter-analytical-closure.md) remains an immutable read-only closeout at its original source baseline. Its pre-#136–#138 count of 118 remaining operations is historical; current count is 113 remaining (Governor 78, Package 3F 33, residuals 2).

### Accepted Tavern Package 3D findings

See [full accepted audit](../docs/formatter-package-3d-tavern-audit.md) and [compact digest](audits/formatter-package-3d-tavern.md).

- 84 direct operations: 55 `SetText`, 29 `AppendText`.
- Dialogue/helper chains, argument sources, token kinds, buffer boundaries, side effects and proposed production-linked test matrix are documented.
- B1 is resolved for stock gameplay: the invasion producer creates `Mission` records in `g_missions`; the original-image scan note reports no active `g_deliveryMissions.type/targetCity` writes in the examined compiles. External edited/modded records remain unknown. See [provenance follow-up](../docs/deliverymission-provenance-audit.md).
- The 84/84 source migration and 35-scenario harness are implemented on `feat/formatter-package3d-tavern`; final Linux/CTest/package validation remains pending after the CI #837 brace fix. EventLog, delivery and Raymondo helpers use sink overloads; event/mission/ship/quest/RNG side effects remain outside formatter fallback callbacks.
- `TavernUtf8Chain` stages typed UTF-8 output, preserves strict argument domains and authoritative player/city/fleet UTF-8 names, and publishes at original wrap/UI boundaries. The real `Tavern.cpp` and its producer dependencies are compiled and exercised in the Linux native integration target, using real formatter and RU resources with narrow headless seams.
- Historical validation: 14 Package 3D scenarios passed in CI #777 as part of 88/88 native tests on that earlier snapshot. This does not validate the current 35-scenario target. The accepted 37-category matrix remains partial; uncovered categories and the absence of visual sign-off are recorded in `docs/testing-baseline.md`.

### Accepted Governor Package 3E findings

See [full accepted audit](../docs/formatter-package-3e-governor-audit.md) and [compact digest](audits/formatter-package-3e-governor.md).

- 83 direct operations: 45 SetText + 38 AppendText. O01–O83 and corrected C01–C13 boundaries are documented.
- C12/C13 are new peace/ultimatum mission chains with common O81/O82; O75/O76 are existing-mission text branches.
- Pleased-event told, exact event-loop bounds, helper ownership, typed token arguments, gameplay invariants and proposed G3E-01–G3E-35 matrix are recorded.
- The shared `MT_NationAttacksTown` case has no stock `DeliveryMission` producer; retain its existing behavior only as defensive handling for nonstandard edited/modded states. The shared helper remains side-effecting for other types.
- B14 records conditional O75/O76 overwrites and unconditional active-mission consumer; previous g_strBuffer content can carry forward and be displayed for another detailedType.
- Side-effecting helpers must not be re-run for formatting fallback. Keep their complete owner chains legacy pending cached pure replay results.
- No runtime tests/build/game run were executed; acceptance is analytical only.

### Accepted Package 3F findings

See [full accepted audit](../docs/formatter-package-3f-exceptional-dialogues-audit.md) and [compact digest](audits/formatter-package-3f-exceptional-dialogues.md).

- 33 operations: VisitMerchant (3), DivideLoot (20), TradeScreen prize-ship panel (10); accepted read-only, not implemented.
- VisitMerchant refusal selection, six static refusal literals, general player-allegiance fallback and distinct window geometry are documented.
- DivideLoot share formulas, fragment-level message chains, morale fix, aging/career choice semantics and repeated RNG condition are documented. Fallback must not replay gameplay side effects or RNG.
- Prize-ship panel's fleetSize - 1 contract is supported by the normal-play fleet prefix invariant. Initialization, capture, compaction/removal, MakeFlagship and NPC slot separation were traced. Save loading does not normalize malformed slot layouts.
- Manual hash/catalogue findings are explicitly distinguished from runtime lookup. Proposed tests remain unexecuted.
- Two separately scoped residual operations remain in the raw inventory. TradeScreen `Your fleet is full` (1) is now analytically accepted as a UTF-8 migration candidate using the existing `TryPackage3ASetLiteral()` path; the test belongs in the existing Headless Package 3A target with a small HUD-draw capture. Its missing-Russian-row / Talk-Like-a-Pirate-Day fallback caveat is documented. See [the focused audit](../docs/formatter-package-3-trade-fleet-full-audit.md). The Shipwright refusal (1) is now also accepted as a UTF-8 literal candidate, with a legacy guard for `g_bTalkLikeAPirateDay`; its dedicated Headless=false refusal-helper harness is designed but not implemented. Refusal translations are deferred outside the UTF-8 migration; the current English-source fallback remains unchanged. Overall implementation still requires explicit owner acceptance and authorization.

### Accepted TownGossip findings

See [full accepted audit](../docs/formatter-package-3c-towngossip-audit.md).

- 10 raw operations in two helpers; 87 applicable catalogue keys.
- 86 translations preserve source placeholder order; exactly one benign reorder is 306D04D1.
- D17701D0 is an order-preserving branch-B control. FEMALE CITYNAME index 1 is starting/observed city; MALE CITYNAME index 2 is destination.
- FormatUtf8 resolves placeholders by index. Runtime resolver behavior and static catalogue-contract validation are separate.
- Proposed native test target and caller-harness limitations are documented; tests are not implemented.

### Accepted TownLeaders findings

See [session-derived audit record](audits/formatter-package-3c-townleaders.md).

- 58 operations, groups TL-A 17 / TL-B 21 / TL-C 20.
- Four literal-only calls at lines 173, 175, 322 and 452 are included via FormatUtf8Literal.
- All 58 operations are migrated; no four-call deferred split. The chain adapter stages complete outputs and retains one complete legacy replay callback per original operation.
- Production-linked L1–L7 tests compile the real TU; scene helper stubs and the required non-null fake captain model are in place. CI validation remains pending.

### Accepted Package 3C cross-cutting dependency audit

See [accepted cross-cutting record](audits/formatter-package-3c-cross-cutting.md), baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.

- Nine refusal literals are mapped across TownLeaders, TownMenu::VisitMerchant, Shipwright and Tavern. The Spanish heretic fallback is a separate literal path.
- Token producer/consumer contracts, formatter fallback behavior, WordWrap and MessageBox boundaries, and proposed L1–L7 / M1–M5 / W1 scenarios are recorded.
- This is a cross-cutting dependency/test map, not a new operation inventory. Its L1–L7 matrix is represented by production-linked native test cases merged in PR #135; both PR-level CI jobs were green before merge.
- The producer-specific `@TOP10` checks are resolved: TownGossip, TownMenu::VisitTown and Tavern independently constrain rival-pirate indices to `[1, TOP_PIRATE_COUNT)` (1..9); see [the focused source audit](../docs/formatter-package-3c-top10-bounds-audit.md). The `@UPGRADE` / `@UPGRADED` semantic alignment is also confirmed for indices `[0,8)`: enum bit positions match both Russian lists. The review additionally found `VillainQuests.cpp` as an `@UPGRADE` consumer and confirmed that reciprocal `Link` metadata is not enforced by `LoadTokens()`; see [the focused alignment report](../docs/formatter-package-3c-upgrade-token-alignment-audit.md). The TownLeaders scene-helper linkage decision is resolved: the formatter target should use narrow TownScene / PirateCaptainEncounter stubs and a non-null fake captain SceneModel for L4/L5; see [the focused harness audit](../docs/formatter-package-3c-scene-helper-harness-audit.md). The Shipwright refusal harness design is now specified: a separate target compiles `Shipwright.cpp` with Headless=false, but tests an extracted production refusal helper through a test-only wrapper rather than constructing the full Shipwright scene; see [the focused harness audit](../docs/formatter-package-3c-shipwright-refusal-harness-audit.md). The helper extraction and target are not implemented or built. Russian refusal translations are deferred outside this UTF-8 migration; the English-source fallback remains unchanged.
- Package 3C test scenarios are implemented and merged in PR #135. Package 3D has 35 production-linked scenarios plus a static source contract; its 37-category audit matrix remains only partially covered. Package 3D implementation is explicitly authorized, but no other package implementation is authorized.

## Central audit corpus

Start with [audits/INDEX.md](audits/INDEX.md). The register links to all detailed canonical reports under docs/, including:
- UTF-8 migration, String/WideString, localization catalogues and text-file import;
- UTF-8 core API and StringTable lookup;
- fonts, rendering and input;
- name lifecycle, save serialization and P64X;
- formatter compatibility and Packages 1–3;
- ship-content domain, architecture and engine reconstruction;
- testing baseline and provisional roadmap.

Historical sections in large reports must not be treated as current without their revalidation addenda. Use the recorded baseline and status for every claim.

## Project-wide exit gate

Before implementation:
1. Package 3D B1 is closed for stock-game reachability by [the provenance follow-up](../docs/deliverymission-provenance-audit.md). No authentic vanilla record is known; do not fabricate one. Only reopen if support for externally edited/modded records is explicitly required.

2. Preserve the accepted Package 3E implementation constraints: B14's conditional-overwrite/unconditional-consumer behavior must be retained; side-effecting helper owner chains remain legacy until pure replay boundaries exist. The shared B1 producer question is resolved for stock gameplay; no field contract is established for external edited/modded records.
3. Both separately scoped residual operations now have accepted read-only UTF-8 candidate dispositions: TradeScreen `Your fleet is full` via the existing literal helper, and Shipwright's dynamic PirateHunter/CaptainGrudge refusal via a Russian literal path guarded for pirate-day legacy behavior. Their tests/implementation remain unbuilt. Refusal translations are deferred outside UTF-8 migration; current English fallback remains. Package 3F's 33 operations are already accepted analytically.
4. The Package 3 inventory, shared helper ownership, buffer contracts, dynamic producers, language gates and cross-package dependencies are reconciled in [the consolidated closeout](../docs/formatter-analytical-closure.md).
5. Use the six-gap dispositions in `docs/formatter-core-six-gap-disposition.md`; per-consumer buffer publication/fallback and API selection are required, while global parity/hook/legacy-characterization work is deferred to its explicit gates.
6. Russian translations for the nine shared refusal literals are outside this UTF-8 migration; no catalogue rows are added and the current English fallback remains.
7. Implementation authorization is task-scoped: Package 3C is complete and merged in PR #135; Package 3D is explicitly authorized and in progress on `feat/formatter-package3d-tavern`. This does not authorize Package 3E/3F or separate residuals. Keep the Package 3D PR unmerged until a formal review is recorded and the latest-head Python/tool, localization/catalogue, Linux/Arch build, CTest and package checks are green. `CLAUDE.md` retains the matching-oracle description; `STYLE.md` explicitly requires C++03 compatibility outside `PIRATES_MODERN`.

No audit acceptance independently authorizes work outside the explicit Package 3D task.
