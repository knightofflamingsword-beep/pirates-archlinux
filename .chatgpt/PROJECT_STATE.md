# Project state

**Last updated:** 2026-12-30  
**Repository:** knightofflamingsword-beep/pirates-archlinux  
**Current upstream main:** `1b555ec2296dae9793f568d721e23a9854509843`  
**Resources submodule:** `9670b872380232611887a65837e1841314b07fe7`  
**Audit baseline for Package 3:** `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`  
**Platform:** Linux / Arch Linux only.

## Current objective and phase

Continue the bounded UTF-8 formatter-consumer migration. Preserve the accepted formatter contracts and existing gameplay behavior. Do not expand into unrelated gameplay, graphics, global string semantics, save/P64X formats, resources or translations.

The current Package 3 ledger is **306/325 operations migrated (94.2%)**, with **19 remaining**:
- Governor (Package 3E): **64/83 migrated; 19 remain**.
- Exceptional dialogues (Package 3F): **33/33 migrated; none remain**.
- Separately scoped residuals: **2/2 migrated; none remain**.

This is an inventory count, not blanket authorization to migrate every remaining operation. Full details and evidence are in [the canonical inventory](../docs/formatter-package-3-inventory.md), [roadmap](../docs/formatter-migration-roadmap.md), [UTF-8 audit](../docs/utf8-migration-audit.md) and [testing baseline](../docs/testing-baseline.md).

## Merged implementation and CI evidence

| PR | Scope | Merge commit | Validation |
|---|---|---|---|
| #131 / #133 | Package 3B / 3A, 55 operations | Previously merged | See canonical test baseline |
| #135 | Package 3C, 68 operations | Previously merged | Production-linked tests and catalogue/source contracts |
| #136 | Package 3D Tavern, 84 operations | `a6b592a3cb53844fd5ad6ebd97779789758912b2` | CI #844: 110/110 native CTest; Linux/Arch and package build passed |
| #137 | Governor C05/O29–O31, 3 operations | `4c3905f906b0c73ca490ceb630c9eb8de5a5d5aa` | CI #846: 116/116 native CTest; Linux/Arch and package build passed |
| #138 | Governor C06/O32–O33, 2 operations | `deac8b149560a2ccb413d6aa9f96a85921897cdf` | CI #849: 122/122 native CTest; Linux/Arch and package build passed |
| #140 | TradeScreen fleet-full warning, 1 residual | `1dcaaba24569d57fe3258c3a3ef545233caebe9c0` | CI #853 passed |
| #141 | Shipwright PirateHunter/CaptainGrudge refusal, 1 residual | `3ad035e200f4afa2969b4be717c916042b5c85bc` | CI #871 passed |
| #143 | One VisitMerchant selected-refusal formatter operation; six literal alternatives | `33f8eedf452d3ab7663ed9e86e084c52a6d0a290` | CI #867 passed |
| #144 | Governor C07/O42–O43, 2 operations | `744e9ca94f635c14fc4fd90c72142128f8622114` | CI #875 passed Python/tool, localization/catalogue, Linux/Arch, native CTest and package build |
| #145 | Documentation reconciliation for PRs #140–#144 | `cdd20177498c6dfcca15293af35effac2a10929c` | Documentation-only; merged without waiting for build |

PR #142 was superseded by the conflict-resolved PR #144. PR #145 updated the canonical `docs/` migration ledger and is already part of the current `main`.

### Package 3 implementation status

| Area | Inventory | Current state |
|---|---:|---|
| 3A — TradeScreen + Shipwright labels/prompts | 35 | Complete, PR #133 |
| 3B — TownMenu::VisitTown | 20 | Complete, PR #131 |
| 3C — TownLeaders + TownGossip | 68 | Complete, PR #135 |
| 3D — Tavern | 84 | Complete, PR #136; 36 production-linked scenarios + source contract; broader 37-category matrix remains partial |
| 3E — Governor | 83 | 64 | 19 |
| 3F — VisitMerchant + DivideLoot + prize-ship panel | 33 | 33 | 0 |
| Separate residuals | 2 | Both complete in #140/#141 |

PR #143 migrated **one** formatter operation with six static refusal alternatives; do not count the six alternatives as six operations.

Tavern's complete 37-category matrix, exhaustive gameplay/RNG parity and in-game visual sign-off are not claimed. The Shipwright #141 tests exercise the production refusal helper and non-Headless guard, not the full interactive `Run` loop.

## Current analytical follow-ups — verified 2026-12-30

Two new read-only consumer audits are now recorded. Neither changes the Package 3 inventory or authorizes production implementation.

1. **MaroonAndPrison** — 27 source call sites in `src/scene/MaroonAndPrison.cpp` (13 SetText + 14 AppendText). First close the RU catalogue/key inventory, verify `g_cityNames` provenance and special-item level domain, and coordinate the R1 external prefix with PR #179. See [the full audit](../docs/maroon-and-prison-utf8-migration-audit.md).
2. **VillainQuests** — 49 lexical source call sites in `src/quest/VillainQuests.cpp` (36 SetText + 13 AppendText), tracked separately from the 325-operation Package 3 census. First trace all external callers and buffer/reset ownership, then verify exact RU catalogue hashes and placeholder domains. See [the full audit](../docs/villain-quests-utf8-migration-audit.md).

The Maroon report's `m_output` binding question is resolved: `InitEngine` binds the formatter mirror to `g_strBuffer`. PR #179 is merged at 8dccee7635208d86653fe29d550c088ab89c1923; current LandingParty.cpp deliberately keeps the rescue-relative prefix on legacy SetText until the Maroon R1–R4 chain is migrated, preventing a UTF-8/CP1251 mixed buffer. Exact Russian catalogue-row membership remains a gate; inline LIST hashes require raw CP1251 text.ini.

VillainQuests remains a separate 49-call consumer outside Package 3. Its audit records resolved caller/buffer/name provenance, while exhaustive catalogue membership and two runtime-reachability questions remain open. Neither consumer changes the 325-operation denominator.

The next bounded Package 3 candidate is Governor O72/O73, immediately before the already-migrated O74 wedding pronouncement. Preserve separate text lookups and wrapping; exercise real proposal acceptance and decline and keep all scene/gameplay effects outside formatter fallback.

## Durable constraints

- Linux / Arch Linux only; no Windows build, runtime, CI or IME requirements.
- Preserve Russian-only UTF-8 gates where each consumer audit requires them; keep non-Russian and Pirate-Day behavior on the legacy path.
- Stage complete logical text chains and publish atomically. On failure, replay the complete original legacy chain; never mix UTF-8 and CP1251 fragments.
- Preserve token argument domains/order, wrapping boundaries, buffer ownership, choices, RNG, side effects and scene cleanup order.
- Keep the English source fallback for the nine shared refusal literals. Translation/catalogue additions are deferred outside this migration.
- Do not globally redefine `String` / `WideString`; do not change save/P64X schemas, FPK IDs, hashes, CRCs or unrelated assets.

## Canonical documentation

Full technical reports live in `docs/`; this directory is only the working index and continuity notebook.

- [UTF-8 migration audit](../docs/utf8-migration-audit.md)
- [Package 3 inventory](../docs/formatter-package-3-inventory.md)
- [Formatter migration roadmap](../docs/formatter-migration-roadmap.md)
- [Governor Package 3E audit](../docs/formatter-package-3e-governor-audit.md)
- [Exceptional dialogues Package 3F audit](../docs/formatter-package-3f-exceptional-dialogues-audit.md)
- [Name lifecycle audit](../docs/name-lifecycle-audit.md)
- [MaroonAndPrison UTF-8 audit](../docs/maroon-and-prison-utf8-migration-audit.md)
- [VillainQuests UTF-8 audit](../docs/villain-quests-utf8-migration-audit.md)
- [Testing baseline](../docs/testing-baseline.md)

## Latest merged implementation batch — 2026-12-30

PRs #177–#187 are all closed and merged; no open PRs remain at the verified baseline.

- Package 3 Governor additions: #178 O44, #180 O36, #182 O69, #183 O59 and #184 O74 — five operations.
- Outside Package 3: #177 LandBattleSetup and #179 LandingParty dig-result messages.
- Supporting records/tests: #181 independent O36 oracle, #185/#186 MaroonAndPrison and VillainQuests audit updates, #187 O36 equality-boundary production test.
- All final Python and Linux/Arch checks on these PR heads are green; exact CI evidence is in docs/formatter-migration-roadmap.md §12.

Current Package 3 ledger: **306/325**, Governor **64/83**, 19 remaining. The next candidate is O72/O73; no implementation PR has yet been created for that pair.
