# formatter-package-1-inventory.md

## 0. Baseline and method

| Item | Value |
|---|---|
| Repository | `knightofflamingsword-beep/pirates-archlinux` |
| `main` commit analysed | **`f5ee0c5a000a922c2d6a4d9f387b8c30fa2cca3d`** ("fix: complete Russian UTF-8 name-table import", merge of PR #111, 2026-12-24T15:09:42Z) |
| `resources` submodule pin | **`9670b872380232611887a65837e1841314b07fe7`** (gitlink at `main`, type `commit`) |
| Merged work accounted for | #104 (`971694da`), #107 (`12723895`), #109 (`6915e39e`), #111 (`f5ee0c5a`) |
| Scope | Linux/Arch only; Windows input/IME/ACP out of scope (#110) |

Method: full-tree scan of `src/` for the formatter receiver `g_textFormatter.{SetText,AppendText,SetTextArgs,AppendTextArgs}` (the only receiver used for formatting; `name`/`m_pText`/`spTip` matches are widget `SetText`, not the formatter). Each call site resolved to its containing function and full argument span via balanced-paren extraction. `docs/utf8-migration-audit.md` §20.1/§20.2/§21.1 used as the ledger; older sections treated as historical and re-verified against source.

**Verified global formatter count at `f5ee0c5`: 1,431 `g_textFormatter.SetText/AppendText` call sites across 64 files.** (The audit's "1,430 / 65 files" was at `12723895`; #109/#111 added one site in `game/NameTables.cpp` and the file set shifted by one. No external direct caller of `TextFormatter::FormatV` exists; `String::FormatV` in `core/String.cpp` is a different, printf-style API and is not part of this migration.)

## 1. Package 1 scope — verified file set

The audit (§21.1) defines Formatter 1 as "Options/main/pause/log chrome, message-box button, HUD paused/save probe, gamepad reconnect, startup dialogs, literal-only Load/Save labels" (~157). Verified against current source, this maps to **9 files / 159 call sites**, of which **146 are migratable in Package 1** and **13 must remain on the legacy path** (save entanglement or shared cross-package chrome).

| File | Total sites | Migratable | Keep-legacy | Dominant character |
|---|---:|---:|---:|---|
| `menu/OptionsMenu.cpp` | 118 | 114 | 4 | literals + 1 list + 1 markup; 4 save-description |
| `menu/MainMenu.cpp` | 4 | 4 | 0 | literals (menu lists) |
| `menu/PauseMenu.cpp` | 4 | 0 | 4 | shared cross-package chrome (frozen) |
| `ui/LogScreen.cpp` | 7 | 7 | 0 | literals + `@NATIONALITY`/`@PAUSEMENU` list |
| `ui/MessageBox.cpp` | 1 | 1 | 0 | literal "Continue" (shared helper) |
| `render/HudDraw.cpp` | 2 | 1 | 1 | "Paused" literal; save-probe key |
| `platform/Gamepad.cpp` | 6 | 6 | 0 | literals + `@NUM` + `<A>` markup |
| `platform/WinMain.cpp` | 4 | 4 | 0 | startup literals (2 active on Linux Modern) |
| `menu/LoadSaveMenu.cpp` | 13 | 9 | 4 | literal labels; save name/key/detail |
| **Total** | **159** | **146** | **13** | |

### Whole-file exclusions (NOT Package 1)

| File | Sites | Reason |
|---|---:|---|
| `sailing/OverworldHud.cpp` | 18 | Single cohesive `OverworldHudDraw` mixing literals/numbers with **NameRecord tokens** `@TOP10`, `@EVILNAME`, `@NPCNAME`, `@RELATIVE` and the quest tracker. Requires the Package 2 `NameRecord→UTF-8` bridge; splitting the function would violate whole-file ownership. Assign to Package 2 / sailing HUD. |
| `menu/IntroScene.cpp` | 6 | Interactive intro-tavern **narrative dialogue** (`@PCNAME`, `@NATIONALITY`), not startup chrome. Belongs with the deferred narrative/quest text. |

Also explicitly out (per task): `game/SaveGame.cpp` description serialization/parsing, `game/EventLog.cpp` main pipeline (148), `quest/*`, `town/*` (Package 3), combat/minigame (`battle/*`, `duel/*`, `dance/*`, `land/*`, `sneak/*`), Package 2 info screens (`ui/CareerScreen.cpp`, `StatusScreen.cpp`, `FleetStatusScreen.cpp`, `MapScreen.cpp`, `RetirementScreen.cpp`, `HallOfFame.cpp`), `menu/NewGame.cpp` name entry.

## 2. Entry-point mapping (current Modern API)

Verified in `core/TextFormat.h` / `core/TextFormat.cpp`:

| Call category | Entry point | Notes |
|---|---|---|
| Literal-only (no `@`) | `FormatUtf8Literal(std::string_view, Utf8Text*)` | Rejects any `m_tokenPrefix` ('@'); hashes source bytes with signed `hash*33+byte`; `LookupUtf8`. `TextFormat.cpp:420`. |
| Number substitution (`@NUM`) | `FormatUtf8(src, {Utf8FormatArgument::Number(int)}, out)` | `TextFormat.cpp:507`. |
| List-index token (`@PAUSEMENU`, `@NATIONALITY`, `@SAVEGAME_SLOT`, `@MONTH`) | `FormatUtf8(src, {Utf8FormatArgument::ListIndex(i)}, out)` | List values decoded from legacy code page via `appendLegacyListValue` (`TextFormat.cpp:587`). |
| Name token (`@TOP10`, `@NPCNAME`, …) | `FormatUtf8(... Utf8FormatArgument::Name(text,gender,plural))` | **Package 2** — needs the CP1251→UTF-8 NameRecord bridge; not in Package 1. |
| Dynamic translated fragment | `FormatUtf8(... Utf8FormatArgument::String(Utf8Text))` | Only when the fragment is already validated UTF-8; legacy-byte passthroughs stay legacy. |
| Markup / pad glyphs (`<A>`, `<B>`) | `FormatUtf8Literal` (ASCII source) | Markup parsed downstream by `FFont::ParseMarkup`/`ParsePadButtonTag`; survives UTF-8. Verify parity (Analyst 3). |

**Renderer prerequisite (verified, shared):** `DrawHudText` (`render/HudDraw.cpp:205`) takes `const char*` and routes through `WrapText`/`CreateFontText`/`FxText`. Encoding is auto-selected by `FFont::UsesUtf8Text` (`ui/FFont.cpp:146`): Unicode font → always UTF-8; legacy `.fnt` → UTF-8 iff the text has a byte ≥ 0x80 **and** is valid UTF-8. ASCII literals render identically on either path; Russian UTF-8 takes the UTF-8 path; legacy CP1251 Russian fails UTF-8 validation and stays on the byte path. `ui/FxText.cpp` and `core/TextWrap.cpp` are code-point-aware (13 / 50 UTF-8 references). **Consequence:** the low-risk migration pattern is `FormatUtf8* → bounded copy of UTF-8 bytes into g_strBuffer → existing DrawHudText/MeasureTextScaled`, with no renderer interface change. The `m_output = g_strBuffer` wiring is set once in `platform/WinMain.cpp:1190-1192`.

## 3. Complete inventory (exact call sites)

Category key: **LIT** literal-only · **NUM** number · **LIST** list-index · **MARKUP** pad-glyph literal · **SAVE** save-key/description (keep legacy) · **SHARED** frozen cross-package chrome (keep legacy).

### 3.1 `menu/OptionsMenu.cpp` — 118 (Group A)

`SetOptionLabel(int row)` (def L435; exported in OptionsMenu.h but called only within OptionsMenu.cpp at L850/L1364) — **77 LIT**, one `SetText` per option row:
L439, 442, 445, 448, 451, 455, 458, 461, 465, 468, 472, 475, 478, 481, 484, 488, 492, 495, 498, 501, 504, 507, 510, 514, 518, 521, 524, 527, **531** (conditional literal: WASD/Vim/Numpad), 535, 538, **541** (conditional literal: Ship Hails), 547, 550, 553, 556, 559, 562, 565, 568, 571, 574, 577, 580, 583, 586, 589, 592, 595, 598, 601, 604, 607, 610, 613, 616, 619, 622, 625, 628, 631, 634, 637, 640, 643, 647, 651, 655, 658, 662, 664, 668, 671, 674, 677, 680, 683. All are string literals (two are ternaries between literals). Output consumed via `g_strBuffer` by `MeasureOptionRows`/`ApplyOptionRows` (file-local).

`DrawOptionValue(int row,…)` (def L723) — **8 LIT**:
| Line | Argument | Note |
|---|---|---|
| 732 | "Not Supported" | literal |
| 738 | "Default" | literal |
| 748 | `s_windowModeNames[g_windowModeSetting]` | file-local ASCII array (def L98) |
| 759 | `GetTextureFilteringName(...)` | ASCII helper in `render/Renderer.cpp:199` (do not edit) |
| 763 | `GetAntialiasingName()` | `render/Renderer.cpp:107` |
| 767 | `GetFrameRateLimitName(...)` | `render/FramePacing.cpp` (decl FramePacing.h:20) |
| 772 | `GetHeadphoneAudioName(...)` | `audio/AudioDriver.cpp:18` |
| 800 | `value` | ternary of literals ("Every Attack"/"Sacking Towns"/"Never"/"8 Times"/…) |

`ApplyOptionRows` — **4**:
| Line | API | Argument | Category |
|---|---|---|---|
| 1110 | SetText | resolution-switch warning literal | LIT |
| 1114 | AppendText | `ChoosePrompt("\n\nPress Escape…", "\n\nPress <B>…")` | MARKUP (shared helper, see §5) |
| 1117 | AppendText | "\n\nPress Escape to reject the change.\n" | LIT |
| 1125 | SetText | "Do you wish to use these settings?\n Yes\n No\n" | LIT |

`RunOptionsPage` — **20** (16 migratable + 4 SAVE):
| Line | Argument | Category |
|---|---|---|
| 1335 | `"@PAUSEMENU", PMP_Options` | LIST |
| 1634 / 1678 / 1730 / 1757 / 1835 / 1885 | "Select the …\n" | LIT ×6 |
| 1667 / 1715 / 1744 / 1772 / 1853 / 1872 | "You must restart the game…\n" | LIT ×6 |
| 1959 | "Gameplay Fixes (Off: as the original)\n" | LIT |
| 1983 | divide-plunder/retire warning | LIT |
| 1999 | "Are you sure you want to quit?\n Yes \n No\n" | LIT |
| **2017** | "quit" → `SaveGame(g_strBuffer,…)` | **SAVE — keep legacy** |
| **2021** | "quit" → `quitSave` | **SAVE — keep legacy** |
| **2024** | "arrival" → `CopySavedGame(...)` | **SAVE — keep legacy** |
| **2027** | "battle" → `CopySavedGame(...)` | **SAVE — keep legacy** |

`RunSailsAndFlagsPage` — **9 LIT**: L2217, 2225, 2256, 2322, 2328, 2334, 2340, 2346, 2353.

### 3.2 `menu/MainMenu.cpp` — 4 LIT (Group B)
| Line | Function | Argument |
|---|---|---|
| 96 | DrawMainMenuTitle | "Main Menu" |
| 144 | RunMainMenu | main-menu item list (`\n`-separated) |
| 201 | RunMainMenu | "Another dance?\n Sure.\n No, thanks.\n" |
| 243 | RunMainMenu | quit confirmation list |

### 3.3 `menu/PauseMenu.cpp` — 4 SHARED (frozen; Group B coordinates)
| Line | Function | Argument | Disposition |
|---|---|---|---|
| 518 | SetPauseMenuPageName | "Quests" | SHARED — inside backdrop helper |
| 520 | SetPauseMenuPageName | `"@PAUSEMENU", page` | SHARED |
| 554 | DrawPauseMenuBackdrop | `"@PAUSEMENU", menu->m_shownPage` | SHARED (non-Modern branch) |
| 574 | DrawPauseMenuBackdrop | `"@PAUSEMENU", id` | SHARED (non-Modern branch) |

`DrawPauseMenuBackdrop` is called by **13+ files across packages** (PediaText/PediaScreen, PirateCaptainEncounter, LogScreen, CareerScreen, MapScreen, FleetStatusScreen, StatusScreen, LoadSaveMenu, OptionsMenu, EventLog, VillainQuests, TreasureMaps). In Modern builds the title goes through `SetPauseMenuPageName`; L554/L574 are the `#else` (matching) branches. **Freeze in Package 1** — migrating it would change pause chrome on Package 2/3 screens simultaneously.

### 3.4 `ui/LogScreen.cpp` — 7 (Group B), all in `ShowLogScreen`
| Line | API | Argument | Category |
|---|---|---|---|
| 275 | SetText | `"@PAUSEMENU", PMP_Log` | LIST |
| 307 | SetText | "International Relations" | LIT |
| 323 | SetText | `"@NATIONALITY and @NATIONALITY\n", nation1, nation2` | LIST ×2 |
| 325 | AppendText | `War ? "War" : "Treaty"` | LIT |
| 341 | SetText | "Gained Fame" | LIT |
| 344 | SetText | `nation==Pirate ? "Pirates Happy" : "@NATIONALITY Happy", nation` | LIST |
| 347 | SetText | "Pirates Very Happy" / `"@NATIONALITY Very Happy", nation` | LIST |

### 3.5 `ui/MessageBox.cpp` — 1 (Group B)
L403 `DrawContinueButton`: `SetText("Continue")` — LIT, but the helper does `memmove(g_savedStrBuffer, g_strBuffer, …)` before and restores after (L402). Shared by 8 files (MaroonAndPrison, TownInterior, MapScreen, IntroScene, TreasureMaps, TradeScreen, Shipwright, MessageBox). Self-contained; preserve save/restore.

### 3.6 `render/HudDraw.cpp` — 2 (Group B)
| Line | Function | Argument | Disposition |
|---|---|---|---|
| 295 | DrawPausedText | "Paused" | LIT — migratable (self-contained; callers Duel/Dance/ShipBattleCore just call it) |
| 762 | AnySaveGameExists | `"@SAVEGAME_SLOT", slot` → `LoadSavedGame(NULL, g_strBuffer,…)` | **SAVE — keep legacy** (formatted slot label is the save key) |

### 3.7 `platform/Gamepad.cpp` — 6 (Group B)
| Line | Function | Argument | Category |
|---|---|---|---|
| 822 | ShowGamepadReconnectScreen | `"Player 1,\nPlease reconnect the\ncontroller to port @NUM.", g_playerGamepadPorts[0]` | NUM |
| 827 | ShowGamepadReconnectScreen | "Player 1,\nPress Start to continue" | LIT |
| 846 | ShowGamepadReconnectScreen | `"Player 2,…port @NUM.", g_playerGamepadPorts[1]` | NUM |
| 849 | ShowGamepadReconnectScreen | `"Player 2,…port @NUM.", g_playerGamepadPorts[0]` | NUM |
| 855 | ShowGamepadReconnectScreen | "Player 2,\nPress Start to continue" | LIT |
| 1095 | RunGamepadDisconnectPause | disconnect message with `<A>` markup → `WordWrap(48,0)` | MARKUP |

### 3.8 `platform/WinMain.cpp` — 4 LIT (Group B), all in `InitEngine`
| Line | Argument | Active on Linux Modern? |
|---|---|---|
| 1200 | DirectX-9.0c requirement → `SdlMessageBox` | **yes** (`PIRATES_LINUX` branch) |
| 1204 | same → `MessageBoxA` | no — Windows branch, compiled out |
| 1217 | "Initialization Error" caption → `SdlMessageBox` | **yes** |
| 1230 | "Unable to initialize DirectX…" | no — `#else` of `PIRATES_MODERN`; Modern uses `String::Format` at L1223 (deliberately not the formatter, config path may contain '@') |

Entry point here is `SdlMessageBox` (UTF-8 capable), not `DrawHudText`. Early-init context.

### 3.9 `menu/LoadSaveMenu.cpp` — 13 (Group B): 9 migratable + 4 keep-legacy
| Line | Function | Argument | Disposition |
|---|---|---|---|
| **126** | ReadSaveSlot | `s_ironManSaves[index].name.m_chars` → `info.saveName`/`LoadSavedGame` | **SAVE keep** (legacy save name) |
| **128** | ReadSaveSlot | `"@SAVEGAME_SLOT", slot` → saveName | **SAVE keep** |
| **131** | ReadSaveSlot | `"@SAVEGAME_SLOT", slot` (non-Modern) | **SAVE keep** |
| 183 | RunFilesPage | "Load Game" | LIT |
| 186 | RunFilesPage | "Save Game" | LIT |
| 269 | DrawSlotPageFrame | `title` (always "Load" L506 / "Save" L698) | LIT passthrough |
| **328** | DrawSaveSlotDetail | `label` then `strcat(g_strBuffer, text.m_chars)` (save detail) | **SAVE keep** (mixes legacy save data) |
| 344 | DrawSaveSlotDetails | "You are here." | LIT |
| 353 | DrawSlotPageCancelAndMap | "Cancel" | LIT |
| 426 | AskAndDeleteSave | delete confirmation list | LIT |
| 635 | RunLoadGamePage | unsaved-progress confirmation list | LIT |
| 704 | RunSaveGamePage | "Empty Slot" | LIT |
| 718 | RunSaveGamePage | "Empty Slot" | LIT |

## 4. Disjoint developer partitions

Ownership is by **complete source file**; no file appears in both groups. Balance is by risk/effort: OptionsMenu is 78% of migratable volume but almost entirely mechanical literals; the other files are fewer but carry the save-boundary, list-token, markup and shared-helper risk plus the frozen-chrome coordination.

### Group A — Developer 1
| File | Migratable | Keep-legacy | Risk |
|---|---:|---:|---|
| `menu/OptionsMenu.cpp` | 114 | 4 (L2017/2021/2024/2027) | Low bulk; care on L1114 ChoosePrompt markup and the 4 save exclusions |

Sole owner of OptionsMenu.cpp. Does **not** edit `Renderer.cpp`, `AudioDriver.cpp`, `FramePacing.cpp`, `PadGlyphs.h`, `PauseMenu.cpp`, `WinMain.cpp` (consumes their helpers/wiring only).

### Group B — Developer 2
| File | Migratable | Keep-legacy | Risk |
|---|---:|---:|---|
| `menu/MainMenu.cpp` | 4 | 0 | Low |
| `platform/WinMain.cpp` | 4 (2 active) | 0 | Low-med (early init, SdlMessageBox; **must not change L1190-1192 m_output wiring**) |
| `platform/Gamepad.cpp` | 6 | 0 | Low-med (`@NUM`, `<A>` markup) |
| `ui/LogScreen.cpp` | 7 | 0 | Med (`@NATIONALITY` list values) |
| `menu/LoadSaveMenu.cpp` | 9 | 4 (L126/128/131/328) | Med (save boundary) |
| `ui/MessageBox.cpp` | 1 | 0 | Med (shared DrawContinueButton save/restore) |
| `render/HudDraw.cpp` | 1 | 1 (L762) | Med (shared DrawPausedText; save probe) |
| `menu/PauseMenu.cpp` | 0 | 4 frozen | **Coordinator only — no edit** |

Group B migratable total: **32**; keep-legacy: **5** (+4 frozen in PauseMenu).

**Disjointness check:** A={OptionsMenu.cpp}; B={MainMenu, WinMain, Gamepad, LogScreen, LoadSaveMenu, MessageBox, HudDraw}.cpp; frozen={PauseMenu.cpp}. No overlap. Cross-file calls (MainMenu→RunLoadGamePage, PauseMenu→RunFilesPage/ShowLogScreen, OptionsMenu/LoadSaveMenu/LogScreen→DrawPauseMenuBackdrop) are encapsulated entry points whose signatures do not change; the only shared formatting helper (DrawPauseMenuBackdrop) is frozen, so both groups keep calling it on the legacy path consistently.

## 5. Shared helpers and conflict risks (must NOT be independently changed)

| Shared item | Location | Consumers in Pkg1 | Rule |
|---|---|---|---|
| `ChoosePrompt(keyboard,pad)` | `ui/PadGlyphs.h:91` (inline) | A: OptionsMenu L1114; also battle/sneak/sailing (other packages) | Returns legacy `const char*` with pad markup. **Do not change the helper.** A migrates only the call site (ASCII result is valid UTF-8); combat/sneak/sailing callers stay legacy. |
| `DrawPauseMenuBackdrop` / `SetPauseMenuPageName` | `menu/PauseMenu.cpp:525/515` | A: OptionsMenu; B: LoadSaveMenu, LogScreen; +13 files other packages | **Frozen in Package 1.** Cross-package chrome; migrate only in a coordinated later package. |
| `DrawContinueButton` | `ui/MessageBox.cpp:376` | B owns; 8 callers (mostly other packages) | Preserve `g_savedStrBuffer`/`g_strBuffer` save/restore; callers unchanged. |
| `DrawPausedText` / `AnySaveGameExists` | `render/HudDraw.cpp:294/760` | B owns; DrawPausedText called by combat | DrawPausedText self-contained (migratable); AnySaveGameExists feeds `LoadSavedGame` (keep legacy). |
| `GetTextureFilteringName`/`GetAntialiasingName`/`GetFrameRateLimitName`/`GetHeadphoneAudioName` | Renderer.cpp / FramePacing.cpp / AudioDriver.cpp | A consumes returns | ASCII literals; **do not edit those files**. Also used via `strcat(g_strBuffer, …)` (non-formatter path) — leave that path alone. |
| `g_strBuffer` + `m_output`/`m_outputSize` wiring | `platform/WinMain.cpp:1190-1192` | A and B both rely on it | **Shared global contract — freeze.** B owns WinMain.cpp but must not alter the output-buffer wiring A depends on. |
| `FFont::UsesUtf8Text` auto-detection | `ui/FFont.cpp:146` | all migrated text | Shared renderer heuristic; neither group changes it. Correctness of the g_strBuffer pattern depends on it (Analyst 3 to validate edge cases). |
| text.ini tokens `@PAUSEMENU/@SAVEGAME_SLOT/@NATIONALITY/@NUM/@MONTH` | `localization/ru/text.ini` + base | A, B | Shared catalogue; no token/`text.ini` edits in Package 1. |

**Principal conflict risk:** the global `g_strBuffer` is the formatter output for both groups. It is a sequential scratch buffer (write-then-consume within each site), so single-threaded UI use is safe, but any site that reads `g_strBuffer` after a *different* file's helper call must keep that helper's encoding contract. The frozen helpers + frozen wiring above eliminate the cross-group hazards. The `strcat(g_strBuffer, …)` assembly paths (OptionsMenu L1645/1733/1888; LoadSaveMenu L329) are **not** formatter calls and are out of scope; do not mix UTF-8 formatter output with legacy `strcat` fragments in the same buffer (this is why LoadSaveMenu L328 stays legacy).

## 6. Recommended implementation order

1. **Shared prerequisite (coordinate A+B):** confirm the `FormatUtf8* → bounded copy to g_strBuffer → DrawHudText` pattern renders Russian correctly via `FFont::UsesUtf8Text`; agree the helper signature and the freeze list (§5). No renderer/wiring change.
2. **Group A:** `SetOptionLabel` 77 literals first (mechanical, broad coverage) → `DrawOptionValue` → `RunSailsAndFlagsPage` → `RunOptionsPage` literals + `@PAUSEMENU` L1335. Leave L2017/2021/2024/2027 (save) and L1114 (ChoosePrompt) legacy in the first pass; revisit L1114 markup after Analyst 3 parity rules.
3. **Group B (independent, parallel):** MainMenu (simplest) → WinMain startup → Gamepad → LogScreen list tokens → LoadSaveMenu literals (with the 4 save exclusions) → MessageBox/HudDraw shared helpers last (with caller-parity tests).
4. **Freeze** PauseMenu.cpp; Group B tracks it as coordinator.
5. **Integration pass:** cross-screen tests for DrawContinueButton/DrawPausedText callers; verify save paths byte-identical.

## 7. Accept criteria and tests

### Existing tests that already cover the underlying behavior (not the consumers)
- `tests/test_textformatter_utf8.py`, `tests/test_textformatter_utf8_tokens.py` — FormatUtf8Literal/FormatUtf8 API, tokens, reordering, hashing.
- `tests/test_string_table_utf8_lookup.py` — LookupUtf8 lossless lookup.
- `tests/test_ffont_utf8_glyphs.py`, `tests/test_fxttext_unicode_color.py`, `tests/test_unicode_font_format.py` — UTF-8 glyph/geometry/color path.
These exercise the formatter/font APIs in isolation; **none compiles or exercises the Package 1 game consumers.**

### Missing coverage (to add per group; production-linked, compile the real `.cpp`)
- No legacy-vs-UTF-8 parity test for any Package 1 screen.
- No test that the 13 keep-legacy sites still produce **byte-identical** legacy output (save keys/descriptions, save probe, slot detail).
- No test for `ChoosePrompt`/`<A>`/`<B>` markup parity under UTF-8.
- No test for `DrawContinueButton` `g_strBuffer` save/restore under UTF-8.
- No test for `@NATIONALITY`/`@PAUSEMENU` list-value decoding in LogScreen/OptionsMenu.

### Group A acceptance (OptionsMenu.cpp)
- Compile `menu/OptionsMenu.cpp` against the production formatter + a loaded `text.ini` + Russian catalogue; for each migratable site assert UTF-8 output equals the legacy `SetText` result re-decoded CP1251→UTF-8 (English: byte-identical ASCII; Russian: correct Cyrillic).
- `SetOptionLabel`/`DrawOptionValue`/`RunSailsAndFlagsPage`/`RunOptionsPage` literals: 100% parity.
- L1335 `@PAUSEMENU` list expansion parity.
- L2017/2021/2024/2027 remain legacy; `SaveGame`/`CopySavedGame` inputs byte-identical.
- L1114 ChoosePrompt: markup preserved; keyboard/pad variants parity.
- No edit to Renderer/AudioDriver/FramePacing/PadGlyphs/PauseMenu/WinMain.

### Group B acceptance
- Per-file production-linked parity tests for MainMenu, WinMain (SdlMessageBox UTF-8), Gamepad (`@NUM` + `<A>`), LogScreen (`@NATIONALITY` ×2, War/Treaty append), LoadSaveMenu literals, MessageBox "Continue", HudDraw "Paused".
- LoadSaveMenu L126/128/131/328 and HudDraw L762 remain legacy; `LoadSavedGame`/save-name inputs byte-identical.
- DrawContinueButton save/restore verified; callers (MapScreen/TradeScreen/etc.) unaffected.
- WinMain L1190-1192 wiring unchanged; PauseMenu.cpp untouched.
- Russian and English output covered for every migratable site.

## 8. Unresolved questions and confidence

| Question | Status | Confidence |
|---|---|---|
| Exact migratable count (146) and keep-legacy (13) | Verified against source line-by-line | **High** |
| OverworldHud/IntroScene belong to Package 2/narrative, not Pkg1 | Inferred from NameRecord/narrative tokens; matches audit's narrow Pkg1 | **High** (boundary decision — flag for maintainer) |
| g_strBuffer-preserving migration renders Russian correctly | Verified `FFont::UsesUtf8Text` heuristic + UTF-8-aware FxText/TextWrap | **High** for ru/en; edge cases (legacy CP1251 that is coincidentally valid UTF-8) → Analyst 3 |
| L1114 ChoosePrompt and `<A>`/`<B>` markup parity | Markup parsing located; semantic parity not proven here | **Medium** — defer to Analyst 3 |
| WinMain L1204/L1230 inactive on Linux Modern | Verified `#if` guards | **High** |
| Whether DrawPauseMenuBackdrop should migrate in Pkg1 | Recommended freeze (cross-package); maintainer may choose coordinated migration | **Medium** (policy choice) |
| `OnTextFormatted` pirate-day/Canadian decorations affect Pkg1 English output | Legacy-only hook; not exercised here | **Medium** — Analyst 3 owns |

**Net recommendation:** Package 1 = 9 files / 159 sites / **146 migratable**. Partition: **Developer 1 → OptionsMenu.cpp (114)**; **Developer 2 → the other 7 files (32) + frozen PauseMenu coordination**. Keep 13 sites legacy (save entanglement + shared chrome). No shared file is edited by both; the freeze list in §5 is the contract that keeps the two partitions independent.
