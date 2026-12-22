# twitchplayskh Pirates-Unbound: what it established

Source tree: `artifacts/prior/twitchplayskh__Pirates-Unbound`. Paths below are relative to it. v0.1.0-beta.2 (`VERSION`), built with `PIRATES_LAYOUT_ONLY` (`docs/CODE_NOTES-beta.2.md:5`).

## Which executable

- Stated: "the inspected Steam 1.0.2.0 executable only", SHA-256 `5342209C...E2E7`; the launcher rejects any other file (`README.md:22-28`, `launcher/Launcher.cs:103-104`). The runtime additionally requires image base 0x400000 (`src/widescreen.cpp:368`) and, for the observation build, PE TimeDateStamp 0x44E1234B in the in-memory header (`src/sailing-observation.h:220`). All addresses are of the Steam process after the Steam2 wrapper has decompressed the code; signatures are checked at absolute VAs (`src/widescreen.cpp:366-370`, `src/sailing.h:189-215`).
- Verified during this extraction (derived): `artifacts/target/steam/Pirates!.exe` is that file (1,189,888 bytes, SHA-256 `5342209c...`, TimeDateStamp 0x44E1234B = 2006-08-15 01:28:43 UTC, sections .text 0x4F0000 + .rsrc only). The same 46 byte signatures (every code-site check in widescreen.cpp, map-expansion.h, sailing.h, sailing-observation.h, owned-callback-hooks.h, timing-diagnostic.h) match **byte-for-byte at the same VAs in the GOG exe** (`artifacts/target/gog`, SHA-256 `6e88b90e...`, TimeDateStamp 0x45D62C87 = 2007-02-16), and match none of them in the repo-root retail05 exe. The GOG import slot 0x6C017C is KERNEL32!Sleep, as Unbound assumes for Steam. The UI input handler at GOG 0x42C170 is byte-identical to retail 0x42C140 (pvp's `FUN_0042c140`, WM_CHAR handler) with data operands +0x2000. Conclusion: Unbound's Steam addresses are GOG addresses; data addresses that cannot be signature-checked statically (BSS pointers) are very likely the same too, but that is not proven.
- Loading: the launcher starts the game (env `SteamAppId=SteamGameId=3920`) and injects `PiratesWide.dll` with `CreateRemoteThread(LoadLibraryA)` (`launcher/Launcher.cs:115-119`, `src/inject.cpp`). The DLL waits up to 60 s for the camera signature and a readable renderer before hooking (`src/widescreen.cpp:369`).

## How the game picks and stores resolution

- `Documents\My Games\Sid Meier's Pirates!\Config.ini`, section `[User Settings]`: `WindowWidth`, `WindowHeight`, `FullScreen`; also `TrilinearFiltering = 1` in the inspected install (`launcher/Launcher.cs:26,110,234`, `docs/texture-filtering.md:5`). Saves are `*.pirates_savegame` in the same folder (`launcher/Launcher.cs:53`). KeyMap.ini lives there too (`launcher/Controls.cs:16`).
- The launcher writes WindowWidth/WindowHeight, forces `FullScreen = 0`, then strips the window style and sizes it over the monitor for borderless (`launcher/Launcher.cs:77-92,110`). Exclusive fullscreen is avoided because of device loss on focus changes (`:77-78`). Accepted range 640x480..3840x2160, aspect >= 4:3 (`:71`).
- In-game resolution changes and arbitrary device recreation are unsupported; restart instead (`README.md:60`). The runtime reads the size from the back buffer at init and every 300 frames / after Reset (`src/widescreen.cpp:316-321,378`).
- `check-mode.exe` enumerates D3D9 adapter modes in X8R8G8B8 and R5G6B5 for a requested size (`src/check-mode.cpp`).

## Renderer access

- `*(0x8EA08C)` = NiDX9Renderer, `renderer+0x60` = IDirect3DDevice9* ("confirmed by the game's SetViewport call at 5c6b92") (`src/widescreen.cpp:371-374`). All D3D work is done by MinHook detours on device vtable entries (indices in `unbound_enums.json`) (`:380-397`).
- `*(0x8E9FD8)` = current NiCamera (vtable 0x70D8C0), frustum at +0x128, update with thiscall 0x536F80 (`src/widescreen.cpp:335-340`, `src/sailing-visual-probe.h:86-91`). Camera layout in `unbound_structs.json`.

## World projection / FOV

- The world camera's engine frustum is 4:3: perspective, `(right-left)/(top-bottom) = 4/3`, and far/near != 5/3 (`src/widescreen.cpp:207-210`). At 16:9 the game keeps that 4:3 frustum (stretching horizontally); Unbound hooks the instruction at 0x4CCE74 that copies a Frustum from `[edx]` into `camera+0x128` and scales left/right by `3w/(4h)`, keeping top/bottom/near/far, i.e. original vertical FOV, more world at the sides. This fixes engine culling as well as the projection (`src/widescreen.cpp:211-225`, `tests/coordinates.cpp:28-37`). Already-constructed cameras are fixed every Present via 0x8E9FD8 + 0x536F80 (`src/widescreen.cpp:335-340`).
- D3D side: any perspective projection with `_34=1, _44=0, _31=_32=0, _11>0, _22>0, _22/_11 = 4/3` that is not the UI camera gets `_11 *= 4h/(3w)` (`src/widescreen.cpp:310-313`). Tooltip: "Preserves vertical field of view and exposes additional world at the sides" (`launcher/Launcher.cs:182`).
- Early FOV research consulted AlphaYellow's Pirates! FOV fix (`THIRD_PARTY_NOTICES.md:5`).

## UI layout and scaling

- UI is Gamebryo NiScreenElements in a 640x480 unit space: full-screen backgrounds are quads x +-320, z +-240 (y is the depth plane) with FVF 0x142 (`src/widescreen.cpp:51-74`).
- Interface camera: VIEW with axis swap (`_11=1, _23=1, _32=1`, others 0, `_43>0`, distance 640) and projection `_11=2, _33=2.5, _43<0, _34=1, _44=0`; "near=960, far=1600, horizontal extent=1, vertical extent=H/W" (`src/widescreen.cpp:299,306-308`). The recorded native projection at a 3840x2160 map frame is (1.5, 2.66667, 2.5, 1) with VIEW distance 640 (`docs/map-menu-discovery.md:55-56`).
- Native widescreen behaviour of the UI camera: NiScreenElements' camera is constructed at 0x503CA0 and resized at 0x501040; at widescreen its vertical frustum (`top = H/(2W)`, left/right = +-0.5) culls small top/bottom UI pieces before they reach D3D (`src/widescreen.cpp:213-219`, test values near 921.6, far 1536 in `tests/coordinates.cpp:39`).
- Fix: engine frustum for that camera -> left/right = -+3w/(8h), top/bottom = +-0.375 (`src/widescreen.cpp:216-218`); D3D UI projection `_11 *= 4h/(3w)`, `_22 = 8/3` (`:309`); per draw, scissor to the centered 4:3 safe area `[ (vpW - vpW*4h/(3w))/2, +vpW*4h/(3w) ]` within the current viewport, intersected with any existing scissor (works for square offscreen captures too) (`:147-167`, `tests/coordinates.cpp:55-63`).
- Full-screen layers widened by setting projection `_11 = 2` and disabling scissor for that draw: the 640x480 background quad (only with FillBackgrounds, or always when it is the additive scene-copy layer whose texture is a render target), and the untextured 642x242 dialogue gradient (x +-321, y 0, z +-121). This stretches backdrop art horizontally by 4/3; it is not a native widescreen renderer (`src/widescreen.cpp:135-146,154-161,193`, `docs/map-menu-discovery.md:57-61`). Tooltip: "Some painted backgrounds stretch" (`launcher/Launcher.cs:182`).
- Recruitment cinematic masks: untextured pure-black strips x +-321, z +-20, WORLD identity with `_43 = 221` or `-222` and `-0.05 <= _42 <= 0`, drawn as triangle strips; omitted when widened and centered (`src/cinematic-bars.h:1-21`, `src/widescreen.cpp:184-190`). Encoded Bink movies keep their framing (`CHANGELOG.md:9`).

## Mouse coordinate mapping

- The game's UI input handler at 0x42C170 takes the message in EAX and the packed mouse lParam (x low 16, y high 16) as its stack argument (`src/widescreen.cpp:283-289`). "The stock UI picker divides x by the full render width" (`:230-231`), i.e. it assumes the 640-unit UI spans the full width.
- For messages 0x200..0x209 Unbound rewrites x as `x' = (2x - w)*3w/(8h) + w/2`, converting the centered 4:3 rectangle back to the stock full-width range; y is unchanged; no OS cursor manipulation (`src/widescreen.cpp:226-233,274-282`). Verified for every canonical UI x 0..640 at 640x480, 1280x720, 1920x1080, 2560x1440, 3840x2160, 3440x1440 to within 1.01 units (`tests/coordinates.cpp:15-27`). Wheel (0x20A) untouched (`:26`).
- Borderless with render size != client size: lParam first scaled by backbuffer/client per axis (`src/widescreen.cpp:234-239,276-279`). Without the patch, borderless at a non-native resolution misaligns clicks, so the launcher refuses it (`launcher/Launcher.cs:131-132`).
- Native map markers, controls and picking keep their 4:3 coordinates; the decorations and wider chart are drawn around them (`src/map-expansion.h:1-2`, `docs/experimental-wide-maps.md:5`).

## Scene-specific composition

- Map: backing quad x +-320, z -200..240 on a 1024x1024 texture gets procedural parchment side strips out to `320*3w/(4h)` (`src/widescreen.cpp:90-134`). Layers (all at 3840x2160): blue backing `pauseMenuBG.dds` draw 2 (x +-320, z +-240, y -0.44); chart draw 3 (x +-320, z -200..240); large mask `mapEdgeMaskLarge.dds` draw 37 (local +-512 x +-256, WORLD scale 0.625, translation (0,-0.41,-80) -> x +-320, z -240..80); compass `mapPanel.dds` draw 38 (WORLD 0.5, (237,-0.42,-122)) (`docs/map-menu-discovery.md:20-53`). The mask carries baked blue RGB as well as alpha (`:37-42`). Code: menu construction loads pauseMenuBG at 0x4B1AD1 via 0x4CDDF0; map construction 0x4461C0 loads the masks at 0x44636C / 0x4463CD via 0x4BDCA0; the chart generator submits its crop quad at 0x445D2B via 0x4AF080 (`:75-82`).
- Wider map (opt-in): hooks the chart generator 0x4458D0 `cdecl(zoom,x,y,dx,dy,w,h,depth)`; the generator caches zoom/x/y at 0x72554C/0x725550/0x725554 (x,y stored as zoom*x, zoom*y). It reads `caribbeanmap{2,4,6}.bmp` from Pak0..4.FPK, verifies the native 1024x646 crop texel-for-texel (>=100000 samples; logs `matches=1 samples=661504`), builds a 2048x1024 texture, extends the quad sideways and 40 units below (z -> -240, v *= 480/440). Native BMP row convention: row (height - cropY), one row back per line (`src/map-expansion.h:11-136`, `docs/map-decoration-trial.md:24`). Masks extended with reflected side strips using a 4-texel UV inset per side because both masks have a dark terminal left column and a 3-column right stripe ("These were screen edges at 4:3") (`src/map-decoration.h:56-62`, `docs/map-decoration-trial.md:14`). Supported aspect 4:3 < a <= 8:3 (`docs/experimental-wide-maps.md:7`).
- Towns: 13 stock town backdrops (1024x1024, FVF 0x112, 4 verts) recognized by fingerprint; the projection is translated so the art's right edge sits at the screen right (size and aspect preserved), and the left gap is filled with a strip that repeats the art's blue left-edge column (UV 4.5/1024 inside the edge), with scissor hiding the art's dark border; town flags and clouds (128/256 square textures) get the same shift in the same frame. Scene-transition captures to <=1024 square targets are treated the same (`src/town-layout.h:1-149`).
- Spanish tavern doorway light: two additive meshes (14 verts, 21 prims, FVF 0x152, stride 36, texture fingerprint 0x145bd1cbe0ed1285, fixed WORLD/VIEW) get projection scale 1+0.12*amount and a shift to right edge 0.97, in both the small scene-copy target and the main target (`src/tavern-light.h:1-38`).

## Hard-coded 4:3 assumptions they found (where)

1. World NiCamera frustum built 4:3 regardless of back buffer; fixed at 0x4CCE74 (`src/widescreen.cpp:207-221`).
2. NiScreenElements UI camera frustum derived from H/W, culls top/bottom UI at widescreen; ctor 0x503CA0, resize 0x501040 (`src/widescreen.cpp:213-215`).
3. UI virtual space 640x480 (x +-320, z +-240) and UI projection that maps it across the full width (`src/widescreen.cpp:51-52,306-309`).
4. Mouse picker in 0x42C170 maps x over the full render width (`src/widescreen.cpp:230-231`).
5. Background, dialogue gradient (642x242), cinematic strips (642x40), map chart (640 wide) and map masks (1024 x 0.625 = 640 wide) are all sized to the 4:3 frame (`src/widescreen.cpp:65-71`, `src/cinematic-bars.h:16`, `docs/map-menu-discovery.md:50-52`).
6. Stock textures have baked dark edge columns at the former 4:3 screen edges (map masks, town backdrops) (`src/map-decoration.h:59-61`, `src/town-layout.h:105-115`).
7. Chart is a fixed 1024x646 crop of the stock BMP (`docs/map-menu-discovery.md:28`).

## Precise list: what to change for correct 16:9 (as they found it)

Rendering:
1. World camera frustum (engine, for culling): left/right *= 3w/(4h) for perspective 4:3 frusta, at frustum assignment (0x4CCE74) and on the existing camera each frame (0x8E9FD8+0x128, then 0x536F80).
2. World D3D projection: `_11 *= 4h/(3w)` when `_22/_11 = 4/3` (if not already handled by item 1).
3. Tavern doorway light and town backdrops need scene-specific projection shifts (see above); scene-copy (additive render-target) layers must always cover the full output.

UI:
4. UI engine frustum: left/right = -+3w/(8h), top/bottom = +-0.375 (stops top/bottom culling).
5. UI projection: `_11 *= 4h/(3w)`, `_22 = 8/3` -> centered 4:3 interface.
6. Per-draw scissor to the centered 4:3 safe area (inside the current viewport, so square offscreen captures work).
7. Full-screen 640x480 backdrops and the 642x242 dialogue gradient: widen (projection `_11 = 2`, scissor off) or otherwise fill the sides; recruitment black strips: omit.
8. Map: fill margins (parchment strips) or extend chart and masks; keep icons, compass, toolbar, picking at 4:3.

Mouse:
9. In the UI input handler: `x' = (2x - w)*3w/(8h) + w/2` for 0x200..0x209; plus client->backbuffer scaling when the window is not the render size.

## What they could not fix / did not validate

- Wider maps remain experimental: the reflected strip repeats the navigation cutout's raised right edge; ultrawide, other GPUs, reset stress, all compass filters not qualified; the compass cutout keeps its 4:3 position (`README.md:58`, `docs/map-decoration-trial.md:27`, `launcher/Launcher.cs:184`). Wider maps need coherent geography/labels/markers/picking first (`docs/ROADMAP.md:5`).
- Every city, interior and activity not visited; modded art needs separate recognition; world-object picking, long sessions, combat, dancing, sneaking and repeated device-loss transitions need validation (`README.md:56`).
- In-game resolution change and device recreation unsupported (`README.md:60`).
- Painted backgrounds stretch when filled (`launcher/Launcher.cs:182`); encoded movies keep framing (`CHANGELOG.md:9`).
- Hardcoded shortcuts and on-screen button hints do not follow KeyMap.ini remaps (`README.md:44`, `launcher/Controls.cs:138`).
- High-FPS sailing (extra presentations between simulation ticks, interpolation) is research only and disabled; owned-transform consumption not proven (`docs/ROADMAP.md:7`, `docs/CODE_NOTES-beta.2.md:26`).
- MSAA leaves texture/shader aliasing (`README.md:60`).

## Timing and the sailing loop (research code, all on the Steam/GOG image)

- Sailing loop around 0x472502..0x4728A4: tick call 0x472502 -> 0x4741B0 (city labels emitted here), frame call 0x472675 -> 0x4D0CD0(int,int,int), wait: elapsed ms `cmp 31` at 0x472890 followed by `Sleep(2)` retry via `call [0x6C017C]` at 0x472897, then input `0x42E1D0(const char* action)` at 0x4728A4 (`src/sailing.h:189-198`, `src/timing-diagnostic.h:128-130`).
- Frame internals: 0x4D1240 native draw (mov ecx,[0x8E9FD8]) called from 0x4D1063 after scene/controller updates and before culling/drawing; label pass via vcall at 0x4D1794, text queue 0x50B760 (object in EAX, one callee-popped arg) at 0x4D1800; effects loop at 0x4D1776 draws only age-zero transient entries and 0x4D17B8 increments 16-bit ages (arrays 0x8C97D8 / 0x8C99D8, 256 entries); cleanup 0x4D1130 cdecl(int) also prepares the next text generation; engine present thiscall 0x535E10 on *0x8E9FD8 (`src/sailing.h:14-61,87-100,141-166`, `src/sailing-transient.h:1-3`).
- Other fixed waits: naval combat selectable 31/100 ms wait at 0x47F289; scene pacing caps `cmp eax,30` at 0x484B58 and 0x485338; governor loop `Sleep(10)` at 0x43108F (`src/timing-diagnostic.h:112-139`). Timer update 0x4AAFD0 cdecl(int paused) (`:141-146`).
- Clock block 0x8C8490 (48 bytes): scaled_delta 0x8C8498, raw_delta 0x8C84A0, game_seconds 0x8C84B0 (doubles), timer_counter 0x8C84B8, clock_mode 0x8C84BC; also tracked: world flags 0x85A164 (bit 4 = world pause), world rate 0x725684, previous dt ms 0x8B98C0, render flags 0x7263BC (`src/sailing.h:141-169`, `src/timing-diagnostic.h:195-227`).
- Extra draws are validated by hashing 16 sailing ship records (0x8142F8, 0x45C each) and comparing the clock block and those globals before/after (`src/sailing.h:141-171`).
- Ship slot cache: actor 0x8B9870[20], owner 0x8B97A8[20], previous owner 0x8B9730[20], model 0x8B9820[20]; allocator 0x45AA10 (type in EAX, flag on stack, `idiv 9`); lookup 0x45AA23..0x45AA42 falls back to previous ownership (`src/sailing-observation.h:6,29-33`, `src/sailing-visual-probe.h:36-41`).
- Culling arithmetic: native x87 evaluates `z + x + y - constant` per plane with extended precision, no normalisation, bit cleared when distance >= radius, outside when <= -radius (`src/rigid-presentation.h:30-48`); the ship-visibility route 0x4FFA00 uses all planes, no traversal mask, Z+Y+X order, inclusive outside, PC=24 arithmetic (`src/strict-rigid-observation.h:142-150`). Perspective plane construction order in `src/rigid-camera-planes.h`. A test executes the extracted native cull routine against fixtures (`tests/rigid-cull-native.cpp`; the `native-cull.inc` / `captured-cull.inc` fixtures are not in the repo).

## Other facts

- Texture filtering: native sailing draws use MIN/MAG/MIP = 2,2,2 (linear) and MAXANISOTROPY 1 (`docs/texture-filtering.md:5`). Map mask draws use U address mode 3 (CLAMP) and UV corners (0,1)..(1,0) (`docs/map-decoration-trial.md:14`).
- KeyMap.ini: sections Sail/Battle/Dance/Duel/Fight/Sneak, `Action_Source = Token`; native parser accepts letters, Space, NumN, KeyNN; keydown events add 256 to the VK, held-action identifiers use raw VK; Tab/Shift shipped as names it ignores; the legacy parser expected single-byte text; migrated inputs are UTF-8 (`launcher/Controls.cs:18-77,87-89`).
- FPK reader: u32 version 2, u32 count, entries {u32 length, name padded to 4 with each byte +1, u32 meta[4] with meta[2]=size, meta[3]=offset} (`src/map-expansion.h:39-50`); consistent with pvp's format guess.

## Contradictions / caveats

- The camera pointer 0x8E9FD8 is used as a NiCamera (frustum +0x128, vtable 0x70D8C0) in `src/widescreen.cpp:336` and `src/sailing-visual-probe.h:86-87`, but as the `this` of "engine present" 0x535E10 (`mov ecx,[ecx+0x188]`) in `src/sailing.h:160-161`; one of the two names is loose.
- `strict-rigid-observation.h:80` and `:164` call 0x85A164 "raw evidence; NOT a qualified mode detector", while `timing-diagnostic.h:179` calls bit 4 "the game's existing world pause flag" and `owned-render-proof.h:31` treats value 4 as "paused player sailing". pvp's retail 0x85C164 bit 2 = pause matches (`../DENYHAX__sidmeierspirates-pvp/docs/DEVLOG.md:143`) and is the same variable (+0x2000).
- README says other editions are untested; the byte check above shows the GOG exe is the same code at the same addresses.
- `tests/rigid-cull-native.cpp:9-10` includes fixture files absent from the repo.
