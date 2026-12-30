# Governor O69 — Fiance duel-label UTF-8 migration

## Scope and baseline

- Repository: `knightofflamingsword-beep/pirates-archlinux`
- Implementation baseline: `ebd8bb9767d6d44934faae91ae3205a4ab5ef91b`
- Audit baseline: `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`
- Operation: O69 only — the original `g_textFormatter.SetText("Fiance")` in `RunGovernorSuitorDuel`.
- Consumer: the immediately following `Duel(DST_GardenFountain, ...)` call.

## Source and consumer boundary

O69 is a duel-opponent label, not a dialogue. The existing accepted-choice path still performs its original wait box, screen-state pop, landscape-streaming update, mansion-sound stop and camera pop before writing the label. The production `Duel` call then consumes `g_strBuffer` synchronously.

The migration adds no wrapping, message box, animation, camera/audio operation, gameplay state change or scene transition. It publishes the complete label immediately before the unchanged Duel call. C10 invitation and C11 loss-response chains remain separate.

## Locale and fallback behavior

- Russian, non-Pirate-Day Modern: stage the ASCII source literal `Fiance` through `TownUtf8Chain::SetLiteral`; the Russian catalogue entry resolves to `Жених` (UTF-8, source hash `AAEC3AC6`).
- Other Modern languages: retain the original synchronous legacy `SetText("Fiance")`.
- Russian Pirate Day: retain the original legacy formatter path.
- Matching build: retain the original direct `SetText("Fiance")`.
- UTF-8 staging/publication failure: replay only the original `SetText("Fiance")` operation.

The fallback callback contains no Duel, scene, camera, audio, RNG or gameplay work.

## Production-linked tests

The existing `formatter_package_3e_governor_check` target exercises the real `RunGovernorSuitorDuel` path and captures `g_strBuffer` at the test Duel consumer boundary. Four CTest cases cover:

- Exact Russian UTF-8 label `Жених`.
- Non-Russian legacy behavior.
- Russian Pirate-Day legacy behavior.
- Injected O69-only invalid UTF-8 and single-operation legacy fallback.

The scenarios also retain the existing C10 accepted-duel assertions for the original invitation/wait boxes, Duel stage/nation, scene event order, screen/streaming/camera/audio calls, event log, romance/favor progression and sound cleanup. The existing C10/C11 source-contract test now protects O69's independent formatter/publication boundary.

## Limitations

The harness links the production Governor code and observes the label and Duel arguments through a test Duel stub. Engine-side fencing, rendering and the live interactive scene are not executed. No visual or full in-game duel parity is claimed.

C10 and C11 remain outside this O69 change. O69 was merged in PR #182 at 43de07331163937c0d965b19da50e1947bdefef5; final workflow #52461348639 passed both Python and Linux/Arch jobs.

## Merge status

Merged in PR #182 at 43de07331163937c0d965b19da50e1947bdefef5. Final workflow #52461348639 passed both Python and Linux/Arch jobs. O69 is included in the current Governor ledger.
