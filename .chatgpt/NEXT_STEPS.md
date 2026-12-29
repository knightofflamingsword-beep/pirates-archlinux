# Next steps

**Verified baseline:** upstream `main` at `ebd8bb9767d6d44934faae91ae3205a4ab5ef91b`; Resources submodule `9670b872380232611887a65837e1841314b07fe7`. The canonical docs ledger records **291/325 Package 3 formatter operations migrated; 34 remain** (Governor 34; Package 3F and separate residuals complete).

Read [PROJECT_STATE.md](PROJECT_STATE.md), [DECISIONS.md](DECISIONS.md) and [audits/INDEX.md](audits/INDEX.md) before continuing. Re-check live `main`, the exact task PR head and current CI before review.

## Newly recorded read-only audits — 2026-12-29

- [MaroonAndPrison](../docs/maroon-and-prison-utf8-migration-audit.md): 27 source call sites. Before implementation, verify catalogue hashes, `g_cityNames` representation/synchronization, special-item bounds, and the R1 caller prefix/fallback shared with PR #179.
- [VillainQuests](../docs/villain-quests-utf8-migration-audit.md): 49 lexical source call sites outside Package 3. Before implementation, trace every external caller and the append-only buffer contract, and validate all RU catalogue keys and placeholder domains.
- Preserve the 325-operation Package 3 denominator. These are additional audited consumers, not Package 3 operations.
- These audits are recorded, not implementation-authorized. Keep the remaining analysis read-only until the listed gates are resolved and the owner approves a bounded task.


## Historical implementation batch prepared on 2026-12-28 (superseded by current main)

The following briefs describe a prior task snapshot based on the 2026-12-28 documentation reconciliation; later merges superseded their status. Use the current audit register and live GitHub PR state instead of treating this queue as current.

### 1. Governor C08 — O53–O58

Migrate the six-operation jewelry request/response chain in `src/town/Governor.cpp`.

- Reuse `formatter_package_3e_governor_check`; add production-linked C08 coverage.
- Preserve inventory 0/1/2 branches, APROP1/APROP2, atomic whole-chain fallback, original WordWrap and exactly-once gameplay side effects.
- Task 1 is the **only** task authorized to change `linux/tests/CMakeLists.txt`.
- Canonical audit: [Governor Package 3E](../docs/formatter-package-3e-governor-audit.md).

### 2. VisitMerchant — two generic NATIONALITY fallbacks

Migrate the two remaining `We do not trade with @NATIONALITY heretics.\n` formatter operations in `TownMenu::VisitMerchant`.

- Preserve `(int)g_player.allegiance`, Russian-only/non-Pirate-Day gate, exact fallback behavior and generic window geometry.
- Extend the existing production-linked helper harness and source contract. Do not claim full interactive scene coverage.
- Reuse existing CTest registrations; **do not** edit `linux/tests/CMakeLists.txt`.
- Canonical audit: [Package 3F exceptional dialogues](../docs/formatter-package-3f-exceptional-dialogues-audit.md).

### 3. Name lifecycle — R3 city-name publication interval

Reproduce the state immediately after production `LoadCityNames` / `PublishCityNames` and before save-time reconciliation.

- Extend existing `signup_reconciliation` in `utf8_name_lifecycle_check`; keep `quick_start` as the control.
- Determine whether a reachable production consumer observes stale UTF-8 city slots.
- Make a minimal transactional fix only if production-linked evidence demonstrates a contract violation; otherwise record why no runtime fix is justified.
- Reuse existing CTest registrations; **do not** edit `linux/tests/CMakeLists.txt`.
- Canonical audit: [name lifecycle](../docs/name-lifecycle-audit.md).

## PR review sequence

When agent PRs arrive:

1. Confirm each PR is based on the then-current `main`, and inspect the complete changed-file list and diff.
2. Check that Task 1 alone changed CMake; Tasks 2 and 3 reused the existing registrations.
3. Review production code for exact behavior preservation and tests for actual production linkage and the stated evidence boundaries.
4. Run or verify the required Python/tool, localization/catalogue, Linux/Arch build, native CTest and package checks on the latest PR head.
5. Record the result in the appropriate canonical report and update this notebook only after the implementation status is evidenced.
6. Present findings and wait for owner approval before merging. Do not mark a task complete merely because a PR exists.

## Documentation reconciliation (historical notebook scope)

The 2026-12-28 update below is retained as a historical record. The 2026-12-29 audit recording is confined to the two canonical reports and the five `.chatgpt/` continuity files.

## Documentation reconciliation

This task's working-notebook update is confined to `.chatgpt/PROJECT_STATE.md`, `.chatgpt/NEXT_STEPS.md`, `.chatgpt/WORKLOG.md`, `.chatgpt/SESSION_LOG.md` and `.chatgpt/audits/INDEX.md`. Keep full reports in `docs/`; do not duplicate them here. The documentation-only PR is to remain open until the owner reviews it.

## Completed milestones to retain as context

- Package 3A–3D are complete; Package 3D's 37-category audit matrix remains partially covered.
- Governor C05, C06 and C07 are merged; seven of 83 Governor operations are migrated.
- PRs #140 and #141 completed the two separately scoped residual operations.
- PR #143 migrated one VisitMerchant selected-refusal formatter operation (six literal alternatives).
- PR #145 reconciled the canonical `docs/` migration ledger and is merged in current `main`.
