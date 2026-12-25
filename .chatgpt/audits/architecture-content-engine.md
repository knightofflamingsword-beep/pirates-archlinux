# Audit digest — architecture, content domains and engine research

**Status:** architecture guide and domain investigations; not a blanket refactoring mandate.

## Canonical reports
- [Architecture](../../docs/architecture.md).
- [Ship content domain audit](../../docs/ship-content-audit.md).
- [Engine / Gamebryo reconstruction notes](../../docs/engine_changes.md).
- [Feature and fix decisions](../../docs/features/DECISIONS.md).

## Recovered-code architecture constraints

- This repository reconstructs the original game. Existing behavior and recovered data layouts are compatibility boundaries, not opportunities for wholesale modernization.
- Preserve enum values/order, fixed arrays, struct layouts, original save payloads and stable identifiers unless a concrete audit justifies a separately scoped change.
- Keep matching-build and modern-runtime roles distinct. Linux/Arch platform work must remain isolated from out-of-scope Windows build assumptions.
- Prefer small subsystem APIs and explicit ownership for new systems. Do not rewrite global state or introduce a new object model merely for style.

## Ship content audit

The static source audit at baseline 282fe870007686a96223c278aa4507fd6841458e (2026-12-22) found that the ship domain combines:
- 27 legacy ship type IDs;
- three tiers of nine hull families;
- statistics and collision tables;
- shared sailing and battle models;
- additional performance, sinking and wake tables;
- C++ spawning, combat, movement, shipwright and presentation rules;
- fixed-size runtime arrays and raw-structure save compatibility.

The recommended first step is an immutable data-backed definition layer for existing IDs, preserving all numeric IDs and C++ behavior. The audit does not authorize adding new ship types in the pilot.

## Engine investigation

docs/engine_changes.md is an accumulated reverse-engineering and porting research record comparing the game's Gamebryo behavior with the stock SDK and documenting fixes supported by render/build-oracle evidence. Treat each section as an evidence-backed, scoped finding; do not assume the entire engine has been freshly audited.

## Feature decisions

docs/features/DECISIONS.md records user-approved product direction and requirements (build target, packaging, widescreen, controls, fixes and other features). It is a decision ledger, not a source audit. Read the feature-specific notes before changing a feature.
