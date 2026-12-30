# Next steps

**Verified baseline (2026-12-30):** upstream `main` at `1b555ec2296dae9793f568d721e23a9854509843`; Resources submodule `9670b872380232611887a65837e1841314b07fe7`. Package 3 is **306/325 migrated (94.2%); 19 remain**, all in Governor (64/83). No open PRs were found.

Read [PROJECT_STATE.md](PROJECT_STATE.md), [DECISIONS.md](DECISIONS.md) and [audits/INDEX.md](audits/INDEX.md) before continuing. Re-check live `main`, the exact task PR head and current CI before review.

## Newly recorded read-only audits — 2026-12-29

- [MaroonAndPrison](../docs/maroon-and-prison-utf8-migration-audit.md): 27 source call sites. PR #179 is merged; its caller-owned R1 rescue prefix remains legacy SetText until the whole Maroon R1–R4 chain can be migrated atomically. Exact catalogue membership remains a gate; inline LIST hashes require raw CP1251 text.ini.
- [VillainQuests](../docs/villain-quests-utf8-migration-audit.md): 49 lexical source call sites outside Package 3. Caller/buffer/name provenance is recorded; exhaustive catalogue membership and two latent runtime-reachability questions remain open.
- Preserve the 325-operation Package 3 denominator. These are additional audited consumers, not Package 3 operations.
- Keep these consumers separate from Package 3; neither changes the 325-operation denominator. Do not bundle their unresolved catalogue/runtime questions into Governor work.


## Next bounded implementation candidate — Governor O72/O73

Scope: two independent operations in src/town/Governor.cpp, in the accepted daughter-proposal path immediately before migrated O74.

- O72 is the proposal prompt with typed RANK and PCNAME. Keep its own SetText, WordWrap(48, 0), and no-timeout proposal choice box.
- O73 is the accepted-proposal reply with typed RANK and PCNAME. Keep its own SetText, WordWrap(48, 0), timed daughter box, and original handoff to O74.
- Exercise the real production proposal path for both ASK and decline. O73 must be absent on decline.
- Test Russian/non-Pirate-Day UTF-8 against the existing RU catalogue; non-Russian and Pirate Day retain legacy hooks. Inject independent O72 and O73 failures and prove one original formatter/wrap replay per failed message.
- Keep choice selection, animation, boxes, audio cleanup, O74, wedding-scene entry, music and marriage/event state outside formatter fallback. No translation additions, gameplay changes, resource/save changes or broad refactors.
- Reuse the production-linked Governor harness and source-contract suite. Make only focused CMake registration changes if new named CTest cases require them. No visual/interactive-engine parity claim from headless tests.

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
