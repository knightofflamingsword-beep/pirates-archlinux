# Project audit register

**Last reconciled:** 2026-12-29  
**Repository:** knightofflamingsword-beep/pirates-archlinux  
**Current main at latest audit revalidation:** 40bdef0aa5447ada927070a808b34df5954dbf8b  
**Historical source-audit baseline:** ebd8bb9767d6d44934faae91ae3205a4ab5ef91b  
**Resources submodule:** 9670b872380232611887a65837e1841314b07fe7  
**Scope:** Linux / Arch Linux only.

This is the central index of project audits and durable analytical findings. It includes audits completed in earlier project sessions, audits consolidated into larger reports, accepted Package 3 analyses, and work still pending. It is not a replacement for the detailed source reports: the canonical full reports remain under docs/ and are linked below. Conversation-derived findings that did not have a standalone report are recorded here or in a dedicated note under this directory.

## How to read statuses

- **Accepted audit** — the project owner accepted the read-only analysis. This does not authorize implementation.
- **Implemented / merged** — the scoped code change was merged; this does not mean every adjacent audit gap is closed.
- **Historical / superseded baseline** — the report is useful evidence, but its baseline or status must not be treated as current without the linked revalidation.
- **Pending** — the work has not completed analytical review.
- **Proposal** — a design or test plan, not an implemented feature or approved implementation task.

## Quick audit digests

These compact notes are stored in this folder so a resumed session can load durable conclusions without opening every long report first. Each digest links back to its canonical full report.

- [Text representation, UTF-8 and localization](text-and-localization.md)
- [Fonts, rendering and text input](fonts-rendering-input.md)
- [UTF-8 names, save lifecycle and P64X](names-and-persistence.md)
- [Formatter consumer migration packages](formatter-consumers.md)
- [Marooning and prison UTF-8 migration audit](../../docs/maroon-and-prison-utf8-migration-audit.md)
- [VillainQuests UTF-8 migration audit](../../docs/villain-quests-utf8-migration-audit.md)
- [Tests, compatibility and evidence limits](testing-compatibility.md)
- [Disposition of six formatter-core compatibility gaps](../../docs/formatter-core-six-gap-disposition.md)
- [Architecture, content domains and engine research](architecture-content-engine.md)
- [TownLeaders Package 3C accepted audit](formatter-package-3c-townleaders.md)
- [Package 3C cross-cutting dependencies and test plan](formatter-package-3c-cross-cutting.md), with the resolved [`@TOP10` bounds](../../docs/formatter-package-3c-top10-bounds-audit.md), [`@UPGRADE` / `@UPGRADED` alignment](../../docs/formatter-package-3c-upgrade-token-alignment-audit.md), [TownLeaders scene-helper harness](../../docs/formatter-package-3c-scene-helper-harness-audit.md), and [non-Headless Shipwright refusal harness](../../docs/formatter-package-3c-shipwright-refusal-harness-audit.md)
- [Package 3D Tavern accepted audit](formatter-package-3d-tavern.md)
- [DeliveryMission provenance follow-up](../../docs/deliverymission-provenance-audit.md)
- [Package 3E Governor accepted audit](formatter-package-3e-governor.md)
- [Package 3F exceptional dialogue chains accepted audit](formatter-package-3f-exceptional-dialogues.md)
- [Consolidated Package 3 analytical closeout — 325 raw ops, 55 merged, 270 dispositions; owner review pending](../../docs/formatter-analytical-closure.md)

## A. UTF-8 text and localization audit corpus

| Audit / topic | Status | Primary record | Notes |
|---|---|---|---|
| Cross-cutting UTF-8 migration audit | Living consolidated audit | [docs/utf8-migration-audit.md](../../docs/utf8-migration-audit.md) | Main historical and current record. Sections 1–14 preserve earlier investigations; sections 15–20 contain later revalidation and the current migration ledger. Always use §20 for current migration status. |
| String / WideString semantics and usage | Audited; current conclusions consolidated | [docs/string-usage-audit.md](../../docs/string-usage-audit.md), [UTF-8 audit §12 and §16](../../docs/utf8-migration-audit.md) | Byte-counted String, wchar_t/WideString and call-site consequences. Original report baseline: d8ce9db8064ca4d7199d87da8f7e764f2db26c4f, 2026-12-23. Do not globally redefine String or WideString as part of formatter consumer work. |
| UTF-8 text core API | API contract documented | [docs/utf8-text-core-api.md](../../docs/utf8-text-core-api.md) | Utf8Text owns validated UTF-8; indexing is by Unicode scalar; no implicit legacy String conversion; no grapheme segmentation. API documentation is not approval for broad consumer migration. |
| StringTable UTF-8 lookup | API / behavior documented | [docs/stringtable-utf8-lookup.md](../../docs/stringtable-utf8-lookup.md) | Preserves exact validated UTF-8 catalogue bytes in LookupUtf8 alongside the legacy CP1251-oriented API. |
| Text-file encoding and import boundary | Audited and revalidated in consolidated record | [UTF-8 audit §§13 and 16](../../docs/utf8-migration-audit.md) | TextFileStream is a byte reader with encoding/BOM behavior, not a general Unicode decoder. Keep import conversion explicit and test the real boundary. |
| Localization catalogue, tokens and hashing | Audited and revalidated | [UTF-8 audit §§11 and 17](../../docs/utf8-migration-audit.md) | Static/dynamic TSV, text.ini, token expansion, placeholder indices, catalogue hashes, source-less rows and load behavior. |
| Font, glyph and rendering compatibility | Audited; later implementation work must be considered | [docs/unicode-font-audit.md](../../docs/unicode-font-audit.md), [UTF-8 audit §§3, 15](../../docs/utf8-migration-audit.md) | Original font audit baseline: 127238952d6906f9800ae90d0e76251304fdc0f0. Five active legacy font families and Russian glyph demand were inspected. Later .ufnt and font-path changes must be checked against the current source before drawing new conclusions. |
| Text input and name entry | Audited; Linux path relevant, Windows scope excluded | [UTF-8 audit §§4, 15](../../docs/utf8-migration-audit.md) | SDL text-input and active Modern name-entry paths are covered by later current-main revalidation. Windows-only IME/ACP work is not a project requirement: this repository targets Linux/Arch only. |
| UTF-8 name lifecycle and persistence | Audited; production-linked test evidence exists. R3 is source-confirmed but latent; targeted reproduction task prepared, no runtime defect demonstrated yet. | [docs/name-lifecycle-audit.md](../../docs/name-lifecycle-audit.md), [docs/name-lifecycle-production-test-report.md](../../docs/name-lifecycle-production-test-report.md) | Original source audit baseline: f5ee0c5a000a922c2d6a4d9f387b8c30fa2cca3d. PR #114's player-name pipe handling is a later correction. R3 concerns the interval after city-name publication and before save-time reconciliation; validated tables are CP1251-representable, QuickStart is not classified as stale, and a production fix is conditional on reproduction. |
| Save serialization and binary compatibility | Audited; compatibility constraints accepted | [UTF-8 audit §18](../../docs/utf8-migration-audit.md), [docs/p64x-format-proposal.md](../../docs/p64x-format-proposal.md) | Keep the legacy save core and existing P64X chunk envelope stable. The P64X document is a design proposal / compatibility record, not authorization to change the schema. |
| P64X UTF-8 name payload | Implemented and documented; no schema rewrite authorized | [UTF-8 audit §19](../../docs/utf8-migration-audit.md), [P64X proposal](../../docs/p64x-format-proposal.md) | The tag-4 UTF-8 names payload is separately versioned and must retain its validation, publication and legacy fallback contracts. |

## B. Formatter consumer audits and migration packages

| Audit / package | Scope and status | Primary record / evidence |
|---|---|---|
| Formatter compatibility audit | Historical compatibility analysis with a current-status addendum and individual gap dispositions | [docs/formatter-compatibility-audit.md](../../docs/formatter-compatibility-audit.md), [six-gap disposition](../../docs/formatter-core-six-gap-disposition.md). Buffer publication and API selection are per-consumer requirements; broader parity/hook/legacy characterization is deferred to explicit gates. |
| Formatter Package 1 | 159 sites across 9 files; 146 migrated, 13 kept legacy/frozen. Implementation merged in PRs #115 and #119. | [docs/formatter-package-1-inventory.md](../../docs/formatter-package-1-inventory.md). Inventory baseline f5ee0c5a000a922c2d6a4d9f387b8c30fa2cca3d. |
| Formatter Package 2 | 209 active migrations, with three scoped exclusions; implementation merged in PRs #123 and #124. | Status and historical compatibility notes are consolidated in [docs/formatter-compatibility-audit.md](../../docs/formatter-compatibility-audit.md) and [docs/utf8-migration-audit.md](../../docs/utf8-migration-audit.md). Do not reopen completed consumer inventories without a concrete defect or missing dependency. |
| Package 3 master inventory | 325 original formatter operations across seven town files; 200 SetText + 125 AppendText. Governor PRs #178/#180/#182/#183/#184 add O44/O36/O69/O59/O74 after #176: **306 migrated, 19 remain** (Governor 64/83; Package 3F 0; no separate residuals). PR #187 adds a test only; #177/#179 are outside this census. Final scoped CI is recorded in the canonical roadmap and package inventory. | [Inventory](../../docs/formatter-package-3-inventory.md), [consolidated analytical closeout](../../docs/formatter-analytical-closure.md), [roadmap](../../docs/formatter-migration-roadmap.md). Audit baseline e5c2cc66c9fa67a8c6df719efb137b207a1d45a5; original inventory baseline d25baaae555ede05294f90f3c19cca7d2d2b918a. |
| Package 3A — TradeScreen + Shipwright | 35 operations migrated and merged in PR #133. | [docs/formatter-package-3-inventory.md](../../docs/formatter-package-3-inventory.md), [docs/formatter-compatibility-audit.md](../../docs/formatter-compatibility-audit.md). |
| Package 3B — TownMenu::VisitTown | 20 operations migrated and merged in PR #131. Does not include VisitMerchant or DivideLoot. | [docs/formatter-package-3-inventory.md](../../docs/formatter-package-3-inventory.md), [docs/formatter-compatibility-audit.md](../../docs/formatter-compatibility-audit.md). |
| Package 3C — TownLeaders | 58 operations; migrated and merged in upstream PR #135. | [formatter-package-3c-townleaders.md](formatter-package-3c-townleaders.md). Groups: TL-A 17, TL-B 21, TL-C 20. |
| Package 3C — TownGossip | 10 operations across two helpers; migrated and merged in upstream PR #135. | [docs/formatter-package-3c-towngossip-audit.md](../../docs/formatter-package-3c-towngossip-audit.md). Complete caller/buffer/state map and proposed production-linked test boundary. |
| Package 3C — cross-cutting dependencies and test plan | Read-only cross-package map accepted; focused test/harness work partly implemented. | [formatter-package-3c-cross-cutting.md](formatter-package-3c-cross-cutting.md). Both `@TOP10` bounds and `@UPGRADE` / `@UPGRADED` semantic alignment are resolved. The non-Headless Shipwright refusal helper harness was implemented in #141 and validates the production helper/guard, but not the full interactive Run loop. The TownLeaders report records the required TownScene / PirateCaptainEncounter stubs and non-null fake captain model; token alignment maps `VillainQuests.cpp` and records that `Link` metadata is not runtime-enforced. Russian refusal translations remain deferred; current English-source fallback is unchanged. |
| Package 3D — Tavern | 84 original operations; all 84 migrated in merged PR #136; no direct legacy formatter calls remain in `VisitTavern`. EventLog/delivery/Raymondo helper side effects stay outside formatter fallback callbacks. Static source contract and 36 focused production-linked scenarios are registered; final CI #844 passed 110/110 native CTest plus Linux/Arch and package build. The 37-category matrix remains partial. | [Full Tavern audit](../../docs/formatter-package-3d-tavern-audit.md), [DeliveryMission provenance follow-up](../../docs/deliverymission-provenance-audit.md), [compact digest](formatter-package-3d-tavern.md), [roadmap](../../docs/formatter-migration-roadmap.md). External edited/modded records remain outside the established field contract; OOB is not confirmed. |
| Package 3E — Governor | 83 operations; **64 migrated, 19 remain**. Latest additions are O44, O36, O69, O59 and O74 in PRs #178/#180/#182/#183/#184. Next compact candidate: O72/O73. Scene/quest audits below remain separate consumers outside Package 3. | [Full Governor audit](../../docs/formatter-package-3e-governor-audit.md), [roadmap](../../docs/formatter-migration-roadmap.md). |
| Package 3F — VisitMerchant, DivideLoot and prize-ship panel | 33 operations; all 33 migrated and merged (including the two generic VisitMerchant fallbacks, 20 DivideLoot and 10 prize-ship panel operations). No Package 3F operations remain. | [Full Package 3F audit](../../docs/formatter-package-3f-exceptional-dialogues-audit.md), [compact digest](formatter-package-3f-exceptional-dialogues.md). |
| Package 3 residuals | Both separately scoped residual operations are implemented and merged: TradeScreen fleet-full warning in #140 and Shipwright PirateHunter/CaptainGrudge refusal in #141. No residual operations remain. | [TradeScreen fleet-full consumer audit](../../docs/formatter-package-3-trade-fleet-full-audit.md) and [Shipwright refusal consumer audit](../../docs/formatter-package-3-shipwright-refusal-audit.md). The Shipwright harness covers the production helper and non-Headless guard, not the full interactive Run loop. Refusal translations remain deferred; English fallback is unchanged. See [roadmap](../../docs/formatter-migration-roadmap.md). |
| Package 4A — IntroScene narrative captions | Six captions migrated in PR #132. | Current completion is noted in [docs/formatter-compatibility-audit.md](../../docs/formatter-compatibility-audit.md). This did not migrate the full engine-heavy IntroScene translation unit. |

| Governor C05 implementation | Letter of Marque O29–O31 migrated in PR #137; six production-linked scenarios cover negative/positive favor, zero cost, clamp, whole-chain fallback and non-Russian legacy behavior. | [C05 implementation record](../../docs/formatter-package-3e-governor-letter.md), [PR #137](https://github.com/knightofflamingsword-beep/pirates-archlinux/pull/137). |
### Package 3 residual inventory — complete

The two separately scoped residual operations are migrated and merged:

- TradeScreen “Your fleet is full” warning — PR #140; focused consumer audit and production-linked test evidence are recorded in [the fleet-full audit](../../docs/formatter-package-3-trade-fleet-full-audit.md).
- Shipwright PirateHunter/CaptainGrudge refusal — PR #141; see [the refusal audit](../../docs/formatter-package-3-shipwright-refusal-audit.md). Its test harness covers the production helper and non-Headless guard, not the full interactive Run loop.

No separately scoped residual operations remain. The remaining 32 operations belong to Package 3F: two VisitMerchant generic fallbacks, 20 DivideLoot operations and 10 prize-ship panel operations.

## C. Content, architecture and engine investigations

| Audit / design record | Status | Primary record | Notes |
|---|---|---|---|
| Architecture | Accepted architectural guide / target direction | [docs/architecture.md](../../docs/architecture.md) | Recovered-code constraints, data-driven content direction, localization, saves, testing and staged architecture evolution. Not a mandate for a wholesale rewrite. |
| Ship content domain | Static source audit completed | [docs/ship-content-audit.md](../../docs/ship-content-audit.md) | Baseline 282fe870007686a96223c278aa4507fd6841458e, 2026-12-22. Defines 27 legacy ship IDs, tier/family arithmetic and compatibility boundaries for a first data-backed pilot. |
| Engine / Gamebryo reconstruction notes | Ongoing technical investigation record | [docs/engine_changes.md](../../docs/engine_changes.md) | Detailed differences between the game's Gamebryo build and the stock SDK, including render/build-oracle findings. This is a technical research log, not a complete fresh audit of every engine subsystem. |
| Feature and fix decisions | Accepted user requirements / design ledger | [docs/features/DECISIONS.md](../../docs/features/DECISIONS.md) | User-approved product and feature decisions. It is not a code audit; read alongside individual feature notes. |
| Testing baseline | Consolidated test coverage and limitations | [docs/testing-baseline.md](../../docs/testing-baseline.md) | Separates existing executed tests from proposed tests, production-linked coverage and untested engine boundaries. |
| Formatter migration roadmap | Provisional plan only | [docs/formatter-migration-roadmap.md](../../docs/formatter-migration-roadmap.md) | Maintains the implementation gate and analytical exit criteria. It is not implementation authorization. |

## D. Accepted audit outcomes from project sessions

These findings are recorded as durable outcomes, not as a transcript of the conversations.

### TownLeaders
- 58 operations, grouped TL-A 17 / TL-B 21 / TL-C 20.
- Four literal-only call sites at TownLeaders.cpp lines 173, 175, 322 and 452 were migrated through FormatUtf8Literal as part of PR #135.
- All 58 operations are migrated and merged in PR #135; production-linked tests and source/catalogue contracts are part of the merged implementation.


### Governor (Package 3E)
- Accepted read-only audit at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`: 83 operations, 45 SetText + 38 AppendText.
- Corrected operation map O01–O83 and local composite chains C01–C13 are documented; C12/C13 are mutually exclusive new peace/ultimatum chains, while O75/O76 report an existing errand.
- The shared MT_NationAttacksTown helper case is stock-game-unreachable; edited/modded record semantics remain unknown and are preserved defensively. B14's conditional overwrite/unconditional consumer behavior remains binding.
- Side-effecting helpers must not be re-entered for formatting fallback.
- C05/O29–O31, C06/O32–O33 and C07/O42–O43 are migrated in #137/#138/#144 (7 of 83); CI #846/#849/#875 passed their scoped validation. C08/O53–O58 is the next prepared implementation task; 76 operations remain legacy.
- Full report: [docs/formatter-package-3e-governor-audit.md](../../docs/formatter-package-3e-governor-audit.md); compact digest: [formatter-package-3e-governor.md](formatter-package-3e-governor.md).


### Package 3F — exceptional dialogue chains
- Accepted read-only audit at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`: 33 operations — VisitMerchant (3), DivideLoot (20), prize-ship panel (10).
- PR #143 migrated one VisitMerchant selected-refusal formatter operation, covering six static refusal literal alternatives. This is one operation, not six.
- Two generic VisitMerchant `NATIONALITY` fallback operations remain (Modern and non-Modern call sites); their argument is `(int)g_player.allegiance`. Task 2 is prepared to migrate these with existing test registrations.
- DivideLoot's fragment chains, share calculation, morale fix, age/career choices, repeated RNG condition and side-effect boundaries remain part of the accepted audit; all 20 operations remain legacy. All 10 prize-ship panel operations also remain legacy.
- Prize ship analysis confirms the normal-play fleet prefix invariant [0,nShips), the fleetSize - 1 prize index, crew accounting and Keep/Sink side effects. Invalid manually modified saves are not normalized by the loader.
- Manual dynamic-key hashes and correct Sail Damage: 1% bytes are recorded; these are not runtime formatter checks. The full DivideLoot/prize-panel test matrix is not executed.
- Full report: [docs/formatter-package-3f-exceptional-dialogues-audit.md](../../docs/formatter-package-3f-exceptional-dialogues-audit.md); digest: [formatter-package-3f-exceptional-dialogues.md](formatter-package-3f-exceptional-dialogues.md).


### Tavern (Package 3D)
- 84 original formatter operations in VisitTavern: 55 SetText + 29 AppendText. The active implementation has migrated all 84: 55 SetText + 29 AppendText; no direct legacy calls remain in `VisitTavern`. Two raw newlines and the English event suffix use `AppendRawLiteral`; EventLog's dashed prefix/newline use the same raw-buffer sink semantics.
- Implementation branch: `feat/formatter-package3d-tavern`. Added `TavernUtf8Chain.h`, vector-token/wrap-to-three-lines/reset support in `TownUtf8Chain.h`, CTest source-contract coverage and matching project-file registration.
- EventLog, delivery and Raymondo helpers use optional chain sinks; their state, ship, quest, logging and RNG side effects remain in the one-shot producer. All 17 WordWrap and seven WordWrapToThreeLines points publish atomically.
- Follow-up provenance review closes B1 for unmodified stock gameplay: `MT_NationAttacksTown` creates a `Mission` in `g_missions`, and upstream image-scan notes report no active `g_deliveryMissions.type/targetCity` writers in the examined compiles. External edited/modded records remain unknown; OOB is not confirmed. See [provenance report](../../docs/deliverymission-provenance-audit.md).
- `game.formatter_package_3d.source_contract` is static supplementary evidence; `formatter_package_3d_chain_check` executes 36 production-linked scenarios against real `Tavern.cpp`, formatter and RU resources. CI #844 passed the integrated 110/110 native CTest suite, Linux/Arch build and package build. The wider 37-category matrix remains partial, and no visual parity sign-off is claimed.
- Full report: [docs/formatter-package-3d-tavern-audit.md](../../docs/formatter-package-3d-tavern-audit.md).

### TownGossip
- 10 raw operations in two helpers; 87 applicable catalogue keys.
- Exact ordered-sequence census: 86 preserve source order; the only benign reorder is 306D04D1. D17701D0 is an order-preserving branch-B control; FEMALE CITYNAME index 1 is the starting/observed city and MALE CITYNAME index 2 is the destination.
- Placeholder resolution is indexed; runtime formatting behavior and static catalogue-contract validation are distinct.
- The production-linked `formatter_package_3c_check` target compiles the real TownGossip.cpp and formatter/text stack with real RU resources. Its production-linked cases and static catalogue/source-scope contracts were implemented and merged in PR #135.
- Full report: [docs/formatter-package-3c-towngossip-audit.md](../../docs/formatter-package-3c-towngossip-audit.md).


### Package 3C implementation status — 2026-12-26 (historical snapshot; superseded by merged PR #135)

- Current implementation base: \`db945a6713508994d1a7ddaccb57c8e2bacd58e5\`; original accepted audit baseline remains \`e5c2cc66c9fa67a8c6df719efb137b207a1d45a5\`.
- One coherent feature branch contains 58 TownLeaders + 10 TownGossip operation migrations, a reusable town-only chain adapter, the production-linked CTest target and the static catalogue/source-scope contracts.
- The 87-key validator explicitly checks 86 preserved placeholder orders, 306D04D1 as the sole allowed reorder, D17701D0 as order-preserving, duplicate/missing/unexpected family keys, index/kind domains and the eight ordered upgrade/effect values.
- No catalogue translation, font, asset, save/P64X, global String/WideString semantic or unrelated consumer change is included.
- No local build or CTest execution is claimed. Linux/Arch build and native CTest results are pending the feature PR's workflow; do not state completion until these checks pass.

## E. New consumer audits outside the Package 3 census — 2026-12-29

These are separate src/scene/ and src/quest/ consumers. They do **not** alter the historical 325-operation Package 3 denominator and do not authorize implementation. Revision 2 independently revalidated both source files against current main 40bdef0aa5447ada927070a808b34df5954dbf8b; both Git blob IDs are identical to the historical audit baseline ebd8bb9767d6d44934faae91ae3205a4ab5ef91b.

| Consumer | Source inventory | Revision 2 status | Canonical report | Remaining analytical gates |
|---|---:|---|---|---|
| src/scene/MaroonAndPrison.cpp | 27 source calls: 13 SetText + 14 AppendText | **Analytical closeout accepted for source facts; catalogue membership partial** | [MaroonAndPrison audit](../../docs/maroon-and-prison-utf8-migration-audit.md) | Exact membership of computed Maroon keys in strings.tsv is unobserved; MP-0 must calculate from raw CP1251 text.ini. R1 whole-chain legacy fallback must handle an already-published UTF-8 prefix and coordinate with still-open PR #179. |
| src/quest/VillainQuests.cpp | 49 lexical calls: 36 SetText + 13 AppendText | **Five caller traces and buffer contract resolved; catalogue membership partial** | [VillainQuests audit](../../docs/villain-quests-utf8-migration-audit.md) | Exhaustive catalogue membership and placeholder cross-product require raw text.ini; VQ-49 caller remains unlocated but non-blocking; runtime reachability of nRelativesFound==4 and targetShip==-1 cases remains unconfirmed. |

### MaroonAndPrison closeout

- Current-main blob b2ae561778c0acc622f5ee2c9941f1ed5a429714 is identical to the historical blob; the 27-call inventory is unchanged.
- g_cityNames.text is a CP1251 legacy NameRecord even for Modern Russian; Utf8FormatName::TryCreate is the established bridge. The special-item domain is exactly {0,1,2}, with IT_Lockpicks=15 and IT_ShipSignal=16.
- The exact external R1 prefix is "You have rescued your long lost @RELATIVE! ". PR #179 is merged at 8dccee7635208d86653fe29d550c088ab89c1923; current LandingParty.cpp deliberately leaves this caller-owned prefix on legacy SetText until Maroon R1–R4 migrate together. This preserves a wholly legacy chain today and avoids mixing CP1251 with a UTF-8 prefix. Any future Maroon R1 migration must retain complete-chain legacy fallback.
- Reunion formatter counts are R1=1, R2=2, R3=1, R4=0. m_output remains closed by prior same-baseline InitEngine evidence; it was not re-investigated in this pass.
- Hash method is verified by four exact VQ anchors. Maroon key values are computed, not row-membership evidence. Inline LIST keys consume raw text.ini bytes. MP-0…MP-6 are proposals only; no test ran.

### VillainQuests closeout

- Current-main blob bc4b0afbc11695c0969f6bd7d455d53a2098b1ef is identical to the historical blob; 49 lexical calls remain 36 Set + 13 Append. VQ-42/VQ-43 are mutually exclusive preprocessor alternatives counted as two source sites.
- Caller map: Tavern calls GetVillainQuestInfo / GetClosestVillainQuestInfo / ShowVillainQuestSummary; SummarizeVillainQuest is used only by RunVillainQuestSummary; ShowVillainQuestPage is called by TreasureMaps.cpp::ShowTreasureMapsPage for the Quests tab. ShowDefeatedTopPirateAnimation caller was not located, but VQ-49 overwrites/wraps/copies its own buffer and this does not block the migration contract.
- SummarizeVillainQuest is append-only: its sole caller owns reset, raw newline concatenation, wrap width 52 and draw; Tavern owns hint publication/reset/wrap. Screen consumers require publish/reset at each original HUD boundary.
- Villain target ships use NPC name records at indices >= FLEET_SIZE, so Utf8FormatName::TryCreate(g_sTmpShipName) is the appropriate bridge; player-fleet names are structurally excluded.
- Index domains are documented; runtime reachability of nRelativesFound==4 and VQF_ShipUpgradeKnown with targetShip==-1 is still unconfirmed. Preserve these quirks.
- Exact catalogue anchors validate the method, not full row coverage. VQ catalogue values are computed; raw text.ini and NUM==1 variants must be covered by the proposed contract. VQ-A/B/C are proposals only; no tests ran.

Neither report claims production-linked tests have passed, and neither is implementation authorization. The original historical baselines and inventories remain intact; current-main validation is recorded separately.

## F. Audit maintenance and correction policy

1. Every new audit or report revision must be registered here with date, source baseline, scope, status, canonical report path, test evidence and unresolved questions.
2. Keep the detailed full report in its current canonical docs path unless a deliberate path migration is separately reviewed. Do not create a second large copy just to place the same text in this folder.
3. If a report is corrected, update its canonical document and this index in the same PR. Record what was retracted and what replaces it; never leave a known false conclusion in the active summary.
4. Keep historical baselines visible. Do not rewrite an old baseline as if it had been audited against current main.
5. Distinguish source fact, static reachability, runtime evidence, proposed test and owner-accepted decision.
6. Record accepted audit outcomes in WORKLOG.md and meaningful project sessions in SESSION_LOG.md. Do not store hidden chain-of-thought or raw private deliberation.
7. Implementation authorization is task-scoped: require an owner-approved brief and accepted relevant audit for each bounded task. A completed task does not authorize adjacent Package 3 operations; keep prepared tasks distinct from submitted PRs, reviewed changes and merged implementations.

### E.1 Current integration status — 2026-12-30

- PR #179 is merged; the current source explicitly retains the R1 rescue-relative prefix on the legacy formatter route. Maroon R1–R4 remain unmigrated until a whole-chain fallback can be owned atomically.
- Maroon exact Russian row membership remains unobserved; the contract must reconstruct inline LIST keys from raw CP1251 text.ini. This remains a pre-implementation gate, not evidence that the 27 operations are migrated.
- VillainQuests remains a separate 49-call audit. The report keeps exhaustive catalogue membership, two runtime-reachability questions and manual visual review distinct from resolved caller/buffer ownership.
- PR #185/#186 update the canonical reports; no production-linked Maroon/VillainQuests test execution or runtime parity is claimed.
