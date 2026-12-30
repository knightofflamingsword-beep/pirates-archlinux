# Governor O44 — Instructor duel label UTF-8 migration

## Scope and baseline

- Repository: `knightofflamingsword-beep/pirates-archlinux`
- Implementation baseline: `ebd8bb9767d6d44934faae91ae3205a4ab5ef91b`
- Audit baseline: `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`
- Operation: O44 only — the original `g_textFormatter.SetText("Instructor")` in `ShowGovernorFencingMasterOffer(CityStats&)`.
- Consumer: the immediately following production `Duel(DST_GardenPool, ...)` call.

## Source and consumer boundary

The original O44 operation executes only after the user selects the fencing-master practice choice. The existing sequence before it remains unchanged: `GF_Practice` is set, mansion sounds are stopped, and the camera is popped. The label is then written to `g_strBuffer`; the production `Duel` call synchronously consumes that buffer as its opponent label. After the call, the existing result handling, camera restoration, governor scene sounds/music, and flag cleanup remain unchanged.

O44 is not a Governor dialogue. The migration does not add a message box, `WordWrap`, a chain wrap, a scene action, or any other presentation boundary. `TownUtf8Chain::Publish()` copies the finished label to the existing global buffer immediately before the unchanged `Duel` call.

## Locale and fallback behavior

- Russian, non-Pirate-Day Modern path: use the same gate already computed by C07, `g_textFormatter.m_language == LANGUAGE_RUSSIAN && !g_bTalkLikeAPirateDay`. Stage the original `"Instructor"` literal with `TownUtf8Chain::SetLiteral` and publish it. The Russian catalogue value is `Инструктор` (UTF-8).
- Non-Russian Modern path: retain the original `g_textFormatter.SetText("Instructor")` call and CP legacy behavior.
- Russian Pirate-Day path: retain the original legacy `SetText` behavior.
- Matching build: retain the original direct `SetText` operation.

The typed operation records exactly one fallback callback: `g_textFormatter.SetText("Instructor")`. A failed UTF-8 stage or publication replays only that text operation. The callback contains no camera, audio, `GF_Practice`, `Duel`, result-handling, or scene-transition work. It cannot repeat any of those effects.

## Production-linked tests

The tests extend the existing Governor formatter target and the already registered `c07_condition_and_choice` scenario; no CMake test registration was needed.

The harness selects the real fencing-master practice choice through `GovernorTestRunFencingMasterOffer`, executes the production `ShowGovernorFencingMasterOffer` code, and captures the actual `g_strBuffer` at entry to the test `Duel` consumer. It covers:

- Exact Russian UTF-8 output (`Инструктор`) and UTF-8 validity.
- Non-Russian legacy output.
- Russian Pirate-Day legacy output.
- Injected invalid UTF-8 at O44 and complete single-operation legacy fallback.
- Exactly one Duel call, original stage, pointer/null arguments, crew/level/villain/captain arguments, and flags visible at the consumer.
- One original offer animation/message box/screen flash/speech cleanup, one mansion-sound stop, one camera pop/restore, one governor-sound/music restart, and final practice/lost-duel flag cleanup.

The failure injection uses the existing test-only `PIRATES_FORMATTER_PACKAGE_3E_GOVERNOR_TESTING` seam and a dedicated O44 failure value. It does not affect O42/O43 formatter failures.

## Limitations

The test links the production Governor code and reaches the real O44 call site, but replaces the engine's `Duel` implementation with a test stub that observes the label and arguments. Camera/audio/scene boundaries are likewise recorded by test stubs. This proves the buffer content and call contract, not visual presentation or a live fencing duel in the game engine.

O44 was merged in PR #178 at 273145ca92f67d6f0b2400cade5f34e6ab8d996d. Final workflow #52458425730 passed both Python and Linux/Arch jobs. O36 and its implementation/tests remain separately scoped; O44 is included in the current Governor ledger.

## Merge status

Merged in PR #178 at 273145ca92f67d6f0b2400cade5f34e6ab8d996d. Final workflow #52458425730 passed both Python and Linux/Arch jobs. O44 is included in the current Governor ledger.
