# Formatter Package 3C — scene-helper linkage decision for the test harness

**Status:** Focused read-only harness analysis complete; recommended linkage strategy recorded  
**Source baseline:** `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`  
**Scope:** Decide how a future Package 3C production-linked formatter test should satisfy the scene helper symbols used by the real `TownLeaders.cpp` translation unit.  
**Method:** Static source and existing test-harness inspection. No code was compiled or executed for this decision.

## Decision

For the L1–L7 formatter scenarios, compile the **real `src/town/TownLeaders.cpp`**, but provide **narrow test-only stubs** for the scene entry/update/exit functions. Do **not** compile `TownScene.cpp` or `PirateCaptainEncounter.cpp` into this formatter-only test target.

This keeps the caller's actual control flow, formatter calls, wrapping, cooldown mutations and MessageBox text observable, without importing unrelated 3D scene setup, assets, camera, light, animation drawing and audio dependencies.

The stubs must not be empty no-ops in every respect: the pirate-captain refusal scenarios L4/L5 require a non-null test `g_spPirateCaptain` because `PirateCaptainSays()` dereferences it before showing the MessageBox.

## Why the real scene translation units are the wrong boundary

### Town leader scene

`TownLeaders.cpp` calls:

- `BeginLeaderScene(cityIndex, false)` and `EndLeaderScene()` in the mayor, abbot and Indian-chief entry paths;
- `UpdateLeaderScene(g_leaderSceneAnimation)` through the local `DrawLeaderScene` callback passed to `ShowMessageBox`.

The definitions are in `TownScene.cpp`. That file is not a small text adapter: it creates `SceneModel` instances, loads interface textures and character models, changes screen state and world lighting, and updates/draws the models and camera. Its include/dependency surface includes Gamebryo texture/model types, camera/render/HUD helpers, interface textures, model setup and crew-model support.

### Pirate-captain scene

`SpeakToPirateCaptain()` always calls `BeginPirateCaptainScene(cityIndex, captain - 1)`. The message box receives `DrawPirateCaptainScene` as its draw callback, then the function calls `EndPirateCaptainScene()`.

These functions are defined in `PirateCaptainEncounter.cpp`. Its Begin/Draw/End implementation creates the room, captain and player models, loads backdrop and candle assets, attaches dummy effects, dresses the player, configures a camera and lights, changes screen state, advances animation and may play sounds. That is scene/render behavior, not part of the formatter assertions.

Linking both scene TUs would widen a focused text integration target into a renderer/asset/animation integration target. It would also make a text test depend on real assets and engine scene services that its assertions do not exercise.

## Critical pirate-captain stub contract

A stub `BeginPirateCaptainScene()` that does nothing is **incorrect** for L4/L5.

The production call chain is:

1. `SpeakToPirateCaptain()` finds no active captain (`captain == -1`) and calls `BeginPirateCaptainScene(cityIndex, captain - 1)`, therefore passing a negative captain selector.
2. The refusal branch calls local `PirateCaptainSays()`.
3. `PirateCaptainSays()` wraps the text, sets `g_pirateCaptainNextAnimation`, then evaluates `g_spPirateCaptain->GetAnimationDuration(g_pirateCaptainAnimation)` before it reaches `ShowMessageBox`.
4. A null `g_spPirateCaptain` therefore crashes before the test can capture the refusal text.

A sufficient headless stub contract is:

- Define the PirateCaptainEncounter globals used by the caller: `g_spPirateCaptain`, `g_pirateCaptainNextAnimation`, `g_pirateCaptainAnimation`, and `g_pirateCaptainAnimationMs` with the `PIRATES_MODERN` type.
- `BeginPirateCaptainScene` records the requested city/captain, sets the same initial animation flags as the production entry (idle animation, no queued animation, zero initial animation time), and creates a non-null test-owned `SceneModel` object.
- `DrawPirateCaptainScene` is a no-op callback. The MessageBox test boundary captures `g_strBuffer` at entry and returns the scripted result; it need not draw a frame.
- `EndPirateCaptainScene` records the close and clears `g_spPirateCaptain`, releasing the test object.
- Because `SceneModel::GetAnimationDuration(0)` is inline and calls the non-virtual `SceneModel::GetAnimation(0)`, the test support can provide a narrow `SceneModel::GetAnimation(int)` definition returning `NULL`, plus the same minimal test-only `SceneModel` destructor pattern already used by Package 3A support. This makes the animation duration deterministic (zero) without loading a model. Animation timing itself is outside this text test's assertions and must be explicitly excluded from claimed coverage.

For the leader scene, provide and record:
- `BeginLeaderScene(cityIndex, false)`;
- `UpdateLeaderScene(animation)` as a no-op callback target;
- `EndLeaderScene()`.

The scene stubs should record balanced Begin/End calls and the inputs for test diagnostics. They should not pretend to verify real screen-stack, camera, light, model or audio behavior.

## MessageBox boundary

`ShowLeaderBox` passes `DrawLeaderScene`, and `ShowPirateCaptainBox` passes `DrawPirateCaptainScene`, as scene callbacks to `ShowMessageBox`. Those callback symbols must exist even when the test MessageBox stub does not call them. The `DrawLeaderScene` function in the real `TownLeaders.cpp` calls `UpdateLeaderScene`, so that symbol must be stubbed too.

The proposed scenarios assert text **at MessageBox entry**, after the caller's explicit `WordWrap` where present. The test must not claim visual parity, actual scene animation, camera/light restoration or the real MessageBox's internal wrapping when it only captures the input buffer.

## Existing test architecture supports this approach

At this baseline, `linux/tests/CMakeLists.txt` already uses production-linked focused targets with external headless boundaries:

- `townmenu_visit_utf8_check` compiles the real `TownMenu.cpp` and the real formatter/wrapping sources, while supplying a separate `townmenu_visit_stubs.cpp` for the engine/render/audio/world boundaries.
- `formatter_package_3a_check` compiles the real `TradeScreen.cpp`, `Shipwright.cpp`, formatter and wrapping sources, while using dedicated test-support files for drawing, input, sound and asset boundaries.
- These targets use `-ffunction-sections -fdata-sections` with `-Wl,--gc-sections`, allowing uncalled production functions in the same translation unit to be discarded instead of dragging unrelated dependencies into the test.

Package 3A test support already defines a minimal `SceneModel::~SceneModel()` specifically to emit the class vtable without linking the renderer. That is useful precedent, but it is not by itself enough for L4/L5: those paths need the non-null test object and the `GetAnimation()` stub described above.

## Recommended compiled and stubbed boundary

| Component | Harness treatment | Reason |
|---|---|---|
| `TownLeaders.cpp` | Compile real production TU | The formatter caller, branch predicates, wrapping and gameplay state changes are under test. |
| `TextFormat.cpp`, `StringTable.cpp`, `IniFile.cpp`, `TextFile.cpp` | Compile real production sources | Exercise the actual formatter, token and Russian catalogue behavior. |
| `TextWrap.cpp` | Compile real production source | Assert exact post-wrap MessageBox-entry text. |
| `TownScene.cpp` | Stub only Begin/Update/End functions | Scene rendering, assets and lights are outside this test's contract. |
| `PirateCaptainEncounter.cpp` | Stub Begin/Draw/End and its globals | Real scene is unrelated; its non-null model precondition must be emulated safely. |
| `SceneModel` | Minimal test object; stub destructor and `GetAnimation()` | Satisfy the one inline animation-duration read without loading/owning a renderer model. |
| `ShowMessageBox` / message-picture / audio / map boundaries | Narrow scripted stubs | Capture final caller text and return controlled choices; do not claim actual UI/audio/scene behavior. |

Use the repository's existing CMake conventions for include paths, feature definitions, function/data sections, linker garbage collection and test labels. The exact final list of unrelated external stubs must be established when the test target is implemented; this audit does not attempt to invent every unresolved symbol in advance.

## Coverage limits

This decision supports the proposed L1–L7 text/caller scenarios. It does **not** cover:
- rendering, assets, animation fidelity, scene camera or light restoration;
- actual MessageBox frame rendering or user input;
- audio playback;
- daughter-scene behavior in `ReceiveGiftFromDaughter`, which is not part of L1–L7;
- the separate dedicated non-Headless Shipwright target.

The test should still assert the L1–L7 production caller conditions, exact wrapped text at the MessageBox boundary, expected cooldown/refusal outcomes, and balanced calls to the stubbed scene entry/exit functions. Do not treat those counters as proof that the real scene implementation works.

## Evidence and source blob SHAs

All files below were inspected at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.

| File | Blob SHA | Relevant lines |
|---|---|---|
| `src/town/TownLeaders.cpp` | `0b486cbafff30e198d44f437a6039ffbb4c4bf42` | 82–85, 130–143, 150–220, 223–291, 308–488 |
| `src/town/TownLeaders.h` | `40d21b95371baf7ae9856b67bd2132ff4aed0897` | 1–24 |
| `src/town/TownScene.cpp` | `dfdc094b47871dd024deca3f8b4fcb906b4eaa3a` | 1–415; Begin 96, Update 280, End 395 |
| `src/town/TownScene.h` | `1775416f2eca8121ca1798ea4f31a306e383c09d` | 21–59 |
| `src/scene/PirateCaptainEncounter.cpp` | `20d71264d25e6aa4bf3b7827292b001f5ffa5d34` | Begin 97, Draw 153, End 208 |
| `src/scene/PirateCaptainEncounter.h` | `1a1081eb81e575d5681f8d89aff7e1f2a61938c6` | 11–49 |
| `src/render/SceneModel.h` | `c4ae69b6d7b101125861fbcb88fd4e52cf806906` | 146–181, 440–447 |
| `linux/tests/CMakeLists.txt` | `4ecc8de151f66ff603f1b9fe03501c57fa775f33` | existing TownMenu and Package 3A focused targets |
| `linux/tests/formatter_package_3a_test_support.cpp` | `8d52f5c9a68a29b1da28e9524908d40d245ad9a3` | 50–72, 75–82 |
| `linux/tests/townmenu_visit_stubs.cpp` | `9bbe765fc550023864523f567c9bed75fb0c873c` | 1–25 and the dedicated test-boundary stubs |
| `.github/workflows/ci.yml` | `898aedc302a6da39df03210649d44fc4d1921dcd` | native CTest build and execution path |

## Disposition

**Harness decision resolved:** use narrow scene stubs and a valid non-null fake captain model; do not link the two real scene translation units into the Package 3C formatter-only target.

This is a source-based harness design decision, **not a tested implementation**. No CMake target or stub was created, no build/test was run, and no runtime or visual behavior is claimed. The separate Shipwright non-Headless test target remains a separate open decision.
