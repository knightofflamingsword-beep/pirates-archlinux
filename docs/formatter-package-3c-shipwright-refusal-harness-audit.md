# Formatter Package 3C — non-Headless Shipwright refusal test harness

**Status:** Focused read-only harness analysis complete; recommended test seam documented  
**Source baseline:** `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`  
**Scope:** Determine how to cover the pirate-haven refusal at the start of `Shipwright::Run()` without invoking the full shipyard renderer.  
**Method:** Static source and existing test-target inspection only. No code was changed, compiled or executed.

## Decision

A dedicated refusal test must compile the real `Shipwright.cpp` with:

- `PIRATES_MODERN` defined, so the pirate-haven refusal code exists;
- **`PIRATES_FORMATTER_PACKAGE_3A_TEST` not defined**, so `FormatterPackage3A::Headless == false` and the refusal branch is not removed by `if constexpr`.

However, simply removing the current headless-test macro from the existing Package 3A target is **not a viable test strategy**. With `Headless == false`, the normal `Shipwright` constructor enters `Open()`, loads and attaches the shipyard models, changes screen/light/water state, then invokes `Run()` automatically. The refusal is checked only after the beginning of `Run()` has already allocated the ship icon. This would turn a text test into a renderer/scene initialization test.

**Recommended design:** extract the pirate-haven refusal decision and MessageBox publication from `Shipwright::Run()` into a small production helper, and expose a narrow test-only wrapper for that helper. The focused test calls the helper directly with a null/no-op scene callback. It must not construct a `Shipwright` object or call the full interactive `Run()`.

The production `Run()` path continues to call the same helper under `if constexpr (!FormatterPackage3A::Headless)`, passing `DrawShipwrightScene`; it returns immediately when the helper reports that a refusal was shown.

## Why a macro toggle alone is wrong

### The compile-time gate

`src/core/FormatterPackage3ATestHooks.h` defines:

- `Headless = true` when `PIRATES_FORMATTER_PACKAGE_3A_TEST` is defined;
- `Headless = false` otherwise.

The pirate-haven refusal in `Shipwright.cpp` is inside `#ifdef PIRATES_MODERN` and `if constexpr (!FormatterPackage3A::Headless)`. The existing `formatter_package_3a_check` target defines both `PIRATES_MODERN` and `PIRATES_FORMATTER_PACKAGE_3A_TEST`, so the refusal block is compile-time discarded. Its existing Shipwright tests do not cover this branch.

### What Headless=false changes

The current constructor has two materially different paths:

- With Headless true, it initializes a test listener and null UI/model members and does not enter the scene.
- With Headless false, it creates `FxWidgetManager` and `FInterface`, calls `Open()`, calls `Run()` synchronously, then destroys the UI objects. The destructor calls `Close()`.

`Open()` is far outside the text-test boundary: it touches `g_pWater`, fonts, screen state, time of day, world lighting, the shadow manager, character/crew models, shipyard assets, dummy effects and the player's fleet model clones.

Even if the constructor were bypassed, `Run()` creates a real `SceneAspectCapScope` and loads `mapShipIcon01.nif` before reaching the refusal check. If the refusal does not match, it proceeds to the interactive infinite UI loop. Therefore a second target that merely omits the test macro is not a headless refusal test.

## Minimal production seam

Extract the current block into a helper with an explicit city index and a MessageBox scene callback, for example:

```cpp
static bool ShowPirateHavenRefusal(int cityIndex, MessageBoxSceneFn drawScene)
{
    if (!g_bPirateHavenRelations || g_cityStats[cityIndex].nation != NAT_Pirate) {
        return false;
    }

    const char* refusal = NULL;
    if (g_player.favorWithNations[NAT_Pirate] < HAVEN_HOSTILE_FAVOR_BELOW) {
        refusal = g_textPirateHunter;
    } else if (HasHavenCaptainGrudge(cityIndex)) {
        refusal = g_textCaptainGrudge;
    }

    if (refusal == NULL) {
        return false;
    }

    g_textFormatter.SetText(refusal);
    WordWrap(48, 0);
    ShowMessageBox(g_hudWidth / 16, g_hudHeight / 16, "", 0, MESSAGE_BOX_NO_TIMEOUT,
                   drawScene, NULL, -1, false, false);
    return true;
}
```

Production `Run()` retains the existing compile-time gate and calls:

```cpp
if constexpr (!FormatterPackage3A::Headless) {
    if (ShowPirateHavenRefusal(m_cityIndex, DrawShipwrightScene)) {
        return;
    }
}
```

Under a dedicated `PIRATES_SHIPWRIGHT_REFUSAL_TESTING` definition, provide a narrow wrapper in the same translation unit:

```cpp
bool TestShipwrightPirateHavenRefusal(int cityIndex)
{
    return ShowPirateHavenRefusal(cityIndex, NULL);
}
```

The wrapper invokes exactly the same production helper but does not construct `Shipwright`, call `Open()`, allocate a scene model or enter `Run()`. The test target omits `PIRATES_FORMATTER_PACKAGE_3A_TEST`, so a compile-time assertion can confirm `FormatterPackage3A::Headless == false` in this separate target.

The sketch above describes the boundary, not a patch: exact declaration placement and naming are implementation details for the later approved implementation phase.

## Test target and real dependencies

Add a distinct target, e.g. `formatter_package_3c_shipwright_refusal_check`, rather than modifying the existing Package 3A target.

| Component | Treatment | Purpose |
|---|---|---|
| `Shipwright.cpp` | Real production TU; Headless=false | Owns the extracted helper and the production Run callsite. |
| `Challenge.cpp` | Prefer real source | Supplies `g_bPirateHavenRelations`, the exact refusal literals and the real `HasHavenCaptainGrudge()` predicate. |
| Game state globals | Real `GameState.cpp` where required, or narrow state definitions consistent with existing targets | Provide `g_cityStats`, `g_player`, `g_topPirates` and the fixture state. |
| `TextFormat.cpp`, `StringTable.cpp`, `IniFile.cpp`, `TextFile.cpp` | Real production sources | Exercise the actual legacy formatter and configured Russian catalogue behavior. |
| `TextWrap.cpp` | Real production source | Assert the exact post-wrap bytes passed to MessageBox. |
| `ShowMessageBox` | Narrow test stub | Capture coordinates/options and the final `g_strBuffer`; do not call the scene callback. |
| Scene callback | Pass null through the test-only wrapper | No draw callback is executed or claimed. |
| Renderer, model, water, FX widget, camera, light and audio services | Do not link for this helper test | They are not part of the refusal decision or formatted text. |

Use `-ffunction-sections -fdata-sections` and `-Wl,--gc-sections`, as in existing focused test targets, so the unused Shipwright constructor, `Open()`, `Close()`, full `Run()` loop and drawing functions do not force their unrelated runtime dependencies into the helper test. The exact final link closure still needs to be confirmed by the real build when implementation is authorized; this source audit does not claim that the proposed target already compiles.

The real `Challenge.cpp` is preferable to stubbing `HasHavenCaptainGrudge()`: its implementation scans the resident top-pirate slots and tests `TPF_PlayerGotTreasure`. This gives the grudge case a real producer/state predicate. Section-level garbage collection should discard unrelated Challenge functions, but that expectation must be verified in the later build.

## Required scenarios

At minimum, run each case as a separate test process or reset all relevant globals between cases:

1. **Pirate hunter priority:** pirate-haven relations enabled, city nation Pirate, favour below `HAVEN_HOSTILE_FAVOR_BELOW`. Assert exact `g_textPirateHunter` text after `WordWrap(48, 0)`, one MessageBox call, and no need to consult the grudge predicate (the source uses `else if`).
2. **Resident captain grudge:** pirate-haven relations enabled, Pirate city, favour exactly at the hostile threshold or higher, resident top pirate has `TPF_PlayerGotTreasure`. Assert `g_textCaptainGrudge`, one MessageBox call.
3. **No grudge:** same non-hostile conditions, but resident pirate does not hold the treasure flag. Assert helper returns false and MessageBox is not called.
4. **Relations disabled:** pirate city and hostile favour, but `g_bPirateHavenRelations == false`. Assert no refusal.
5. **Wrong city nation:** relations enabled and hostile Pirate favour, but the city's nation is not Pirate. Assert no refusal.
6. **Pirate-hunter priority over grudge:** also set the resident pirate's treasure flag in scenario 1; assert PirateHunter remains the selected phrase.

For the positive scenarios, assert exact captured UTF-8/ASCII bytes after the real `WordWrap(48, 0)`, not only substring presence. Assert the MessageBox coordinates and non-timeout/choice parameters are preserved. The callback must remain null in the helper-only fixture; visual scene rendering is explicitly out of scope.

A small source-contract test should additionally verify that production `Shipwright::Run()` invokes the extracted helper only inside `if constexpr (!FormatterPackage3A::Headless)` and returns before the pad legend and main interaction loop when it reports a refusal. This covers the callsite wiring that the direct helper test does not execute.

## What this test would and would not prove

It would prove:
- the real Shipwright refusal conditions and priority;
- the real `HasHavenCaptainGrudge()` state predicate;
- the exact refusal literal selected;
- the production formatter and WordWrap output at the MessageBox boundary;
- the separate test target compiles with Headless=false;
- the production callsite retains the compile-time guard and early return, via source-contract assertion.

It would not prove:
- that the full Shipwright constructor/Open/Close path works;
- that the shipyard scene or models load;
- camera, water, lighting, widgets, input, audio, animation or rendering behavior;
- the full interactive `Shipwright::Run()` loop;
- that the proposed target links successfully until it is actually built.

## Evidence and source blob SHAs

All source files below were inspected at baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.

| File | Blob SHA | Relevant evidence |
|---|---|---|
| `src/core/FormatterPackage3ATestHooks.h` | `94aaef21fc29c9b336ad5360240b0dc21fb844f6` | `PIRATES_FORMATTER_PACKAGE_3A_TEST` controls Headless (lines 1–26) |
| `src/town/Shipwright.cpp` | `70dc8a18faf852b45a53d7f339572a70bc18a8d0` | Scene-scope aliases 53–65; constructor 287–330; destructor 332–340; Open 342–420; Run refusal gate 463–497 |
| `src/town/Shipwright.h` | `54854481902f67dcdb2d72942d65caf77cf512ec` | Constructor, public Run and `m_cityIndex` / `m_upgrade` fields |
| `src/game/Challenge.cpp` | `edf4bdf197d9ff6829d8379be0da747a17abef47` | Pirate-haven flag and refusal literal definitions 14–43; `HasHavenCaptainGrudge` 283–293 |
| `src/game/Challenge.h` | `ad8d9b063d438033ee30f949cc7abbebac8ba03a` | Relation constants and helper declaration 34–42, 188–208 |
| `linux/tests/CMakeLists.txt` | `4ecc8de151f66ff603f1b9fe03501c57fa775f33` | Existing Package 3A target and test macro 210–268 |
| `linux/tests/formatter_package_3a_test_support.cpp` | `8d52f5c9a68a29b1da28e9524908d40d245ad9a3` | Existing headless support precedent and test globals |

## Disposition

The dedicated non-Headless Shipwright refusal harness has a concrete source-based design: **do not switch the existing Package 3A target to Headless=false; create a separate Headless=false target that calls an extracted production refusal helper through a test-only wrapper, without constructing Shipwright or invoking the full Run loop.**

This resolves the harness-design question on paper. The helper extraction, wrapper, target and scenarios are not implemented or compiled. No runtime or link-closure claim is made. Russian refusal translations are deferred outside the UTF-8 migration; preserve the current English-source fallback. Translation can be reviewed separately after the technical migration.
