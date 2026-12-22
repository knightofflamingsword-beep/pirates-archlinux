#!/usr/bin/env python3
"""Capture the Direct3D 9 call stream of one view from the original exe and from ours, with apitrace's wrapper.

    python tools/render_oracle/capture.py original <view> [--seed N] [--frames N] [--timeout S] [--size WxH]
    python tools/render_oracle/capture.py ours <view> [--seed N] [--frames N] [--timeout S] [--dxvk] [--exe-dir DIR]
                                               [--size WxH]
    python tools/render_oracle/capture.py views

(tools/render_oracle/README.md has the views and the limits.)

Output: build/render_oracle/traces/<view>/<side>.trace (+ <side>.json: what happened in the run). The trace ends
with the frame `--frames` RenderFrame calls after the view was entered; diff.py takes the last complete frames.

The original (32-bit GOG exe) runs from build/render_oracle/RenderOracleOriginal: a copy of the exe, the repo root's
DLLs, junctions to the repo's Assets / miles / custom, and apitrace's 32-bit d3d9.dll (the game loads D3D9.DLL by bare
name, so the copy in its folder is taken; the wrapper loads the system one). It is launched by tools/oracle/dump.py's
Run (off-screen, never activated, no display mode change, no Num Lock, single-instance check answered, killed in a
finally), and driven past the main menu by the debugger: the main menu's action byte table is patched so that choice
0 is the view's developer action, and execution jumps from after LoadGameModels to the menu's switch. The random
state is pinned as in the logic oracle (dump.py: holdrand := seed at the first rand after InitializeWorld's entry,
the k-th srand gets seed + k + 1). The capture ends with the game thread sent into ExitProcess, so apitrace's
DLL_PROCESS_DETACH flushes the trace.

Ours (pirates64.exe) runs from build/render_oracle/RenderOracleOurs (copy of the dev build: never build\\msbuild, never
release\\) under cdb with /headlesstest /mode=<action> /script=<menu Enter>; apitrace's 64-bit d3d9.dll is put there
as d3d9x64.dll (the name our exe imports Direct3D 9 from), so it forwards to the system d3d9 (a DXVK-free run).
--dxvk puts DXVK's d3d9.dll in a sub folder and points the wrapper at it (APITRACE_FORCE_MODULE_PATH). The same pins:
srand(seed) at InitializeWorld's entry, the k-th srand after it gets seed + k + 1 (cdb breakpoints).

Both sides read the same Config.ini (the user's detail settings, 1024 x 768 windowed, no sound, no intro, and on our
side every gameplay fix off). Nothing launches while a Pirates!.exe or pirates64.exe this script did not start is
running (the user may be playing): it waits.
"""
import argparse
import ctypes
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(TOOLS, 'oracle'))
sys.path.insert(0, TOOLS)
import dbg  # noqa: E402
import dump  # noqa: E402
from pirlib import paths  # noqa: E402

ROOT = paths.ROOT
OUT = os.path.join(paths.BUILD, 'render_oracle')
TRACES = os.path.join(OUT, 'traces')
ORIG_DIR = os.path.join(OUT, 'RenderOracleOriginal')
OURS_DIR = os.path.join(OUT, 'RenderOracleOurs')
APITRACE_TAG = '14.0'
APITRACE = os.path.join(ROOT, 'artifacts', 'apitrace', APITRACE_TAG)
DXVK_D3D9 = os.path.join(ROOT, 'artifacts', 'dxvk', 'd3d9x64.dll')
# Where our exe is copied from by default: the newest of these (the render lane's private build and the user's).
EXE_DIRS = [os.path.join(paths.BUILD, 'devbuild_render', 'x64'), os.path.join(paths.BUILD, 'msbuild', 'x64', 'Release')]


def newest_exe_dir(settle=60):
    """The candidate whose pirates64.exe is newest and has not changed for `settle` seconds (no build writing it)."""
    rows = []
    for d in EXE_DIRS:
        exe = os.path.join(d, 'pirates64.exe')
        if os.path.exists(exe):
            rows.append((os.path.getmtime(exe), d))
    if not rows:
        sys.exit('no pirates64.exe in ' + ', '.join(EXE_DIRS))
    mtime, d = max(rows)
    while time.time() - mtime < settle:
        print('waiting for %s to settle' % d, flush=True)
        time.sleep(10)
        mtime = os.path.getmtime(os.path.join(d, 'pirates64.exe'))
    return d


CDB = r'D:\Windows Kits\10\Debuggers\x64\cdb.exe'
BASE = 0x400000

# A view: the main menu's action (menu/MainMenu.h eMainMenuAction, the same values as the original's byte table),
# our /mode= name for it, the function whose entry starts the frame count (gog rva; our symbol), and how many
# RenderFrame calls after that entry the capture ends.
VIEWS = {
    'sailing_town': dict(action=6, mode='quickstart', gate=(0x71e00, 'PlayCareer'), frames=110,
                         about='quick start: at sea just outside the start town (islands, trees, town, water, HUD)'),
    # The start town's card (ShowTownCard, the first time it waits for a choice) answered by the debugger.
    'tavern': dict(action=6, mode='quickstart', town=1, gate=(0x6f60, 'VisitTavern'), frames=60,
                   about='quick start, the start town\'s card answered "tavern": the tavern scene and its menu'),
    'shipwright': dict(action=6, mode='quickstart', town=3, gate=(0x10180, 'VisitShipwright'), frames=250,
                       about='quick start, the town card answered "shipwright": the dock scene with the ship card'),
    'landbattle': dict(action=5, mode='landbattle', gate=(0x38e30, 'RunLandBattle'), frames=200,
                       about='the developer land battle (RunLandBattle(26)): troop placement screen'),
    # Both sides stop in WaitForKey at the battle's start (the developer battle waits for a key): answered at once.
    'shipbattle': dict(action=3, mode='shipbattle', gate=(0x7a040, 'DoShipBattleCore'), frames=200, no_wait=True,
                       boxes=6,
                       about='the developer ship battle (DoShipBattleCore(0))'),
    'duel': dict(action=1, mode='duel', gate=(0x19370, 'DuelTestMenu'), frames=200, boxes=8,
                 about='the developer duel test (DuelTestMenu)'),
    'dance': dict(action=4, mode='dance', gate=(0x15860, 'Dance'), frames=200, boxes=2,
                  about='the developer dance (Dance(2, 0, 0))'),
    # RunSneakDemo is inlined on our side: both count from SneakAroundTown, the demo's loop.
    'sneak': dict(action=2, mode='sneak', gate=(0x8c0e0, 'SneakAroundTown'), frames=200, boxes=3, boxes_skip=1,
                  about='the developer sneak demo (its first box answered 0, then SneakAroundTown)'),
    'governor': dict(action=6, mode='quickstart', town=0, gate=(0xc730, 'SpeakToLeader'), frames=120,
                     about='quick start, the town card answered "talk": the governor\'s mansion'),
    'merchant': dict(action=6, mode='quickstart', town=2, gate=(0xff40, 'VisitMerchant'), frames=120,
                     about='quick start, the town card answered "merchant": the trade screen'),
    # The card itself: the frame count starts at its first call, it is not answered (it waits for the player).
    'townmenu': dict(action=6, mode='quickstart', gate=(0x10c50, 'ShowTownCard'), frames=60,
                     about='quick start: the start town\'s card (menu over the town view)'),
    # Leave the town (any choice past the options leaves) and sail on: the count starts when the card is answered.
    'open_sea': dict(action=6, mode='quickstart', town=6, gate_town=True, gate=(0, None), frames=300,
                     about='quick start, the town card answered "sail away", 300 frames later'),
    # open_sea with the storm put on the flagship's course at the first frame after the gate (seed 1: the ship sails
    # west at about 32 med a frame along y 135500 and reaches it at about frame 200). `pokes`: (global, size, value)
    # written at that frame (element 0 of an array).
    'storm': dict(action=6, mode='quickstart', town=6, gate_town=True, gate=(0, None), frames=400,
                  pokes=[('g_stormXMed', 4, 296000), ('g_stormYMed', 4, 135500)],
                  about='open_sea with the storm put on the flagship\'s course at the gate, 400 frames'),
    'pedia': dict(action=9, mode='pedia', gate=(0xc9930, 'Pedia::Run'), frames=100,
                  about='the Pirate-pedia (main menu action 9), its first page'),
    # A new career through the real menus (action 0; ours: the menu script's Enter, no /mode).
    'newgame': dict(action=0, mode=None, script=True, gate=(0x71ab0, 'StartNewCareer'), frames=60,
                    about='new career: the first sign-up screen'),
    'introtavern': dict(action=0, mode=None, script=True, boxes=12, gate=(0x6fe30, 'PlayIntroTavern'), frames=150,
                        about='new career, the sign-up boxes answered 0: the intro tavern'),
    # No menu choice: the main menu as it waits (ours: no /mode, no script; RunMainMenu is inlined, so the count
    # starts at its ShowMessageBox).
    'mainmenu': dict(action=None, mode=None, gate=(0, 'ShowMessageBox'), frames=60,
                     about='the main menu, waiting'),
}
# Warm-up variants (<view>_warm): before the view, normal play the same way on both sides: quick start, the start
# town's card answered "tavern", the tavern's box answered -1 (leave), the card again answered 6 (sail away),
# `warm_frames` sailing frames, then the career quit to the main menu and the menu answered with the view's developer
# action (sailing_warm: the view is the sailing after the warm-up itself). The original's D3DX start-up leftovers
# (POINT, CLAMP, PROJECTED, black fog: docs/engine_changes.md 14) are resynchronised by then.
WARM_FRAMES = 150
for _base in ('sneak', 'landbattle', 'shipbattle', 'duel', 'dance'):
    VIEWS[_base + '_warm'] = dict(VIEWS[_base], warm=True, warm_frames=WARM_FRAMES, mode='quickstart',
                                  about=VIEWS[_base]['about'] + ', after the warm-up')
for _base in ('tavern', 'shipwright', 'governor', 'merchant'):
    # Town views: the card after the warm-up's tavern gets the view's choice (no sailing in between).
    VIEWS[_base + '_warm'] = dict(VIEWS[_base], warm=True, warm_frames=0,
                                  about=VIEWS[_base]['about'] + ', after the warm-up\'s tavern visit')
# The pause menu's pages after the sailing warm-up: the sailing loop's next GetInput("Sail") answered with the key
# that opens the page (INPUT_KEY_VIRTUAL 0x100 + VK_NEXT: map, + VK_END: fleet; F1 status, F4 log, F5 treasure maps
# through PauseMenu::HandleKey).
for _name, _key in (('map', 0x122), ('fleet', 0x123), ('status', 0x170), ('log', 0x173), ('treasuremaps', 0x174)):
    VIEWS[_name] = dict(action=None, mode='quickstart', gate=(0, None), frames=60, warm=True, warm_frames=WARM_FRAMES,
                        key=_key, about='the pause menu page opened by key %x after the sailing warm-up' % _key)
VIEWS['sailing_warm'] = dict(action=None, mode='quickstart', gate=(0, None), frames=100, warm=True,
                             warm_frames=WARM_FRAMES, about='sailing 100 frames after the warm-up (tavern, sail away)')
RVA_RENDER_FRAME = 0xd0cd0
# Game state logged per frame after the gate on both sides (<side>_state.tsv): (column, global, byte offset, size).
# Original addresses from tools/oracle/symbols.py; ours from the PDB. Inputs of the sailing step (wind, storms) and
# the duel's crew counters.
STATE = [('windFrom', 'g_windFromHeading', 0, 4), ('windSpeed', 'g_windSpeed', 0, 4),
         ('windOffset', 'g_windOffset', 0, 4), ('windOffsetRate', 'g_windOffsetChangeRate', 0, 4),
         ('stormX0', 'g_stormXMed', 0, 4), ('stormX1', 'g_stormXMed', 4, 4), ('stormX2', 'g_stormXMed', 8, 4),
         ('stormY0', 'g_stormYMed', 0, 4), ('stormY1', 'g_stormYMed', 4, 4), ('stormY2', 'g_stormYMed', 8, 4),
         ('stormDist', 'g_flagshipStormDistance', 0, 4), ('stormLevel', 'g_flagshipStormLevel', 0, 4),
         ('sailTrimMs', 'g_ships', 0x4e, 2), ('duelCrew0', 'g_duelFighters', 0x40, 4),
         ('duelCrew1', 'g_duelFighters', 0x4c + 0x40, 4)]
VA_SHIPS = 0x8142f8               # g_ships (Ship 1116 bytes; xPosHi +0xc, yPosHi +0x10, heading +0x14, speed +0x18)
VA_PAUSE_MENU = 0x8cabe8           # g_pPauseMenu
RVA_GET_INPUT = 0x2e1d0           # GetRawInput(group): plain RET, the raw key in EAX (GetInput maps it after)
RVA_CHOOSE_TAVERN_PERSON = 0x6ce0  # ChooseTavernPerson(command): plain RET, the command chosen in EAX
TC_LEAVE = 0x209                   # town/TownGossip.h TC_Leave
VA_QUITTING = 0x8cac27             # g_bQuitting (RunMainMenu 2b92e clears it when g_bAudioDuringQuit is set)
VA_AUDIO_DURING_QUIT = 0x8cac26    # g_bAudioDuringQuit: "back from a career that quit to the menu"
IAT_TIME_GET_TIME = 0x2c0430      # WINMM!timeGetTime (GetTickCount, 2c00bc, is left real)
TGT_FRAME_MS = 33                  # the pinned timeGetTime's frame base step (+1 ms per call within a frame)
IAT_QUERY_PERFORMANCE_COUNTER = 0x2c011c  # KERNEL32!QueryPerformanceCounter in the exe's import table
IAT_GET_ASYNC_KEY_STATE = 0x2c039c        # USER32!GetAsyncKeyState
# The water sparkles' own random generators (WaterSparkle::m_seed) start at the sparkle's address (the constructor:
# m_seed = this), so on both sides they differ run to run: when a sparkle appears, and whether it spawns a swirl
# (the swirl is a particle system, "PCloud", a sphere emitter: 29 particles and 203 CRT rand calls a frame). Pinned
# with the clock reset (the career's start, or the gate outside a career) to SPARKLE_SEED + i. Original: g_pWater
# (32cd74) -> m_sparkles at +0x30, 0x3c each, m_seed +0x1c. Ours: from the PDB (+0x58, 0x50 each, m_seed +0x24).
VA_WATER = 0x72cd74
ORIG_SPARKLES, ORIG_SPARKLE_SIZE, ORIG_SPARKLE_SEED = 0x30, 0x3c, 0x1c
OURS_SPARKLES, OURS_SPARKLE_SIZE, OURS_SPARKLE_SEED = 0x58, 0x50, 0x24
SPARKLE_COUNT = 2
SPARKLE_SEED = 0x5eed0
# --real-keys turns it off. GetAsyncKeyState is global: without the pin, the user's keyboard and mouse buttons reach
# both sides' runs (steering, Shift, the free camera's buttons).
PIN_KEYS = [True]
RVA_WAIT_FOR_KEY = 0x2c4e0         # WaitForKey(timeout): cdecl, returned from with 0 (no key) for no_wait views
VA_ELAPSED_SCALED_SECS = 0x8c8498  # g_elapsedScaledInputLogTimeSecs (double): the frame's dt, UpdateScreenFlash's
VA_SCREEN_FLASH = 0x8cac3c         # g_pScreenFlash: duration +0, elapsed +4, capture +0xc
RVA_SHOW_TOWN_CARD = 0x10c50       # ShowTownCard (form in EAX, flags EDX, city ECX; plain RET)
RVA_TOWN_CARD_POLLED = 10          # the polled form's EAX
RVA_MENU_SWITCH = 0x2bbb1          # RunMainMenu: MOVSX EAX, byte [EBP + table]; EBP = the choice
RVA_MENU_ACTIONS = 0x3253c0        # the menu's action byte table (choice -> case)

CONFIG_SETTINGS = [
    ('WindowWidth', 1024), ('WindowHeight', 768), ('FullScreen', 0), ('AudioSystem', 0), ('SkipIntro', 1),
    ('SkipMovie', 1), ('Gamma', '1.000000'), ('KeypadStatus', 1),
    # The user's detail settings.
    ('DisplayShadows', 1), ('TrilinearFiltering', 1), ('DisableShaders', 0), ('AdvancedLighting', 1),
    ('WaterDetail', 3), ('WorldDetail', 5), ('ObjectDetail', 2),
]
def our_fixes():
    """The gameplay-fix keys, all written as 0: the keys of s_fixOptions in src/platform/WinMain.cpp (so the list
    follows the tree), plus the keys of fixes since removed (an exe built before the removal still reads them; a
    newer one ignores an unknown key)."""
    with open(os.path.join(ROOT, 'src', 'platform', 'WinMain.cpp'), encoding='utf-8', errors='replace') as f:
        text = f.read()
    table = re.search(r's_fixOptions\[\]\s*=\s*\{(.*?)\n\};', text, re.S)
    keys = re.findall(r'\{FIX_\w+,\s*"(\w+)"', table.group(1)) if table else []
    if not keys:
        raise SystemExit('capture.py: no gameplay-fix keys found in src/platform/WinMain.cpp s_fixOptions')
    return keys + [k for k in REMOVED_FIXES if k not in keys]


REMOVED_FIXES = ['AxisDistance']


SIZE = [1024, 768]   # --size: the window / back buffer size on both sides


def side_name(base):
    """original / ours / ours_dxvk, with _<w>x<h> when the size is not the default 1024x768."""
    return base if SIZE == [1024, 768] else '%s_%dx%d' % (base, SIZE[0], SIZE[1])


def config_text(ours):
    settings = [(k, SIZE[0] if k == 'WindowWidth' else SIZE[1] if k == 'WindowHeight' else v)
                for k, v in CONFIG_SETTINGS]
    lines = ['[User Settings]'] + ['%s=%s' % kv for kv in settings]
    if ours:
        lines += ['', '[Modern]', 'WindowMode=0', 'ClipCursor=0', 'RegisterSaveFiles=0', 'CreateShortcuts=0',
                  'ControlScheme=0', 'Monitor=0',
                  # trilinear, the original's filtering: anisotropy (2..16) changes world samplers' MINFILTER
                  'TextureFiltering=1', '', '[Fixes]'] + ['%s=0' % k for k in our_fixes()]
    return '\r\n'.join(lines) + '\r\n'


def documents():
    return subprocess.run(['powershell', '-NoProfile', '-Command', "[Environment]::GetFolderPath('MyDocuments')"],
                          capture_output=True, text=True).stdout.strip()


def write_config(run_dir, ours):
    udir = os.path.join(documents(), 'My Games', os.path.basename(run_dir))
    os.makedirs(udir, exist_ok=True)
    text = config_text(ours)
    for d in (udir, run_dir) if ours else (udir,):
        with open(os.path.join(d, 'Config.ini'), 'w', newline='') as f:
            f.write(text)
    # A KeyMap.ini an earlier build wrote can lack bindings (checks/lanes/build.md): always start fresh.
    km = os.path.join(udir, 'KeyMap.ini')
    if os.path.exists(km):
        os.remove(km)
    return udir


def junction(link, target):
    if not os.path.exists(link):
        subprocess.run(['cmd', '/c', 'mklink', '/J', link, target], check=True, capture_output=True)


def foreign_games():
    """The user's Pirates! processes: dump.py's rule (anything outside build/, or in build/msbuild/x64/Release, the
    folder the user runs; the workers' harness runs under build/ are exempt)."""
    return dump.other_games()


def wait_for_user(max_wait):
    waited = 0
    while True:
        rows = foreign_games()
        if not rows:
            return
        if waited >= max_wait:
            sys.exit('a Pirates! this script did not start is running (%s): not launching' % rows)
        if waited == 0:
            print('waiting: %s' % rows, flush=True)
        time.sleep(10)
        waited += 10


def trace_path(view, side):
    d = os.path.join(TRACES, view)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, side + '.trace')


# ---- the original

def prepare_original():
    os.makedirs(ORIG_DIR, exist_ok=True)
    exe = os.path.join(ORIG_DIR, 'Pirates!.exe')
    if not os.path.exists(exe) or os.path.getsize(exe) != os.path.getsize(paths.EXE):
        shutil.copyfile(paths.EXE, exe)
    for dll in ('Mss32.dll', 'binkw32.dll', 'msvcr71.dll', 'msvcp71.dll'):
        dst = os.path.join(ORIG_DIR, dll)
        if not os.path.exists(dst):
            shutil.copyfile(os.path.join(ROOT, dll), dst)
    shutil.copyfile(os.path.join(APITRACE, 'win32', 'lib', 'wrappers', 'd3d9.dll'), os.path.join(ORIG_DIR, 'd3d9.dll'))
    for name in ('Assets', 'miles', 'custom'):
        junction(os.path.join(ORIG_DIR, name), os.path.join(ROOT, name))
    write_config(ORIG_DIR, ours=False)
    return exe


class OriginalRun(dump.Run):
    """dump.Run with this oracle's run folder: the same desktop-safety breakpoints, its own driving."""

    def __init__(self, view, seed, timeout, log):
        dump.RUN_DIR = ORIG_DIR            # arm_pins reads msvcr71.dll from RUN_DIR
        self.scenario, self.seed, self.timeout, self.log_fn = 'render.' + view, seed, timeout, log
        self.spec = []
        self.out = os.path.join(TRACES, view)
        self.d = dbg.Debugger(prepare_original(), '', ORIG_DIR, log=log, desktop=None)
        self.game_tid = None
        self.ptd = None
        self.crt = None
        self.pin_seed = seed
        self.srand_base = seed
        self.srand_calls = []
        self.forced = {}
        self.t0 = time.time()
        self.events = []
        self.manifests = {}
        self.meta = {}


k32 = ctypes.WinDLL('kernel32', use_last_error=True)
CLOCK_HZ = 30   # the pinned game clock's frame rate: every RenderFrame is 1/30 s of game time on both sides
PIN_CLOCK = [True]
TRACE_RAND = [None]   # --trace-rand N: rand()'s callers between RenderFrame N and N + 1 after the gate
TRACE_RAND_END = [None]  # --trace-rand N-M: from RenderFrame N to M + 1
EXTRA_BP = [None]     # --extra-bp NAME (repeatable, ours only): log each entry of the function with its frame
# Background model loads made foreground on both sides (--async-loads turns it off). A SceneModel loaded with
# SMF_BACKGROUND goes to NiStream's background thread and is attached by its completion callback (on that thread)
# whenever the load ends: in real time, not at a frame.
SYNC_LOADS = [True]
RVA_SCENE_MODEL_LOAD = 0xbdca0   # SceneModel::Load: this ECX, path EAX, flags EBX (the only path to a background load)
PARTICLES = [None]    # --particles N: log the particle updates / emissions of RenderFrames 1..N after the gate
CLOCK_RESET = [True]  # --no-clock-reset turns it off

# The game's input-log clock in its never-run state (name, size, value). The two sides reach a view by different
# paths (the original jumps from LoadGameModels into the menu switch, ours runs the real menu first), so the clock
# would already hold menu frames on our side; it is reset on both sides at the career's start (PlayCareer's first
# entry) and at the gate of views outside a career. g_bInitializeQpCounter = 1 makes the next GetElapsedSeconds take
# its base again.
CLOCK_STATE = [('g_currentScaledInputLogTimeSecs', 8, 0), ('g_currentScaledInputLogTimeMs', 4, 0),
               ('g_previousInputLogTimeSecs', 8, 0), ('g_elapsedInputLogTimeSecs', 8, 0),
               ('g_elapsedScaledInputLogTimeSecs', 8, 0), ('g_elapsedScaledInputLogTimeMs', 4, 0),
               ('g_elapsedSeconds', 8, 0), ('g_bInitializeQpCounter', 1, 1),
               # Advanced by every RenderFrame that draws wakes (our menu frames; gatediff.py found it), and the
               # input log's frame-time history (the FPS display only).
               ('g_shipWakeAges', 512, 0), ('g_inputLogTimeStampIndex', 4, 0), ('g_inputLogTimeStamps', 512, 0)]
RVA_PLAY_CAREER = 0x71e00

# The original's particle functions (Firaxis' Gamebryo 1.1.2, 32-bit, thiscall) and layouts: NiObjectNET name +0xc,
# NiAVObject parent +0x24 (one member more than the SDK's, see GetObjectByName 133ec0 / SetParent 133d50);
# NiTimeController flags +0xc, scaled time +0x2c, last time +0x30, target +0x34;
# NiParticleSystemController first-time +0xec, last emit +0xf0; NiPSysModifier name +0xc, target +0x14.
GRAVITY = [None]      # --gravity A-B: NiPSysGravityModifier::Update's particles in RenderFrames A..B
RVA_GRAVITY_UPDATE = 0x1b7170     # NiPSysGravityModifier::Update(float time, NiPSysData* data): thiscall
# NiPSysData (original): active count word +0x44, NiParticleInfo* +0x50 (stride 0x28: age +0x18, life span +0x1c,
# last update +0x20); ours: active +0x70, info +0x88, the same record.
RVA_PSC_UPDATE = 0x1ab4b0
RVA_PSC_ADD_NEW_PARTICLE = 0x1a9060
RVA_PSYS_EMIT_PARTICLES = 0x1af900


def capture_original(view, seed, frames, timeout, answer_boxes=False):
    pin = PIN_CLOCK[0]
    warm = bool(VIEWS[view].get('warm'))
    v = VIEWS[view]
    trace = trace_path(view, side_name('original'))
    if os.path.exists(trace):
        os.remove(trace)
    os.environ['TRACE_FILE'] = trace
    r = OriginalRun(view, seed, timeout, lambda s: print(s, flush=True))
    st = {'frames': 0, 'gate': False, 'exit': None}

    def pin_clock(d):
        """The exe's QueryPerformanceCounter import -> a stub returning a counter this debugger advances by 1/30 s
        of the real frequency at every RenderFrame (continuing from the real counter's value now)."""
        k32.VirtualAllocEx.restype = ctypes.c_uint64
        k32.VirtualAllocEx.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32,
                                       ctypes.c_uint32]
        stub = k32.VirtualAllocEx(d.hproc, None, 0x1000, 0x3000, 0x40)  # MEM_COMMIT | MEM_RESERVE, RWX
        if not stub or stub >= 1 << 32:
            raise RuntimeError('VirtualAllocEx for the clock stub: %x' % (stub or 0))
        lo, hi = stub + 32, stub + 36
        code = (b'\x8b\x44\x24\x04' + b'\x8b\x0d' + lo.to_bytes(4, 'little') + b'\x89\x08' +
                b'\x8b\x0d' + hi.to_bytes(4, 'little') + b'\x89\x48\x04' + b'\xb8\x01\x00\x00\x00' + b'\xc2\x04\x00')
        now, freq = ctypes.c_int64(), ctypes.c_int64()
        k32.QueryPerformanceCounter(ctypes.byref(now))
        k32.QueryPerformanceFrequency(ctypes.byref(freq))
        st['clock'] = [stub, now.value, freq.value // CLOCK_HZ]
        d.write(stub, code + b'\0' * (32 - len(code)) + now.value.to_bytes(8, 'little'))
        d.write(BASE + IAT_QUERY_PERFORMANCE_COUNTER, stub.to_bytes(4, 'little'), code=True)
        r.note('clock pinned: QueryPerformanceCounter -> stub %x, %d ticks per frame' % (stub, st['clock'][2]))
        # timeGetTime (GetElapsedTimeMs: town-scene cue animations, frame pacing, waits): a stub at stub + 0x40
        # returning the counter at stub + 0x60, which RenderFrame advances by TGT_FRAME_MS (and the stub by 1 ms
        # every 4096 calls, so waits that do not render still progress).
        cnt = stub + 0x60
        # mov eax, [cnt]; inc dword [cnt]; ret: +1 ms per call (waits that never render progress); every RenderFrame
        # sets the counter back to the frame base (+TGT_FRAME_MS a frame), so call counts never accumulate.
        tcode = b'\xa1' + cnt.to_bytes(4, 'little') + b'\xff\x05' + cnt.to_bytes(4, 'little') + b'\xc3'
        d.write(stub + 0x40, tcode + b'\0' * (0x20 - len(tcode)) +
                (ctypes.WinDLL('winmm').timeGetTime() & 0xffffffff).to_bytes(4, 'little') + b'\0' * 4)
        d.write(BASE + IAT_TIME_GET_TIME, (stub + 0x40).to_bytes(4, 'little'), code=True)
        st['tgt'] = cnt
        st['tgt_base'] = d.read_u32(cnt)
        r.note('clock pinned: timeGetTime -> stub %x, +1 ms a call, base +%d ms a frame' % (stub + 0x40, TGT_FRAME_MS))

    def pin_keys(d):
        """The exe's GetAsyncKeyState import -> xor eax, eax; ret 4: no key or mouse button is ever held (the
        user's own keyboard would otherwise steer, zoom or Shift the run: GetAsyncKeyState is global)."""
        stub = k32.VirtualAllocEx(d.hproc, None, 0x1000, 0x3000, 0x40)
        if not stub or stub >= 1 << 32:
            raise RuntimeError('VirtualAllocEx for the key stub: %x' % (stub or 0))
        d.write(stub, b'\x31\xc0\xc2\x04\x00')
        d.write(BASE + IAT_GET_ASYNC_KEY_STATE, stub.to_bytes(4, 'little'), code=True)
        r.note('keys pinned: GetAsyncKeyState -> stub %x (never held)' % stub)

    def menu(d, tid, ctx):
        d.clear(BASE + dump.RVA_MENU_AFTER_MODELS)
        k32.VirtualAllocEx.restype = ctypes.c_uint64
        k32.VirtualAllocEx.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32,
                                       ctypes.c_uint32]
        if PIN_KEYS[0]:
            pin_keys(d)
        if pin:
            pin_clock(d)
        # The jump to the switch skips the loop top (2b900), which initialises the pause menu: m_open (+0xc) = 0,
        # m_shownPage (+4) = m_page (+0) = PMP_Status; and [0x85a11c] = 100. Done here (else the pause menu
        # indexes its pages with garbage: the fault at 4b21f2).
        pm = d.read_u32(VA_PAUSE_MENU)
        if pm:
            d.write(pm + 0xc, b'\x00')
            d.write_u32(pm + 4, 1)
            d.write_u32(pm, 1)
        d.write_u32(0x85a11c, 100)
        if warm:
            # The warm-up: a quick start first; the view's own action comes from the menu's second pass.
            d.write(BASE + RVA_MENU_ACTIONS, bytes([6]), code=True)
            r.note('main menu reached: warm-up, quick start first')
            st['phase'] = 'town1'
            ctx.Ebx = 0
            ctx.Ebp = 0
            ctx.Eip = BASE + RVA_MENU_SWITCH
            return
        if v['action'] is None:
            st['gate'] = True
            r.note('main menu reached: left to wait')
            return
        d.write(BASE + RVA_MENU_ACTIONS, bytes([v['action']]), code=True)  # .rdata
        r.note('main menu reached: choice 0 -> action %d, jump to the switch' % v['action'])
        ctx.Ebx = 0
        ctx.Ebp = 0
        ctx.Eip = BASE + RVA_MENU_SWITCH

    def clock_reset(d, why):
        if not CLOCK_RESET[0]:
            return
        for name, size, value in CLOCK_STATE:
            d.write(BASE + state_rva(name), value.to_bytes(size, 'little'))
        r.note('clock reset to the never-run state (%s)' % why)
        water = d.read_u32(VA_WATER)
        if water:
            for i in range(SPARKLE_COUNT):
                d.write_u32(water + ORIG_SPARKLES + i * ORIG_SPARKLE_SIZE + ORIG_SPARKLE_SEED, SPARKLE_SEED + i)
            r.note('water sparkle seeds pinned (%s)' % why)

    def gate_dump(d):
        # The whole .data (with .bss) at the gate, for gatediff.py.
        rva, data = dump.data_section(d)
        with open(os.path.join(TRACES, view, side_name('original') + '_gate.bin'), 'wb') as f:
            f.write(rva.to_bytes(4, 'little') + data)

    def career_start(d, tid, ctx):
        d.clear(BASE + RVA_PLAY_CAREER)
        clock_reset(d, 'career start')

    def gate(d, tid, ctx):
        if warm and st.get('phase') != 'view':
            return  # the warm-up's own visit (the tavern view's first tavern)
        if v['gate'][0] == RVA_PLAY_CAREER:
            clock_reset(d, 'career start')
        elif v['action'] not in (6, 0):
            clock_reset(d, 'view entry outside a career')
        d.clear(BASE + v['gate'][0])
        st['gate'] = True
        r.game_tid = r.game_tid or tid
        r.note('view entered (%x), thread %d' % (v['gate'][0], tid))
        if warm and r.crt is not None:
            # After the warm-up: the rand state is written again at the next rand (ours does the same).
            r.pin_seed = seed
            d.bp(r.crt[0], r._rand_after_getptd)
        elif v['action'] != 6 and r.crt is None:
            # No InitializeWorld on this path: the random pins are armed here (the same rule on our side).
            r.arm_pins()

    def render_frame(d, tid, ctx):
        if st.get('clock'):
            stub, value, step = st['clock']
            st['clock'][1] = value + step
            d.write(stub + 32, (value + step).to_bytes(8, 'little'))
            st['tgt_base'] = (st['tgt_base'] + TGT_FRAME_MS) & 0xffffffff
            d.write_u32(st['tgt'], st['tgt_base'])
        if st.get('phase') == 'sail':
            st['sail'] += 1
            if st['sail'] >= v['warm_frames']:
                if v['action'] is None and v.get('key'):
                    # The sailing loop's next GetInput("Sail") returns the view's key (the pause menu page).
                    st['phase'] = 'key'
                    d.bp(BASE + RVA_GET_INPUT, get_input)
                    r.note('warm-up done: the next GetInput returns key %x' % v['key'])
                    return
                if v['action'] is None:
                    st['phase'] = 'view'
                    st['gate'] = True
                    r.note('warm-up done: the view is the sailing itself')
                else:
                    # Quit the career to the main menu (RunMainMenu: "back from a career that quit to the menu").
                    d.write(VA_QUITTING, b'\x01')
                    d.write(VA_AUDIO_DURING_QUIT, b'\x01')
                    st['phase'] = 'menu2'
                    r.note('warm-up done after %d sailing frames: career quit to the main menu' % st['sail'])
        if not st['gate']:
            return
        st['frames'] += 1
        if st['frames'] == 1:
            gate_dump(d)   # the state at the first RenderFrame after the gate (ours: the same point)
            for name, size, value in v.get('pokes', ()):
                d.write(BASE + state_rva(name), value.to_bytes(size, 'little'))
                r.note('poked %s = %d' % (name, value))
        # The player's ship (g_ships[0]): xPosHi, yPosHi, heading, speed, as the game holds them.
        x, y, hd, sp = struct.unpack('<iiii', d.read(VA_SHIPS + 0xc, 16))
        st.setdefault('ship', []).append((st['frames'], x, y, hd, sp))
        row = [st['frames'], r.holdrand() or 0]
        for _col, name, off, size in STATE:
            raw = d.read(BASE + state_rva(name) + off, size)
            row.append(int.from_bytes(raw, 'little', signed=True))
        st.setdefault('state', []).append(tuple(row))
        # The screen-transition fade's clock: the previous frame's dt, the flash's elapsed and duration.
        dt = struct.unpack('<d', d.read(VA_ELAPSED_SCALED_SECS, 8))[0]
        flash = d.read_u32(VA_SCREEN_FLASH)
        if flash:
            dur, el = struct.unpack('<ff', d.read(flash, 8))
            st.setdefault('flash', []).append((st['frames'], dt, dur, el, d.read_u32(flash + 0xc) != 0))
        if TRACE_RAND[0] is not None and r.crt is not None:
            rand_entry = r.crt[0] - 5
            if st['frames'] == TRACE_RAND[0]:
                def rand_call(dd, t, c):
                    caller = dd.read_u32(c.Esp) - BASE
                    st.setdefault('rand_calls', []).append(dump.label_of(caller) if 0 < caller < 0x400000
                                                           else '%x' % (caller + BASE))
                    if t != r.game_tid:
                        st['rand_calls'][-1] += ' [thread %x]' % t
                    if TRACE_RAND_END[0] != TRACE_RAND[0]:
                        st['rand_calls'][-1] += ' @%d' % st['frames']
                d.bp(rand_entry, rand_call)
            elif st['frames'] == TRACE_RAND_END[0] + 1:
                d.clear(rand_entry)
                r.meta['rand_calls'] = st.get('rand_calls', [])
                r.note('rand calls between RenderFrame %d and %d: %d' % (TRACE_RAND[0], st['frames'],
                                                                          len(st.get('rand_calls', []))))
        if st['frames'] < frames:
            return
        r.note('RenderFrame #%d after the view: ExitProcess (the wrapper flushes the trace)' % st['frames'])
        d.clear(BASE + RVA_RENDER_FRAME)
        k32 = d.modules.get('kernel32.dll')
        exit_process = d.export_address(k32, 'ExitProcess')
        d.call(ctx, exit_process, [0], BASE + dump.RVA_RETURN_PAD)
        st['exit'] = True

    def message_box(d, tid, ctx):
        caller = d.read_u32(ctx.Esp) - BASE
        r.note('ShowMessageBox from %s at view frame %d' % (dump.label_of(caller), st['frames']))
        st.setdefault('boxes', []).append([dump.label_of(caller), st['frames']])
        if warm and st.get('phase') == 'tavern':
            r.note('  (warm-up: the tavern box answered -1, leave)')
            d.force_return(ctx, -1)
            return
        if warm and st.get('phase') == 'menu2':
            d.write(BASE + RVA_MENU_ACTIONS, bytes([v['action']]), code=True)
            r.note('  (warm-up: the main menu again: choice 0 -> action %d)' % v['action'])
            st['phase'] = 'view'
            d.force_return(ctx, 0)
            return
        # The view's first `boxes` message boxes after its entry are answered 0 (the first choice) at once.
        n = st.get('view_boxes', 0)
        if answer_boxes or (st['gate'] and n < v.get('boxes', 0)):
            st['view_boxes'] = n + 1
            r.forced['ShowMessageBox'] = r.forced.get('ShowMessageBox', 0) + 1
            d.force_return(ctx, 0)

    def town_card(d, tid, ctx):
        # ShowTownCard (form in EAX, 10 = the polled form; plain RET): the first waiting card gets the view's choice.
        if ctx.Eax == RVA_TOWN_CARD_POLLED:
            return
        if warm:
            # The warm-up: tavern first, then (the card again after the tavern) sail away.
            if st.get('phase') == 'town1':
                st['phase'] = 'tavern'
                r.note('warm-up: town card answered 1 (tavern)')
                d.force_return(ctx, 1)
            elif st.get('phase') == 'tavern' and v.get('town') is not None:
                # A town view after the warm-up: the card (again, after the tavern) gets the view's choice.
                st['phase'] = 'view'
                r.note('warm-up: town card answered %d (the view)' % v['town'])
                d.force_return(ctx, v['town'])
            elif st.get('phase') == 'tavern':
                st['phase'] = 'sail'
                st['sail'] = 0
                r.note('warm-up: town card answered 6 (sail away)')
                d.force_return(ctx, 6)
            return
        if st.get('town_done'):
            return
        st['town_done'] = True
        if v.get('gate_town'):
            st['gate'] = True
        r.note('ShowTownCard answered %d' % v['town'])
        r.forced['ShowTownCard'] = 1
        d.force_return(ctx, v['town'])

    def name_chain(d, obj, levels=8):
        out = []
        for _ in range(levels):
            if not obj:
                break
            try:
                nm = d.read_cstr(d.read_u32(obj + 0xc), 64)
                out.append((nm or b'').decode('ascii', 'replace') or '?')
                obj = d.read_u32(obj + 0x24)
            except dbg.DebugError:
                out.append('<bad>')
                break
        return '/'.join(out)

    def particle_hit(kind):
        def handler(d, tid, ctx):
            if not st['gate'] or not (1 <= st['frames'] <= PARTICLES[0]):
                return
            this = ctx.Ecx
            if kind == 'Update':
                t = struct.unpack('<f', d.read(ctx.Esp + 4, 4))[0]
                flags = int.from_bytes(d.read(this + 0xc, 2), 'little')
                scaled, last = struct.unpack('<ff', d.read(this + 0x2c, 8))
                first = d.read(this + 0xec, 1)[0]
                last_emit = struct.unpack('<f', d.read(this + 0xf0, 4))[0]
                target = d.read_u32(this + 0x34)
                row = (st['frames'], kind, '%x' % this, '%.6g' % t, '%x' % flags, '%.6g' % scaled, '%.6g' % last,
                       first, '%.6g' % last_emit, '%x' % target, name_chain(d, target))
            elif kind == 'AddNewParticle':
                row = (st['frames'], kind, '%x' % this, '', '', '', '', '', '', '', '')
            else:
                # EmitParticles(float time, unsigned short count, float* ages): time in the time column, the count in
                # the flags column.
                target = d.read_u32(this + 0x14)
                t = struct.unpack('<f', d.read(ctx.Esp + 4, 4))[0]
                cnt = int.from_bytes(d.read(ctx.Esp + 8, 2), 'little')
                row = (st['frames'], kind, '%x' % this, '%.9g' % t, '%d' % cnt, '', '', '', '', '%x' % target,
                       name_chain(d, target))
            st.setdefault('particles', []).append(row)
        return handler

    def gravity_hit(d, tid, ctx):
        lo, hi = GRAVITY[0]
        if not st['gate'] or not (lo <= st['frames'] <= hi):
            return
        this = ctx.Ecx
        t = struct.unpack('<f', d.read(ctx.Esp + 4, 4))[0]
        data = d.read_u32(ctx.Esp + 8)
        active = int.from_bytes(d.read(data + 0x44, 2), 'little')
        info = d.read_u32(data + 0x50)
        parts = []
        if info and active:
            raw = d.read(info, 0x28 * active)
            for k in range(active):
                age, life, last = struct.unpack_from('<fff', raw, 0x28 * k + 0x18)
                parts.append('%.9g/%.9g/%.9g' % (age, life, last))
        target = d.read_u32(this + 0x14)
        st.setdefault('gravity', []).append((st['frames'], '%x' % this, '%.9g' % t, active,
                                             '%04x' % (ctx.FloatSave.ControlWord & 0xffff),
                                             name_chain(d, target), ' '.join(parts)))

    def get_input(d, tid, ctx):
        if st.get('phase') != 'key':
            return
        d.clear(BASE + RVA_GET_INPUT)
        st['phase'] = 'view'
        st['gate'] = True
        r.note('GetInput answered %x' % v['key'])
        d.force_return(ctx, v['key'])

    def tavern_choice(d, tid, ctx):
        if st.get('phase') == 'tavern':
            r.note('warm-up: the tavern answered TC_Leave')
            d.force_return(ctx, TC_LEAVE)

    def foreground_load(d, tid, ctx):
        # SceneModel::Load (flags in EBX): SMF_BACKGROUND off, the model loads at once (see SYNC_LOADS).
        if ctx.Ebx & 1:
            ctx.Ebx &= ~1
            st['fg_loads'] = st.get('fg_loads', 0) + 1

    def on_create(d):
        if SYNC_LOADS[0]:
            d.bp(BASE + RVA_SCENE_MODEL_LOAD, foreground_load)
        d.bp(BASE + dump.RVA_SHOW_MESSAGE_BOX, message_box)
        if v.get('no_wait'):
            d.bp(BASE + RVA_WAIT_FOR_KEY, r.force('WaitForKey', 0))
        if v.get('town') is not None or warm:
            d.bp(BASE + RVA_SHOW_TOWN_CARD, town_card)
        if warm:
            d.bp(BASE + RVA_CHOOSE_TAVERN_PERSON, tavern_choice)
        if GRAVITY[0]:
            d.bp(BASE + RVA_GRAVITY_UPDATE, gravity_hit)
        if PARTICLES[0]:
            d.bp(BASE + RVA_PSC_UPDATE, particle_hit('Update'))
            d.bp(BASE + RVA_PSC_ADD_NEW_PARTICLE, particle_hit('AddNewParticle'))
            d.bp(BASE + RVA_PSYS_EMIT_PARTICLES, particle_hit('EmitParticles'))
        d.bp(BASE + dump.RVA_MENU_AFTER_MODELS, menu)
        if v['gate'][0]:
            d.bp(BASE + v['gate'][0], gate)
        if v['gate'][0] != RVA_PLAY_CAREER:
            d.bp(BASE + RVA_PLAY_CAREER, career_start)
        d.bp(BASE + RVA_RENDER_FRAME, render_frame)

    meta = r.start(on_create)
    meta['foreground_loads'] = st.get('fg_loads', 0)
    write_flash(view, side_name('original'), st.get('flash', []))
    write_ship(view, side_name('original'), st.get('ship', []))
    write_state(view, side_name('original'), st.get('state', []))
    if PARTICLES[0]:
        write_particles(view, side_name('original'), st.get('particles', []))
    if GRAVITY[0]:
        write_gravity(view, side_name('original'), st.get('gravity', []))
    meta.update({'view': view, 'frames': st['frames'], 'exited_by_us': st['exit'], 'exit_code': r.d.exit_code,
                 'trace': trace, 'trace_bytes': os.path.getsize(trace) if os.path.exists(trace) else None})
    with open(os.path.join(TRACES, view, side_name('original') + '.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    return meta


# ---- ours

def prepare_ours(exe_dir, dxvk):
    os.makedirs(OURS_DIR, exist_ok=True)
    names = ['pirates64.exe', 'pirates64.pdb'] + [n for n in os.listdir(exe_dir) if n.lower().endswith('.dll')]
    for n in names:
        if n.lower() == 'd3d9x64.dll':
            continue
        shutil.copyfile(os.path.join(exe_dir, n), os.path.join(OURS_DIR, n))
    if os.path.isdir(os.path.join(exe_dir, 'miles9')):
        shutil.copytree(os.path.join(exe_dir, 'miles9'), os.path.join(OURS_DIR, 'miles9'), dirs_exist_ok=True)
    shutil.copyfile(os.path.join(APITRACE, 'win64', 'lib', 'wrappers', 'd3d9.dll'),
                    os.path.join(OURS_DIR, 'd3d9x64.dll'))
    env = {}
    if dxvk:
        dx = os.path.join(OURS_DIR, 'dxvk')
        os.makedirs(dx, exist_ok=True)
        shutil.copyfile(DXVK_D3D9, os.path.join(dx, 'd3d9.dll'))
        env['APITRACE_FORCE_MODULE_PATH'] = dx
    for name in ('Assets', 'custom'):
        junction(os.path.join(OURS_DIR, name), os.path.join(ROOT, name))
    write_config(OURS_DIR, ours=True)
    with open(os.path.join(OURS_DIR, 'menu.txt'), 'w') as f:
        f.write('# The main menu: Down, Enter (the /mode= action replaces the choice).\n'
                '8000 key down\n+400 key enter\n')
    return env


def cdb_script(view, seed, frames, side='ours'):
    v = VIEWS[view]
    # $t1 the seed, $t0 the srand count, $t2: 0 not armed, 2 seed the next rand, 1 armed; $t3 view entered;
    # $t4 RenderFrame count after it. As dump.py: the state is written at the first rand after InitializeWorld's
    # entry, after rand's __acrt_getptd (rand+9: RAX = the thread's ptd, the state at +0x28, the same LCG as
    # msvcr71's), and the k-th srand after that gets seed + k + 1.
    lines = [
        'sxe -c "r; kpn 40; q" av',
        'sxe -c "r; kpn 40; q" c000001d',
        'sxe -c "r; kpn 40; q" c0000409',
        'sxi ld',
        'sxi out',
        'r $t0 = 0', 'r $t1 = 0n%d' % seed, 'r $t2 = 0', 'r $t3 = 0', 'r $t4 = 0',
        'r $t12 = pirates64!g_ships - 0x28',
    ]
    step = 0
    if PIN_CLOCK[0]:
        # The exe's QueryPerformanceCounter import -> a stub returning the counter at stub + 0x10 (mov rax, [rip + 9];
        # mov [rcx], rax; mov eax, 1; ret), advanced by 1/30 s of the real frequency at every RenderFrame. Patched at
        # the initial breakpoint, before the game's first call, so its base is the stub's 0.
        freq = ctypes.c_int64()
        k32.QueryPerformanceFrequency(ctypes.byref(freq))
        step = freq.value // CLOCK_HZ
        lines += ['.foreach /pS 5 /ps 99 (a {.dvalloc 1000}) { r $t9 = a }',
                  'eb @$t9 48 8b 05 09 00 00 00 48 89 01 b8 01 00 00 00 c3',
                  'eq @$t9+10 0',
                  'eq pirates64!_imp_QueryPerformanceCounter @$t9',
                  '.printf "clock stub at %p\\n", @$t9',
                  'dq pirates64!_imp_QueryPerformanceCounter L1',
                  # timeGetTime: stub + 0x40 (mov eax, [rip + 0x1a]; inc dword [rip + 0x14]; ret), counter at
                  # stub + 0x60: +1 ms per call; every RenderFrame sets it to the frame base $t17 (+TGT_FRAME_MS a
                  # frame), as the original side.
                  'eb @$t9+40 8b 05 1a 00 00 00 ff 05 14 00 00 00 c3',
                  'ed @$t9+60 0',
                  'r $t17 = 0',
                  'eq pirates64!_imp_timeGetTime @$t9+40',
                  'dq pirates64!_imp_timeGetTime L1']
    lines += [
        # $t18: the game thread (the one arming the pins); rand / srand of other threads are left alone, as dump.py.
        'r $t18 = 0',
        'bp /1 pirates64!InitializeWorld ".echo InitializeWorld entered; r $t2 = 2; r $t18 = @$tid; be 1; gc"',
        'bp pirates64!rand+9 ".if ((@$t2 == 2) & (@$tid == @$t18)) { ed @rax+28 @$t1; r $t12 = @rax; r $t2 = 1; bd 1; '
        '.echo rand state seeded }; gc"',
        'bp pirates64!srand ".if ((@$t2 == 1) & (@$tid == @$t18)) { r rcx = @$t1 + @$t0 + 1; r $t0 = @$t0 + 1; '
        '.echo srand pinned } .elsif (@$t2 == 1) { .printf \\"srand on thread %x left alone\\n\\", @$tid }; gc"',
    ]
    warm = bool(v.get('warm'))
    ret = 'r rip = poi(@rsp); r rsp = @rsp + 8; '
    # The input-log clock to its never-run state (CLOCK_STATE), as the original side does.
    reset = ''
    if CLOCK_RESET[0]:
        cmd = {8: 'eq', 4: 'ed', 1: 'eb'}
        reset = ''.join(('%s pirates64!%s 0x%x; ' % (cmd[size], name, value)) if size in cmd else
                        ('f pirates64!%s L0n%d 0x%x; ' % (name, size, value)) for name, size, value in CLOCK_STATE) + \
            '.echo clock reset; '
        # The water sparkles' seeds (see SPARKLE_SEED), when the water exists.
        reset += ('.if (poi(pirates64!g_pWater) != 0) { %s.echo water sparkle seeds pinned }; ' % ''.join(
            'ed poi(pirates64!g_pWater) + 0x%x 0x%x; ' % (OURS_SPARKLES + i * OURS_SPARKLE_SIZE + OURS_SPARKLE_SEED,
                                                         SPARKLE_SEED + i) for i in range(SPARKLE_COUNT)))
        if v['gate'][1] != 'PlayCareer':
            lines.append('bp /1 pirates64!PlayCareer "%sgc"' % reset)
    gate_reset = reset if (v['gate'][1] == 'PlayCareer' or v['action'] not in (6, 0)) else ''
    if v['gate'][1]:
        # Paths without InitializeWorld (the developer screens) arm the random pins at the view's entry; after the
        # warm-up they are armed again there (be 1: the rand+9 breakpoint disabled itself after the first seeding).
        arm = 'r $t2 = 2; r $t18 = @$tid; be 1; ' if v['action'] not in (6, None) else ''
        if warm:
            # Counted only once the warm-up is over ($t5 4: the tavern view's first tavern is the warm-up's).
            lines.append('bp pirates64!%s ".if ((@$t5 == 4) & (@$t3 == 0)) { r $t3 = 1; %s%s.echo view entered }; '
                         'gc"' % (v['gate'][1], arm, gate_reset))
        else:
            lines.append('bp /1 pirates64!%s "r $t3 = 1; %s%s.echo view entered; gc"' % (v['gate'][1], arm,
                                                                                         gate_reset))
    if v.get('no_wait'):
        lines.append('bp pirates64!WaitForKey "r rax = 0; r rip = poi(@rsp); r rsp = @rsp + 8; gc"')
    if warm:
        # The warm-up's state in $t5: 0 start, 1 in the tavern, 2 sailing ($t11 counts the frames), 3 back at the
        # main menu, 4 the view. $t6 counts the view's answered boxes.
        lines += ['r $t5 = 0', 'r $t6 = 0', 'r $t11 = 0']
        lines.append('bp pirates64!ShowTownCard ".if (@ecx != 0n10) { .if (@$t5 == 0) { r $t5 = 1; r rax = 1; ' + ret +
                     '.echo warm-up: card -> tavern } .elsif (@$t5 == 1) { ' +
                     ('r $t5 = 4; r rax = 0n%d; ' % v['town'] + ret + '.echo warm-up: card -> the view } }; gc"'
                      if v.get('town') is not None else
                      'r $t5 = 2; r $t11 = 0; r rax = 6; ' + ret + '.echo warm-up: card -> sail away } }; gc"'))
        lines.append('bp pirates64!ChooseTavernPerson ".if (@$t5 == 1) { r rax = 0x%x; ' % TC_LEAVE + ret +
                     '.echo warm-up: tavern -> leave }; gc"')
        lines.append('bp pirates64!ShowMessageBox ".if (@$t5 == 1) { r rax = 0xffffffff; ' + ret +
                     '.echo warm-up: tavern box -> leave } .elsif (@$t5 == 3) { eb pirates64!s_mainMenuActions 0n%d; '
                     'r $t5 = 4; r rax = 0; ' % (v['action'] if v['action'] is not None else 0) + ret +
                     '.echo warm-up: main menu -> the view } .elsif ((@$t5 == 4) & (@$t6 < 0n%d)) { r $t6 = @$t6 + 1; '
                     'r rax = 0; ' % v.get('boxes', 0) + ret + '.echo message box answered }; gc"')
    elif v.get('boxes'):
        # The first N message boxes after the view's entry return 0 at once ($t6 counts them). With boxes_skip (the
        # entry function is inlined on our side): the boxes after the first `boxes_skip` ones ($t8 counts all).
        lines.append('r $t6 = 0')
        lines.append('r $t8 = 0')
        when = '(@$t8 >= 0n%d)' % v['boxes_skip'] if v.get('boxes_skip') is not None else '(@$t3 != 0)'
        lines.append('bp pirates64!ShowMessageBox ".if (%s & (@$t6 < 0n%d)) { r $t6 = @$t6 + 1; r rax = 0; '
                     'r rip = poi(@rsp); r rsp = @rsp + 8; .echo message box answered }; r $t8 = @$t8 + 1; gc"'
                     % (when, v['boxes']))
    if v.get('town') is not None and not warm:
        # ShowTownCard(timeout = ECX, ...): the first waiting card (not the polled form, 10) returns the choice at once.
        lines.append('r $t5 = 0')
        lines.append('bp pirates64!ShowTownCard ".if ((@$t5 == 0) & (@ecx != 0n10)) { r $t5 = 1; r rax = 0n%d; '
                     'r rip = poi(@rsp); r rsp = @rsp + 8; %s.echo town card answered }; gc"'
                     % (v['town'], 'r $t3 = 1; ' if v.get('gate_town') else ''))
    # Per frame after the gate: the fade's clock (the previous frame's dt as a double, the flash's duration and
    # elapsed as floats, its capture pointer), printed raw and decoded by parse_flash.
    flash = ('.printf \\"FLASH %d %p %x %x %p\\n\\", @$t4, qwo(pirates64!g_elapsedScaledInputLogTimeSecs), '
             'dwo(poi(pirates64!g_pScreenFlash)), dwo(poi(pirates64!g_pScreenFlash) + 4), '
             'poi(poi(pirates64!g_pScreenFlash) + 10); '
             '.printf \\"SHIP %d %x %x %x %x\\n\\", @$t4, dwo(pirates64!g_ships + c), dwo(pirates64!g_ships + 10), '
             'dwo(pirates64!g_ships + 14), dwo(pirates64!g_ships + 18); ')
    # The CRT rand state first ($t12: the ptd the rand+9 breakpoint saw; before the first seeding it points at
    # g_ships - 0x28, so the value is meaningless but readable).
    flash += ('.printf \\"STATE %d %x' + ' %x' * len(STATE) + '\\n\\", @$t4, dwo(@$t12 + 0x28), ' +
              ', '.join('%s(pirates64!%s + 0x%x)' % ('wo' if size == 2 else 'dwo', name, off)
                        for _c, name, off, size in STATE) + '; ')
    tick = ('eq @$t9+10 qwo(@$t9+10)+0n%d; r $t17 = @$t17 + 0n%d; ed @$t9+60 @$t17; ' % (step, TGT_FRAME_MS)
            if step else '')
    if PARTICLES[0]:
        # The particle updates / emissions of RenderFrames 1..N: PART records (Gamebryo 1.2.2 x64 layouts:
        # NiObjectNET name +0x10, NiAVObject parent +0x38; NiTimeController flags +0x10, last time +0x28, scaled time
        # +0x30, target +0x38; NiParticleSystemController first-time +0x114, last emit +0x118; NiPSysModifier
        # target +0x20). The time argument is xmm1's low float.
        def chain(levels=8):
            s = ''
            for _ in range(levels):
                s = ('.if (@$t13) { .if (poi(@$t13 + 0x10)) { .printf \\" /%ma\\", poi(@$t13 + 0x10) }; '
                     'r $t13 = poi(@$t13 + 0x38); ' + s + '}; ')
            return s
        when = '(@$t3 != 0) & (@$t4 >= 1) & (@$t4 <= 0n%d)' % PARTICLES[0]
        lines.append('bp pirates64!NiParticleSystemController::Update ".if (%s) { r $t13 = poi(@rcx + 0x38); '
                     '.printf \\"PART %%d Update %%p %%x %%x %%x %%x %%x %%x %%p NAMES\\", @$t4, @rcx, '
                     '@xmm1l & 0xffffffff, wo(@rcx + 0x10), dwo(@rcx + 0x30), dwo(@rcx + 0x28), by(@rcx + 0x114), '
                     'dwo(@rcx + 0x118), @$t13; %s.printf \\" END\\" }; gc"' % (when, chain()))
        lines.append('bp pirates64!NiParticleSystemController::AddNewParticle ".if (%s) { '
                     '.printf \\"PART %%d AddNewParticle %%p 0 0 0 0 0 0 0 NAMES END\\", @$t4, @rcx }; gc"' % when)
        lines.append('bp pirates64!NiPSysEmitter::EmitParticles ".if (%s) { r $t13 = poi(@rcx + 0x20); '
                     '.printf \\"PART %%d EmitParticles %%p %%x %%x 0 0 0 0 %%p NAMES\\", @$t4, @rcx, '
                     '@xmm1l & 0xffffffff, @r8 & 0xffff, @$t13; '
                     '%s.printf \\" END\\" }; gc"' % (when, chain()))
    if GRAVITY[0]:
        # NiPSysGravityModifier::Update(this = rcx, time = xmm1, data = r8): GRAV records with MXCSR, the target
        # system's name chain (NiPSysModifier target +0x20; names +0x10, parent +0x38) and every particle's
        # age / life span / last update (NiPSysData active +0x70, info +0x88, stride 0x28).
        gchain = ''
        for _ in range(8):
            gchain = ('.if (@$t13) { .if (poi(@$t13 + 0x10)) { .printf \\" /%ma\\", poi(@$t13 + 0x10) }; '
                      'r $t13 = poi(@$t13 + 0x38); ' + gchain + '}; ')
        lines.append('bp pirates64!NiPSysGravityModifier::Update ".if ((@$t3 != 0) & (@$t4 >= 0n%d) & '
                     '(@$t4 <= 0n%d)) { r $t13 = poi(@rcx + 0x20); .printf \\"GRAV %%d %%p %%x %%x %%x NAMES\\", '
                     '@$t4, @rcx, @xmm1l & 0xffffffff, wo(@r8 + 0x70), @mxcsr; %s.printf \\" PARTS\\"; '
                     'r $t16 = poi(@r8 + 0x88); .for (r $t15 = 0; @$t15 < wo(@r8 + 0x70); r $t15 = @$t15 + 1) { '
                     '.printf \\" %%x %%x %%x\\", dwo(@$t16 + @$t15 * 0x28 + 0x18), dwo(@$t16 + @$t15 * 0x28 + 0x1c), '
                     'dwo(@$t16 + @$t15 * 0x28 + 0x20) }; .printf \\" END\\" }; gc"'
                     % (GRAVITY[0][0], GRAVITY[0][1], gchain))
    if PIN_KEYS[0]:
        # GetAsyncKeyState returns 0 (never held), as the original side's IAT stub. The headless script's own held
        # keys are answered before this (platform/HeadlessScript's HeadlessGetAsyncKeyState).
        lines.append('bu user32!GetAsyncKeyState "r rax = 0; r rip = poi(@rsp); r rsp = @rsp + 8; gc"')
    if SYNC_LOADS[0]:
        # SceneModel::Load(this, path, flags = R8): SMF_BACKGROUND off (see SYNC_LOADS).
        lines.append('bp pirates64!SceneModel::Load "r r8 = @r8 & 0xfffffffffffffffe; gc"')
    for k, spec in enumerate(EXTRA_BP[0] or ()):
        # --extra-bp NAME: an EXTRABP line (thread, RenderFrame count) at every entry of pirates64!NAME. NAME:mod (a
        # NiPSysModifier method, this in RCX): also the modifier's name (+0x10) and its target system's (+0x20 -> +0x10).
        mod = spec.endswith(':mod')
        if spec.endswith(':stack'):
            # NAME:stack: the first entry only, with the stack (then the breakpoint goes).
            lines.append('bp%d /1 pirates64!%s ".printf \\"EXTRABP %s %%x %%d STACK\\n\\", @$tid, @$t4; kpn 40; gc"'
                         % (80 + k, spec[:-6], spec[:-6]))
            continue
        name = spec[:-4] if mod else spec
        lines.append('bp%d pirates64!%s ".printf \\"EXTRABP %s %%x %%d%s\\n\\", @$tid, @$t4%s; gc"'
                     % (80 + k, name, name, ' %ma %ma' if mod else '',
                        ', poi(@rcx + 0x10), poi(poi(@rcx + 0x20) + 0x10)' if mod else ''))
    if TRACE_RAND[0] is not None:
        # rand()'s callers between RenderFrame N and N + 1 after the gate: RANDCALL lines. Breakpoint 99 starts
        # disabled; the RenderFrame breakpoint enables it for that one frame (a condition on every rand call of
        # every frame is far too slow in the particle-heavy scenes).
        lines.append('bp99 pirates64!rand ".printf \\"RANDCALL %x %d \\", @$tid, @$t4; ln poi(@rsp); gc"')
        lines.append('bd 99')
    if warm:
        # Sailing after the warm-up's "sail away": after warm_frames, the view (sailing_warm) or the career quit to
        # the main menu (g_bQuitting + g_bAudioDuringQuit, as the original side does).
        key = v.get('key')
        if key:
            # The sailing loop's next GetInput returns the view's key ($t5 5 -> 4).
            lines.append('bp pirates64!GetRawInput ".if (@$t5 == 5) { r $t5 = 4; r $t3 = 1; r rax = 0x%x; ' % key + ret +
                         '.echo GetInput answered }; gc"')
        done = ('r $t5 = 5; .echo warm-up done: the key next' if key else
                'r $t3 = 1; r $t5 = 4; .echo warm-up done: the view' if v['action'] is None else
                'eb pirates64!g_bQuitting 1; eb pirates64!g_bAudioDuringQuit 1; r $t5 = 3; '
                '.echo warm-up done: career quit to the main menu')
        tick += ('.if (@$t5 == 2) { r $t11 = @$t11 + 1; .if (@$t11 >= 0n%d) { %s } }; '
                 % (v['warm_frames'], done))
    if TRACE_RAND[0] is not None:
        flash = ('.if (@$t4 == 0n%d) { be 99 } .elsif (@$t4 == 0n%d) { bd 99 }; '
                 % (TRACE_RAND[0], TRACE_RAND_END[0] + 1)) + flash
    # The whole .data (with .bss) at the first RenderFrame after the gate, for gatediff.py.
    import pefile
    pe = pefile.PE(os.path.join(OURS_DIR, 'pirates64.exe'), fast_load=True)
    sec = [s for s in pe.sections if s.Name.rstrip(b'\0') == b'.data'][0]
    gate_bin = os.path.join(TRACES, view, side + '_gate.bin').replace('\\', '/')
    pokes = ''.join('%s pirates64!%s 0x%x; .echo poked %s; ' % ({4: 'ed', 1: 'eb'}[size], name, value, name)
                    for name, size, value in v.get('pokes', ()))
    flash = ('.if (@$t4 == 1) { .writemem \\"%s\\" pirates64+0x%x L?0x%x; %s}; '
             % (gate_bin, sec.VirtualAddress, sec.Misc_VirtualSize, pokes)) + flash
    lines.append('bp pirates64!RenderFrame "' + tick + '.if (@$t3) { r $t4 = @$t4 + 1; ' + flash +
                 '.if (@$t4 >= 0n%d) { .echo exiting; r rcx = 0; r rip = kernel32!ExitProcess } }; gc"' % frames)
    lines += ['g', 'kpn 40', 'q']
    return lines


def parse_flash(log):
    """The FLASH lines cdb printed: [(frame, dt, duration, elapsed, active)]."""
    rows = []
    if not os.path.exists(log):
        return rows
    import re
    text = open(log, encoding='utf-8', errors='replace').read()
    # cdb does not end the records with a newline: they are found anywhere in the log.
    for m in re.finditer(r'FLASH (\d+) ([0-9a-f`]+) ([0-9a-f]+) ([0-9a-f]+) ([0-9a-f`]+)', text):
        f = ('FLASH',) + m.groups()
        if True:
            try:
                dt = struct.unpack('<d', int(f[2].replace('`', ''), 16).to_bytes(8, 'little'))[0]
                dur = struct.unpack('<f', int(f[3], 16).to_bytes(4, 'little'))[0]
                el = struct.unpack('<f', int(f[4], 16).to_bytes(4, 'little'))[0]
                rows.append((int(f[1]), dt, dur, el, int(f[5].replace('`', ''), 16) != 0))
            except ValueError:
                pass
    return rows


def parse_ship(log):
    """The SHIP records cdb printed: [(frame, x, y, heading, speed)] (signed)."""
    import re
    rows = []
    if not os.path.exists(log):
        return rows
    text = open(log, encoding='utf-8', errors='replace').read()
    for m in re.finditer(r'SHIP (\d+) ([0-9a-f]+) ([0-9a-f]+) ([0-9a-f]+) ([0-9a-f]+)', text):
        vals = [int(g, 16) for g in m.groups()[1:]]
        rows.append((int(m.group(1)),) + tuple(v - (1 << 32) if v >= 1 << 31 else v for v in vals))
    return rows


_state_rvas = {}


def state_rva(name):
    if name not in _state_rvas:
        import symbols
        _state_rvas[name] = symbols.rva(name)
    return _state_rvas[name]


def parse_state(log):
    """The STATE records cdb printed: [(frame, values...)] (signed, per STATE's sizes)."""
    import re
    rows = []
    if not os.path.exists(log):
        return rows
    text = open(log, encoding='utf-8', errors='replace').read()
    # STATE <frame> <rand state> <STATE values...>
    pat = r'STATE (\d+) ([0-9a-f]+)' + r' ([0-9a-f]+)' * len(STATE)
    for m in re.finditer(pat, text):
        vals = []
        for (_c, _n, _o, size), g in zip(STATE, m.groups()[2:]):
            v = int(g, 16) & ((1 << (8 * size)) - 1)
            vals.append(v - (1 << (8 * size)) if v >= 1 << (8 * size - 1) else v)
        rows.append((int(m.group(1)), int(m.group(2), 16) & 0xffffffff) + tuple(vals))
    return rows


def write_state(view, side, rows):
    """traces/<view>/<side>_state.tsv: per frame after the gate, the STATE globals."""
    with open(os.path.join(TRACES, view, side + '_state.tsv'), 'w') as f:
        f.write('frame\trandState\t' + '\t'.join(c for c, _n, _o, _s in STATE) + '\n')
        for row in rows:
            f.write('\t'.join(str(x) for x in row) + '\n')


def write_gravity(view, side, rows):
    """traces/<view>/<side>_gravity.tsv: every NiPSysGravityModifier::Update of the logged frames: frame, modifier,
    time, active particles, the FPU state (original: x87 control word; ours: MXCSR), the system's name chain, and each
    particle's age / life span / last update."""
    with open(os.path.join(TRACES, view, side + '_gravity.tsv'), 'w', encoding='utf-8') as f:
        f.write('frame\tmodifier\ttime\tactive\tfpu\tsystem\tparticles (age/lifeSpan/lastUpdate)\n')
        for row in rows:
            f.write('\t'.join(str(x) for x in row) + '\n')


def parse_gravity(log):
    """The GRAV records cdb printed (ours)."""
    import re
    rows = []
    if not os.path.exists(log):
        return rows
    text = open(log, encoding='utf-8', errors='replace').read()

    def fl(h):
        return '%.9g' % struct.unpack('<f', (int(h, 16) & 0xffffffff).to_bytes(4, 'little'))[0]
    for m in re.finditer(r'GRAV (\d+) ([0-9a-f`]+) ([0-9a-f]+) ([0-9a-f]+) ([0-9a-f]+) NAMES(.*?) PARTS(.*?) END', text):
        fr, this, t, active, mx, names, parts = m.groups()
        vals = parts.split()
        ps = ['%s/%s/%s' % (fl(vals[i]), fl(vals[i + 1]), fl(vals[i + 2])) for i in range(0, len(vals) - 2, 3)]
        rows.append((int(fr), this.replace('`', ''), fl(t), int(active, 16), '%04x' % int(mx, 16),
                     '/'.join(n for n in names.split(' /') if n.strip()).strip(), ' '.join(ps)))
    return rows


PARTICLE_COLUMNS = ('frame', 'call', 'this', 'time', 'flags', 'scaledTime', 'lastTime', 'firstTime', 'lastEmit',
                    'target', 'target names (up to the root)')


def write_particles(view, side, rows):
    """traces/<view>/<side>_particles.tsv: every particle update / emission of the logged frames, in call order."""
    with open(os.path.join(TRACES, view, side + '_particles.tsv'), 'w', encoding='utf-8') as f:
        f.write('\t'.join(PARTICLE_COLUMNS) + '\n')
        for row in rows:
            f.write('\t'.join(str(x) for x in row) + '\n')


def parse_particles(log):
    """The PART records cdb printed (ours): rows as write_particles takes them."""
    import re
    rows = []
    if not os.path.exists(log):
        return rows
    text = open(log, encoding='utf-8', errors='replace').read()
    for m in re.finditer(r'PART (\d+) (\w+) ([0-9a-f`]+) ([0-9a-f]+) ([0-9a-f]+) ([0-9a-f]+) ([0-9a-f]+) ([0-9a-f]+) '
                         r'([0-9a-f]+) ([0-9a-f`]+) NAMES(.*?) END', text):
        fr, kind, this, t, flags, scaled, last, first, last_emit, target, names = m.groups()

        def fl(h):
            return '%.9g' % struct.unpack('<f', (int(h, 16) & 0xffffffff).to_bytes(4, 'little'))[0]
        if kind == 'Update':
            rows.append((int(fr), kind, this.replace('`', ''), fl(t), '%x' % (int(flags, 16) & 0xffff), fl(scaled),
                         fl(last), int(first, 16) & 0xff, fl(last_emit), target.replace('`', ''),
                         '/'.join(n for n in names.split(' /') if n.strip()).strip()))
        elif kind == 'AddNewParticle':
            rows.append((int(fr), kind, this.replace('`', ''), '', '', '', '', '', '', '', ''))
        else:
            rows.append((int(fr), kind, this.replace('`', ''), fl(t), '%d' % (int(flags, 16) & 0xffff), '', '', '', '', target.replace('`', ''),
                         '/'.join(n for n in names.split(' /') if n.strip()).strip()))
    return rows


def write_ship(view, side, rows):
    """traces/<view>/<side>_ship.tsv: per frame after the gate, the player's ship as the game holds it."""
    with open(os.path.join(TRACES, view, side + '_ship.tsv'), 'w') as f:
        f.write('frame\txPosHi\tyPosHi\theading\tspeed\n')
        for row in rows:
            f.write('\t'.join(str(x) for x in row) + '\n')


def write_flash(view, side, rows):
    """traces/<view>/<side>_flash.tsv: per frame after the gate, dt, the flash's duration / elapsed, and the alpha
    UpdateScreenFlash will give (1 - (elapsed + dt) / duration) * 255 while a capture is held."""
    with open(os.path.join(TRACES, view, side + '_flash.tsv'), 'w') as f:
        f.write('frame\tdt_prev\tduration\telapsed\tactive\n')
        for fr, dt, dur, el, active in rows:
            f.write('%d\t%.6f\t%.4f\t%.4f\t%d\n' % (fr, dt, dur, el, active))


def foreground():
    """The foreground window, its process id and title (to tell a change by the run from the user's own)."""
    u32 = ctypes.WinDLL('user32')
    u32.GetForegroundWindow.restype = ctypes.c_void_p
    hwnd = u32.GetForegroundWindow()
    pid = ctypes.c_ulong()
    u32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
    title = ctypes.create_unicode_buffer(256)
    u32.GetWindowTextW(ctypes.c_void_p(hwnd), title, 256)
    return (hwnd, pid.value, title.value)


def capture_ours(view, seed, frames, timeout, exe_dir, dxvk, no_resync=False):
    v = VIEWS[view]
    side = side_name(('ours_dxvk' if dxvk else 'ours') + ('_noresync' if no_resync else ''))
    env = dict(os.environ)
    env.update(prepare_ours(exe_dir, dxvk))
    if no_resync:
        env['PIRATES_D3DX_RESYNC'] = '0'  # the engine's D3DX state resync off (render lane): the original's leftovers
    trace = trace_path(view, side)
    if os.path.exists(trace):
        os.remove(trace)
    env['TRACE_FILE'] = trace
    script = os.path.join(OURS_DIR, 'cdb_%s.txt' % view)
    with open(script, 'w') as f:
        f.write('\n'.join(cdb_script(view, seed, frames, side)) + '\n')
    log = os.path.join(OURS_DIR, 'cdb_%s.log' % view)
    if os.path.exists(log):
        os.remove(log)
    exe = os.path.join(OURS_DIR, 'pirates64.exe')
    args = [CDB, '-logo', log, '-G', '-y', OURS_DIR, '-cf', script, exe, '/headlesstest']
    if v['mode']:
        args += ['/mode=' + v['mode'], '/script=menu.txt']
    elif v.get('script'):
        args += ['/script=menu.txt']
    fg = foreground()
    t0 = time.time()
    p = subprocess.Popen(args, cwd=OURS_DIR, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, creationflags=0x08000000)  # CREATE_NO_WINDOW
    killed = False
    try:
        p.wait(timeout)
    except subprocess.TimeoutExpired:
        killed = True
    finally:
        if p.poll() is None:
            p.kill()
        # Only the game this run started: the child of our cdb, and exactly our run folder's exe (a sibling folder
        # such as RenderOracleOurs_probe belongs to someone else).
        exe_path = os.path.join(OURS_DIR, 'pirates64.exe')
        for _ in range(50):
            ps = ("Get-CimInstance Win32_Process -Filter \"Name='pirates64.exe' AND ParentProcessId=%d\" | "
                  "Where-Object { $_.ExecutablePath -eq '%s' } | "
                  "ForEach-Object { Stop-Process -Id $_.ProcessId -Force; $_.ProcessId }" % (p.pid, exe_path))
            if not subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True,
                                  text=True).stdout.strip():
                break
            time.sleep(0.2)
    meta = {'view': view, 'side': side, 'seed': seed, 'frames': frames, 'seconds': round(time.time() - t0, 1),
            'killed_after_timeout': killed, 'exe_dir': exe_dir,
            'trace': trace, 'trace_bytes': os.path.getsize(trace) if os.path.exists(trace) else None,
            'cdb_log': log}
    note_foreground(meta, fg)
    write_flash(view, side, parse_flash(log))
    write_ship(view, side, parse_ship(log))
    write_state(view, side, parse_state(log))
    if PARTICLES[0]:
        write_particles(view, side, parse_particles(log))
    if GRAVITY[0]:
        write_gravity(view, side, parse_gravity(log))
    with open(os.path.join(TRACES, view, side + '.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    return meta


def note_foreground(meta, before):
    after = foreground()
    meta['foreground'] = {'before': before, 'after': after}
    if after[0] != before[0]:
        print(ascii('*** the foreground window changed during the run: pid %d -> pid %d' % (before[1], after[1])))


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('side', choices=['original', 'ours', 'views'])
    p.add_argument('view', nargs='?')
    p.add_argument('--seed', type=int, default=1)
    p.add_argument('--frames', type=int)
    p.add_argument('--timeout', type=float, default=240)
    p.add_argument('--dxvk', action='store_true', help='ours: chain the wrapper to DXVK instead of the system d3d9')
    p.add_argument('--gravity', help='A-B: log NiPSysGravityModifier::Update (particles, FPU state) in RenderFrames '
                   'A..B (<side>_gravity.tsv)')
    p.add_argument('--no-clock-reset', action='store_true',
                   help='do not reset the input-log clock at the career start / the gate (CLOCK_STATE)')
    p.add_argument('--particles', type=int, help='log particle updates / emissions of RenderFrames 1..N '
                   '(<side>_particles.tsv)')
    p.add_argument('--real-keys', action='store_true', help='let GetAsyncKeyState read the real keyboard')
    p.add_argument('--async-loads', action='store_true', help='leave background model loads in the background')
    p.add_argument('--extra-bp', action='append', help='ours: log every entry of this function with its frame')
    p.add_argument('--trace-rand', help='log rand()\'s callers between RenderFrame N and N + 1 (N-M: N to M + 1)')
    p.add_argument('--no-resync', action='store_true', help='ours: PIRATES_D3DX_RESYNC=0 (side <side>_noresync)')
    p.add_argument('--real-clock', action='store_true',
                   help='do not pin the game clock (default: every RenderFrame is 1/30 s of game time on both sides)')
    p.add_argument('--exe-dir', help='ours: where pirates64.exe and its DLLs are copied from (default: the newest '
                   'of build/devbuild_render/x64 and build/msbuild/x64/Release)')
    p.add_argument('--wait', type=int, default=1800, help='seconds to wait for a foreign Pirates! to end')
    p.add_argument('--size', default='1024x768', help='window and back buffer size, WxH (both sides)')
    a = p.parse_args()
    SIZE[:] = [int(x) for x in a.size.lower().split('x')]
    PIN_CLOCK[0] = not a.real_clock
    EXTRA_BP[0] = a.extra_bp
    SYNC_LOADS[0] = not a.async_loads
    PIN_KEYS[0] = not a.real_keys
    if a.trace_rand:
        lo, _, hi = a.trace_rand.partition('-')
        TRACE_RAND[0] = int(lo)
        TRACE_RAND_END[0] = int(hi or lo)
    PARTICLES[0] = a.particles
    GRAVITY[0] = tuple(int(x) for x in a.gravity.split('-')) if a.gravity else None
    CLOCK_RESET[0] = not a.no_clock_reset
    if a.side == 'views':
        for k, v in VIEWS.items():
            print('%-14s %s' % (k, v['about']))
        return
    if a.view not in VIEWS:
        sys.exit('views: ' + ', '.join(VIEWS))
    frames = a.frames or VIEWS[a.view]['frames']
    wait_for_user(a.wait)
    if a.side == 'original':
        fg = foreground()
        meta = capture_original(a.view, a.seed, frames, a.timeout)
        note_foreground(meta, fg)
    else:
        meta = capture_ours(a.view, a.seed, frames, a.timeout, a.exe_dir or newest_exe_dir(), a.dxvk,
                           a.no_resync)
    print(json.dumps({k: meta.get(k) for k in ('view', 'side', 'frames', 'result', 'fault', 'exit_code', 'trace',
                                               'trace_bytes', 'killed_after_timeout', 'seconds')}, indent=1))


if __name__ == '__main__':
    main()
