# Project state

**Last updated:** 2026-12-28  
**Repository:** knightofflamingsword-beep/pirates-archlinux  
**Current upstream main:** `cdd20177498c6dfcca15293af35effac2a10929c`  
**Resources submodule:** `9670b872380232611887a65837e1841314b07fe7`  
**Audit baseline for Package 3:** `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`  
**Platform:** Linux / Arch Linux only.

## Current objective and phase

Continue the bounded UTF-8 formatter-consumer migration. Preserve the accepted formatter contracts and existing gameplay behavior. Do not expand into unrelated gameplay, graphics, global string semantics, save/P64X formats, resources or translations.

The current Package 3 ledger is **217/325 operations migrated (66.8%)**, with **108 remaining**:
- Governor (Package 3E): **7/83 migrated; 76 remain**.
- Exceptional dialogues (Package 3F): **1/33 migrated; 32 remain**.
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
| 3E — Governor | 83 | C05 (3), C06 (2), C07 (2) migrated in #137/#138/#144; 76 remain |
| 3F — VisitMerchant + DivideLoot + prize-ship panel | 33 | One VisitMerchant selected-refusal operation migrated in #143; 32 remain: two VisitMerchant generic fallbacks, 20 DivideLoot, 10 prize panel |
| Separate residuals | 2 | Both complete in #140/#141 |

PR #143 migrated **one** formatter operation with six static refusal alternatives; do not count the six alternatives as six operations.

Tavern's complete 37-category matrix, exhaustive gameplay/RNG parity and in-game visual sign-off are not claimed. The Shipwright #141 tests exercise the production refusal helper and non-Headless guard, not the full interactive `Run` loop.

## Current task queue — prepared, awaiting implementation PRs

Three bounded agent tasks have been prepared. As of this reconciliation, no implementation PRs for these tasks have been submitted or are open. Do not describe them as implemented or tested.

1. **Governor C08/O53–O58:** migrate the six-operation jewelry request/response chain. Extend the existing production-linked `formatter_package_3e_governor_check` and add its CTest registrations.
2. **VisitMerchant generic fallback:** migrate the two remaining `NATIONALITY` formatter operations, preserving `(int)g_player.allegiance`, the generic message-box geometry and selected-refusal fallback semantics. Extend existing tests only.
3. **Name lifecycle R3:** reproduce or disprove the observable city-name UTF-8 synchronization interval after `PublishCityNames` and before save-time reconciliation. Implement a minimal transactional fix only if production-linked evidence justifies it.

### File ownership for this task batch

- Task 1 is the only agent task authorized to edit `linux/tests/CMakeLists.txt`.
- Tasks 2 and 3 must reuse existing CTest registrations and must not edit `linux/tests/CMakeLists.txt`.
- Task 4 changes only the five Markdown files under `.chatgpt/` named in the task.
- Keep each implementation in its own focused PR. Review current PR head, changed-file scope, production-linked tests and Linux/Arch CI before recommending merge. Do not merge without owner approval.

## Name lifecycle note

The canonical [name lifecycle audit](../docs/name-lifecycle-audit.md) records R3 as source-confirmed but latent: `BeginSignupSheet` resets names before city-table loading; `PublishCityNames` updates `g_cityNames` but does not itself synchronize the UTF-8 city store; save-time reconciliation repairs it. The audit did not establish a user-visible runtime failure, and validated city tables are CP1251-representable. QuickStart is not classified as stale. Task 3 is a targeted production-linked reproduction, not an assumption that a production fix is required.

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
- [Testing baseline](../docs/testing-baseline.md)
