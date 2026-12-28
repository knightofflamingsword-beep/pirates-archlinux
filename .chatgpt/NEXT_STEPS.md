# Next steps

**Verified baseline:** upstream `main` at `cdd20177498c6dfcca15293af35effac2a10929c`; Resources submodule `9670b872380232611887a65837e1841314b07fe7`. The canonical docs ledger records **217/325 Package 3 formatter operations migrated; 108 remain** (Governor 76, Package 3F 32, no separate residuals).

Read [PROJECT_STATE.md](PROJECT_STATE.md), [DECISIONS.md](DECISIONS.md) and [audits/INDEX.md](audits/INDEX.md) before continuing. Re-check live `main`, the exact task PR head and current CI before review.

## Current implementation batch

The following three task briefs are prepared. At the time of this notebook reconciliation, no implementation PRs have been submitted for them.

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

## Documentation reconciliation

This task's working-notebook update is confined to `.chatgpt/PROJECT_STATE.md`, `.chatgpt/NEXT_STEPS.md`, `.chatgpt/WORKLOG.md`, `.chatgpt/SESSION_LOG.md` and `.chatgpt/audits/INDEX.md`. Keep full reports in `docs/`; do not duplicate them here. The documentation-only PR is to remain open until the owner reviews it.

## Completed milestones to retain as context

- Package 3A–3D are complete; Package 3D's 37-category audit matrix remains partially covered.
- Governor C05, C06 and C07 are merged; seven of 83 Governor operations are migrated.
- PRs #140 and #141 completed the two separately scoped residual operations.
- PR #143 migrated one VisitMerchant selected-refusal formatter operation (six literal alternatives).
- PR #145 reconciled the canonical `docs/` migration ledger and is merged in current `main`.
