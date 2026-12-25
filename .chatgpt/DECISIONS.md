# Project decisions and working rules

This file records durable project decisions. Current statuses belong in PROJECT_STATE.md; detailed audit evidence belongs in docs/ and is indexed by audits/INDEX.md.

## Workflow and scope

1. **Analysis before implementation.** Finish all read-only audits, dependencies, residual dispositions and the consolidated test strategy before creating implementation tasks or code PRs. Implementation requires explicit owner approval after the overall analysis phase is complete.
2. **Linux / Arch only.** Do not add Windows build, runtime, CI or implementation requirements. Windows-specific input/IME recommendations are out of scope.
3. **Prefer the existing PR.** Related updates within one workstream belong in one existing PR. Do not open duplicate PRs for incremental documentation updates. Prefer PRs over direct commits to main; squash-merge when approved.
4. **Reuse accepted analysis.** Do not repeat completed audits without a concrete unresolved question. Preserve accepted findings and their evidence in durable documentation.
5. **Read-only means read-only.** Analytical tasks must not modify production code, tests, assets, configuration or runtime behavior.
6. **Record meaningful work.** Every accepted audit, corrected finding, material decision and changed project status must be written to the canonical report, audits/INDEX.md and WORKLOG.md or SESSION_LOG.md. Do not rely on chat history alone.
7. **One source of truth.** Full reports stay in docs/; .chatgpt contains the audit register, compact accepted notes, current status and continuity log. Avoid duplicating entire large reports.

## Technical compatibility constraints

8. Do not globally change String / WideString semantics or typedefs as part of scoped formatter consumer migration.
9. Do not change save-game or P64X schemas, persistent name model, hashes, tokens, FPK IDs, CRCs or unrelated file formats without a separately approved scope.
10. Keep source fallback behavior behavior-preserving and atomic for complete logical formatting chains. Never mix UTF-8 and legacy CP1251 fragments in one output chain.
11. Preserve exact caller semantics: argument order, branch predicates, random-number consumption, choice indices, state mutation, side effects, buffer ownership, overwrite/append boundaries, wrapping order and failure behavior.
12. Production-linked tests should compile and exercise real production translation units wherever practical. Clearly label reproduced caller logic, narrow stubs and uncompiled engine boundaries; never claim a test covers code it does not compile.
13. Keep proposed tests distinct from tests that exist and have been executed.

## Accepted formatter findings

### TownGossip placeholder contract

- The accepted 87-key sequence census found 86 order-preserving translations and one benign reorder: 306D04D1.
- FormatUtf8 binds placeholders by numeric index, not textual position.
- Runtime FormatUtf8 rejects malformed/out-of-range indices and numeric-kind mismatches before publishing output. It does not reject repeated valid indices or require every supplied valid argument to appear.
- Static catalogue-contract tests must independently compare placeholder multisets and ordered sequences, and reject missing, duplicated, unexpected or invalid-index placeholders.
- For branch-B key D17701D0, CITYNAME FEMALE index 1 is starting/observed city; CITYNAME MALE index 2 is destination city.

Detailed source evidence: [TownGossip audit](../docs/formatter-package-3c-towngossip-audit.md).

## Documentation conventions

- PROJECT_STATE.md records changing project status.
- DECISIONS.md records durable choices and constraints.
- WORKLOG.md records accepted milestones.
- SESSION_LOG.md records meaningful project work sessions and material corrections.
- audits/INDEX.md maps every known audit to its canonical report, baseline and status.
- Use audits/AUDIT_TEMPLATE.md for new analysis.
- Do not turn a proposed test into a claimed executed test.


### DeliveryMission provenance — stock-game disposition
- The monthly `MT_NationAttacksTown` invasion is a `Mission` in `g_missions`, not an active `DeliveryMission` in `g_deliveryMissions`. The shared `DescribeNearbyDeliveryMission()` branch is therefore stock-game-unreachable on the established producer path.
- This resolves the Package 3D / Package 3E B1 reachability question for unmodified stock gameplay. The upstream original-image scan is recorded in the provenance report; its scratch script is not tracked, so that scan is not independently reproducible from the repository.
- Do not infer a valid `DeliveryMission::ship` contract for edited/modded records. Preserve existing behavior defensively, and do not alter the shared `SF_Rumoured` postlude by guess.
- Detailed evidence: [DeliveryMission provenance audit](../docs/deliverymission-provenance-audit.md).


## UTF-8 migration scope — refusal translations deferred

The primary objective is the technical migration of the text/formatter path to UTF-8. Do not mix Russian translation work for the nine shared refusal literals into these formatter migration tasks. No catalogue rows are added; the current English-source fallback remains unchanged. Revisit wording and coverage in a separate localization task after the technical migration. This is a scope deferral, not a permanent product decision to keep English text.
