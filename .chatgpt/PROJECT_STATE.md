# Project state

**Last updated:** 2026-12-25  
**Repository:** knightofflamingsword-beep/pirates-archlinux  
**Platform:** Linux / Arch Linux only  
**Main baseline used by current formatter migration records:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5  
**Resources submodule:** 9670b872380232611887a65837e1841314b07fe7

## Current objective and phase

Complete the UTF-8 text / formatter migration analysis while preserving legacy behavior and avoiding unrelated gameplay, graphics, global string, save-format or asset changes.

The active focus is **preparing the next UTF-8 implementation stage**. Package 3 source audits and residual dispositions are recorded in [the analytical closeout](../docs/formatter-analytical-closure.md). The six historical formatter-core gaps now have individual dispositions in [the gap-disposition report](../docs/formatter-core-six-gap-disposition.md): per-consumer buffer publication and correct literal-API selection are mandatory; broader parity/hook/legacy-characterization suites are deferred to the relevant language-expansion or legacy-retirement gates. Russian refusal translations are outside this migration; no rows are added and the current English fallback remains unchanged. The code-implementation gate remains closed until the owner explicitly accepts the consolidated analysis and authorizes implementation.

## Active documentation PR

PR #134: [formatter migration documentation and audit workspace](https://github.com/knightofflamingsword-beep/pirates-archlinux/pull/134).

- Branch: docs/formatter-migration-status-131-133.
- The PR is the single active documentation PR for this workstream.
- Verify the live head SHA before each update; do not hardcode an old head as current.
- Do not merge without the owner's direction.

## Formatter Package 3 status

Historical inventory: 325 raw formatter operations across seven src/town/ files. PRs #131 and #133 migrated 55 operations; 270 raw inventory operations remain. This is not a claim that all 270 must be migrated.

| Area | Raw operations | Analysis status | Implementation status |
|---|---:|---|---|
| 3A — TradeScreen + Shipwright labels/prompts | 35 | Completed | Merged, PR #133 |
| 3B — TownMenu::VisitTown | 20 | Completed | Merged, PR #131 |
| 3C — TownLeaders | 58 | Accepted | Not implemented |
| 3C — TownGossip | 10 | Accepted | Not implemented |
| 3D — Tavern | 84 | Accepted read-only audit; B1 resolved for unmodified stock-game path; edited/modded record contract unknown | Not implemented |
| 3E — Governor | 83 | Accepted read-only audit; shared B1 resolved for stock-game reachability; side-effecting helper ownership still constrains implementation | Not implemented |
| 3F — VisitMerchant + DivideLoot + prize-ship panel | 33 | Accepted read-only audit | Not implemented |
| Separately scoped residuals | 2 | Read-only UTF-8 candidate dispositions accepted; not implemented | — |

Package 3C analytical scope is closed for TownLeaders and TownGossip (68 operations total), but the overall Package 3 gate remains open.

**Consolidated Package 3 analysis:** [docs/formatter-analytical-closure.md](../docs/formatter-analytical-closure.md) reconciles the full 325-operation inventory, the 55 merged operations and all 270 remaining analytical dispositions. It records shared migration invariants, test evidence/limits, and the remaining owner decisions. It is a read-only closeout; no implementation or new tests are authorized by it.

### Accepted Tavern Package 3D findings

See [full accepted audit](../docs/formatter-package-3d-tavern-audit.md) and [compact digest](audits/formatter-package-3d-tavern.md).

- 84 direct operations: 55 `SetText`, 29 `AppendText`.
- Dialogue/helper chains, argument sources, token kinds, buffer boundaries, side effects and proposed production-linked test matrix are documented.
- B1 is resolved for stock gameplay: the invasion producer creates `Mission` records in `g_missions`; the original-image scan note reports no active `g_deliveryMissions.type/targetCity` writes in the examined compiles. External edited/modded records remain unknown. See [provenance follow-up](../docs/deliverymission-provenance-audit.md).
- The audit is accepted as read-only analysis; no implementation assignment or test execution is claimed. The overall project analysis gate remains open.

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
- All 58 are candidates; no four-call deferred split.
- Accepted analytically; no implementation started.

### Accepted Package 3C cross-cutting dependency audit

See [accepted cross-cutting record](audits/formatter-package-3c-cross-cutting.md), baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.

- Nine refusal literals are mapped across TownLeaders, TownMenu::VisitMerchant, Shipwright and Tavern. The Spanish heretic fallback is a separate literal path.
- Token producer/consumer contracts, formatter fallback behavior, WordWrap and MessageBox boundaries, and proposed L1–L7 / M1–M5 / W1 scenarios are recorded.
- This is a cross-cutting dependency/test map, not a new operation inventory. The accepted TownLeaders (58) and TownGossip (10) audits remain closed and unimplemented.
- The producer-specific `@TOP10` checks are resolved: TownGossip, TownMenu::VisitTown and Tavern independently constrain rival-pirate indices to `[1, TOP_PIRATE_COUNT)` (1..9); see [the focused source audit](../docs/formatter-package-3c-top10-bounds-audit.md). The `@UPGRADE` / `@UPGRADED` semantic alignment is also confirmed for indices `[0,8)`: enum bit positions match both Russian lists. The review additionally found `VillainQuests.cpp` as an `@UPGRADE` consumer and confirmed that reciprocal `Link` metadata is not enforced by `LoadTokens()`; see [the focused alignment report](../docs/formatter-package-3c-upgrade-token-alignment-audit.md). The TownLeaders scene-helper linkage decision is resolved: the formatter target should use narrow TownScene / PirateCaptainEncounter stubs and a non-null fake captain SceneModel for L4/L5; see [the focused harness audit](../docs/formatter-package-3c-scene-helper-harness-audit.md). The Shipwright refusal harness design is now specified: a separate target compiles `Shipwright.cpp` with Headless=false, but tests an extracted production refusal helper through a test-only wrapper rather than constructing the full Shipwright scene; see [the focused harness audit](../docs/formatter-package-3c-shipwright-refusal-harness-audit.md). The helper extraction and target are not implemented or built. Russian refusal translations are deferred outside this UTF-8 migration; the English-source fallback remains unchanged.
- No scenario is claimed as an executed test. Overall Package 3 analysis remains open; no implementation is authorized.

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
7. Explicitly accept the consolidated analysis and authorize implementation before any source/test work starts.

No current audit acceptance independently authorizes implementation.
