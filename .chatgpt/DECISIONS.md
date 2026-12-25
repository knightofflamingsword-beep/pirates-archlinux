# Project decisions and working rules

This file records durable decisions. Detailed rationale and source evidence belong in the linked audit documents.

## Workflow and scope

1. **Analysis before implementation.** Finish the read-only audits, dependencies, residual dispositions and consolidated test strategy before creating implementation tasks or code PRs. Implementation requires explicit owner approval after the overall analysis phase is complete.
2. **Linux / Arch only.** Do not add Windows build, runtime, CI or implementation requirements. Windows-specific audit recommendations are out of scope.
3. **Prefer the existing PR.** Related updates within one workstream belong in one existing PR. Do not open duplicate PRs for incremental documentation updates. Prefer PRs over direct commits to \`main\`; squash-merge when approved.
4. **Reuse accepted analysis.** Do not repeat completed audits without a concrete unresolved question. Preserve accepted findings in durable documentation.
5. **Read-only means read-only.** Analytical tasks must not modify production code, tests, assets, configuration or runtime behavior.

## Technical compatibility constraints

6. Do not globally change \`String\` / \`WideString\` semantics or typedefs as part of the scoped formatter consumer migration.
7. Do not change save-game or P64X schemas, persistent name model, hashes, tokens, FPK IDs, CRCs or unrelated file formats without a separately approved scope.
8. Keep source fallback behavior behavior-preserving and atomic for complete logical formatting chains. Never mix UTF-8 and legacy fragments in one output chain.
9. Preserve exact caller semantics: argument order, branch predicates, random-number consumption, choice indices, state mutation, side effects, buffer ownership, overwrite/append boundaries, wrapping order and failure behavior.
10. Production-linked tests should compile and exercise the real production translation units wherever practical. Clearly label reproduced caller logic, narrow stubs and uncompiled engine boundaries; never claim a test covers code it does not compile.
11. Keep proposed tests distinct from tests that exist and have been executed.

## Accepted formatter findings

### TownGossip placeholder contract

- The accepted 87-key sequence census found 86 order-preserving translations and one benign reorder: \`306D04D1\`.
- \`FormatUtf8\` binds placeholders by numeric index, not textual position.
- Runtime \`FormatUtf8\` rejects malformed/out-of-range indices and numeric-kind mismatches before publishing output. It does not reject repeated valid indices or require every supplied valid argument to appear.
- Static catalogue-contract tests must independently compare placeholder multisets and ordered sequences, and reject missing, duplicated, unexpected or invalid-index placeholders.
- For branch-B key \`D17701D0\`, \`CITYNAME__FEMALE1\` is starting/observed city; \`CITYNAME__MALE2\` is destination city.

Detailed source evidence: [TownGossip audit](../docs/formatter-package-3c-towngossip-audit.md).

## Documentation conventions

- Keep stable project rules here; put changing statuses in \`PROJECT_STATE.md\`.
- Append dated factual milestones to \`WORKLOG.md\`.
- Keep the actionable queue in \`NEXT_STEPS.md\`.
- Detailed source audits remain under \`docs/\`; this directory should link to them rather than create duplicate full reports.
