"""The original side of the logic oracle: run the GOG Pirates!.exe under tools/oracle/dbg.py, drive it to the logic
of a scenario with breakpoints and register writes (no input is synthesised), pin the CRT's random state, and dump
the scenario's regions (tools/oracle/regions.py) before and after.

    python tools/oracle/dump.py worldgen <seed> [<seed> ...] [--timeout S]
    python tools/oracle/dump.py monthly <seed> [...] [--months N]

Output: build/oracle/<scenario>/<seed>/original/<phase>/<region>.bin + manifest.json, and run.json. Phases:
worldgen before / after; monthly start, month01 .. monthNN.

The run directory is build/oracle/PiratesOracle: a copy of the pinned exe, the GOG install's DLLs, and junctions to
the repo's Assets/ (so both sides read the same FPKs) and the GOG install's miles/ and custom/. The game keeps its
settings in "My Documents\\My Games\\<run directory name>"; Config.ini there is written by this script (windowed
800 x 600, no sound, no intro) before every run. tests/logic/README.md lists what is skipped.

Random state (msvcr71.dll's per-thread _holdrand, _tiddata + 0x14):
  - the seed is written into the game thread's _holdrand at its first rand() after the scenario's entry
    breakpoint (a breakpoint after rand's call to _getptd, where EAX is the thread's _tiddata);
  - the k-th srand() of the game thread inside the scenario gets SRAND_ARG(seed, k) instead of its argument
    (InitializeWorld reseeds from the clock twice: MarkRandomSettlement and MarkRandomMission).
Our side (tests/logic) applies the same rule, so the two runs consume one and the same LCG stream.
"""
import argparse
import csv
import ctypes
import ctypes.wintypes as wt
import struct
import json
import os
import shutil
import subprocess
import sys
import threading
import time

import pefile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import dbg  # noqa: E402
import regions  # noqa: E402
import variants  # noqa: E402
from pirlib import paths  # noqa: E402

BASE = 0x400000
GOG_INSTALL = r"D:\games\Sid Meier's Pirates"
RUN_DIR = os.path.join(paths.BUILD, 'oracle', 'PiratesOracle')
TIDDATA_HOLDRAND = 0x14
IAT_RAND = 0x2c0304   # msvcr71.dll!rand in the import address table
IAT_SRAND = 0x2c0350  # msvcr71.dll!srand
IAT_GET_ASYNC_KEY_STATE = 0x2c039c  # user32.dll!GetAsyncKeyState


def SRAND_ARG(seed, k):
    return (seed + k + 1) & 0xffffffff


CONFIG_INI = """[User Settings]
WindowWidth=800
WindowHeight=600
FullScreen=0
AudioSystem=0
SkipIntro=1
SkipMovie=1
DisplayShadows=0
AdvancedLighting=0
WaterDetail=0
WorldDetail=0
ObjectDetail=0
"""


def user_game_dir():
    docs = subprocess.run(['powershell', '-NoProfile', '-Command', "[Environment]::GetFolderPath('MyDocuments')"],
                          capture_output=True, text=True).stdout.strip()
    return os.path.join(docs, 'My Games', os.path.basename(RUN_DIR))


def prepare_run_dir():
    os.makedirs(RUN_DIR, exist_ok=True)
    exe = os.path.join(RUN_DIR, 'Pirates!.exe')
    if not os.path.exists(exe) or os.path.getsize(exe) != os.path.getsize(paths.EXE):
        shutil.copyfile(paths.EXE, exe)
    for dll in ('Mss32.dll', 'binkw32.dll', 'msvcr71.dll', 'msvcp71.dll'):
        dst = os.path.join(RUN_DIR, dll)
        if not os.path.exists(dst):
            shutil.copyfile(os.path.join(GOG_INSTALL, dll), dst)
    for name, target in (('Assets', os.path.join(paths.ROOT, 'Assets')), ('miles', os.path.join(GOG_INSTALL, 'miles')),
                         ('custom', os.path.join(GOG_INSTALL, 'custom'))):
        link = os.path.join(RUN_DIR, name)
        if not os.path.exists(link):
            subprocess.run(['cmd', '/c', 'mklink', '/J', link, target], check=True, capture_output=True)
    udir = user_game_dir()
    os.makedirs(udir, exist_ok=True)
    with open(os.path.join(udir, 'Config.ini'), 'w', newline='\r\n') as f:
        f.write(CONFIG_INI)
    return exe


OTHER_GAMES = ('pirates64.exe', 'pirates32.exe', 'pirates!.exe')
OTHER_GAMES_WAIT = 1800  # seconds
OTHER_GAMES_POLL = 2     # seconds, during a run


_GONE = ''


def _image_path(pid):
    """The process's executable, _GONE when it has ended meanwhile, None when it cannot be read."""
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.OpenProcess.restype = wt.HANDLE
    h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return _GONE if ctypes.get_last_error() == 87 else None  # ERROR_INVALID_PARAMETER: no such process
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(len(buf))
        return buf.value if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)) else None
    finally:
        k32.CloseHandle(h)


# The workers' harness runs live under build/ and are not the user's game; build/msbuild/x64/Release (the modern
# build) is the user's like any install outside build/.
_BUILD = os.path.normcase(os.path.abspath(paths.BUILD)) + os.sep
_USERS_BUILD = os.path.normcase(os.path.join(os.path.abspath(paths.BUILD), 'msbuild', 'x64', 'Release')) + os.sep


def _users_game(path):
    if path is None:
        return True  # not readable: assumed the user's
    p = os.path.normcase(os.path.abspath(path))
    return not p.startswith(_BUILD) or p.startswith(_USERS_BUILD)


def other_games(own_pid=None):
    """The user's Pirates! processes running (own_pid, the debuggee, and the workers' runs under build/ excepted)."""
    out = subprocess.run(['tasklist', '/fo', 'csv', '/nh'], capture_output=True, text=True).stdout.lower()
    running = set()
    for row in csv.reader(out.splitlines()):
        if len(row) > 1 and row[0] in OTHER_GAMES and row[1] != str(own_pid):
            path = _image_path(int(row[1]))
            for _ in range(5):
                # Not readable yet (a process being created, e.g. a worker's run under its debugger): asked again
                # before it counts as the user's.
                if path is not None:
                    break
                time.sleep(0.2)
                path = _image_path(int(row[1]))
            if path != _GONE and _users_game(path):
                running.add('%s (%s, %s)' % (row[0], row[1], path))
    return sorted(running)


def wait_for_other_games(note):
    """No run while a Pirates! someone else started is running (the user's game, our modern build): wait for it to
    end (half an hour at most, then give up)."""
    end = time.time() + OTHER_GAMES_WAIT
    told = False
    while True:
        running = other_games()
        if not running:
            return
        if not told:
            note('waiting: %s running' % ', '.join(running))
            told = True
        if time.time() > end:
            raise SystemExit('gave up: %s still running' % ', '.join(running))
        time.sleep(10)


def crt_exports(path):
    pe = pefile.PE(path, fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXPORT']])
    exp = {e.name.decode(): e.address for e in pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name}
    return exp['rand'], exp['srand']


def dump_regions(d, spec, out_dir, roles):
    os.makedirs(out_dir, exist_ok=True)
    manifest = []
    for name, rva, typ, count, role in spec:
        if role not in roles:
            continue
        size = regions.size(typ) * count
        raw = d.read(BASE + rva, size)
        with open(os.path.join(out_dir, name + '.bin'), 'wb') as f:
            f.write(raw)
        entry = {'name': name, 'rva': '%x' % rva, 'type': typ, 'count': count, 'size': size, 'role': role}
        if any(f == 'P' for _, f, _n in regions.LAYOUTS[typ]):
            es = regions.size(typ)
            texts = []
            for i in range(count):
                fields = dict((k, v) for k, v, _f in regions.decode(typ, raw[i * es:(i + 1) * es]))
                texts.append(d.read_cstr(fields['text']) if fields['text'] else None)
            regions.write_strings(os.path.join(out_dir, name + '.strings'), texts)
            entry['strings'] = name + '.strings'
        manifest.append(entry)
    return manifest


# Addresses in the original (gog rvas) the drivers use.
RVA_PLAY_BIK_MOVIE = 0xabb50       # PlayBikMovie: returned from at once
RVA_CHECK_SINGLE_INSTANCE = 0xfdbe0  # CheckSingleInstance(mutex name in EAX, ...; HANDLE* on the stack, ret 4)
RVA_SET_NUM_LOCK = 0xb0560         # SetNumLock (argument in BL): returned from at once
DESKTOP = None                      # a desktop of its own does not work: see Run.OFF_SCREEN
RVA_WAIT_WHILE_INACTIVE = 0x2c000  # WaitWhileInactive: returned from at once
RVA_MENU_AFTER_MODELS = 0x2b825    # the main menu, after LoadGameModels
RVA_MENU_NEW_GAME = 0x2bdca        # the main menu's new-game branch after StartNewCareer returned true
RVA_INITIALIZE_WORLD = 0x6c8d0
RVA_AFTER_INITIALIZE_WORLD = 0x2bdf9  # in the menu, after InitializeWorld(false); PlayCareer(0) follows
RVA_CAREER_STARTED = 0x72474       # PlayCareer after the warm-up loop, before the sailing loop
RVA_ON_NEW_MONTH = 0x60480         # OnNewMonth(): no arguments, plain ret
RVA_SHOW_MESSAGE_BOX = 0x30190     # waits for a key or click: returned from with 0
RVA_RETURN_PAD = 0x2c091           # int3 padding after WaitWhileInactive: the return address of the calls we make
RVA_ELAPSED_GAME_TICKS = 0x45a150
TICKS_PER_MONTH = 6000


class Run:
    """One debugged run of the game: start-up to the new game's InitializeWorld, the random pins, dumps."""

    def __init__(self, scenario, seed, out_root, timeout, log):
        self.scenario, self.seed, self.timeout, self.log_fn = scenario, seed, timeout, log
        self.spec = regions.SCENARIOS[scenario]
        self.out = os.path.join(out_root, scenario, str(seed), 'original')
        if os.path.isdir(self.out):
            shutil.rmtree(self.out)
        os.makedirs(self.out)
        self.d = dbg.Debugger(prepare_run_dir(), '', RUN_DIR, log=log, desktop=DESKTOP)
        self.game_tid = None
        self.ptd = None
        self.crt = None
        self.pin_seed = seed      # written at the next rand of the game thread
        self.srand_base = seed    # the k-th srand gets srand_base + k + 1
        self.srand_calls = []
        self.forced = {}          # function -> times returned from by force
        self.t0 = time.time()
        self.events = []
        self.manifests = {}
        self.meta = {}

    def note(self, s):
        self.events.append('%7.2f  %s' % (time.time() - self.t0, s))
        self.log_fn(s)

    def force(self, name, value=0):
        def handler(d, tid, ctx):
            self.forced[name] = self.forced.get(name, 0) + 1
            d.force_return(ctx, value)
        return handler

    def dump(self, phase, roles=('in', 'out')):
        self.manifests[phase] = dump_regions(self.d, self.spec, os.path.join(self.out, phase), roles)
        with open(os.path.join(self.out, phase, 'manifest.json'), 'w') as f:
            json.dump({'regions': self.manifests[phase]}, f, indent=1)

    def holdrand(self):
        return self.d.read_u32(self.ptd + TIDDATA_HOLDRAND) if self.ptd else None

    # ---- the random pins
    def _rand_after_getptd(self, d, tid, ctx):
        if tid != self.game_tid:
            return
        self.ptd = ctx.Eax
        d.write_u32(ctx.Eax + TIDDATA_HOLDRAND, self.pin_seed)
        self.note('first rand on the game thread: _tiddata %08x, holdrand := %d' % (ctx.Eax, self.pin_seed))
        d.clear(self.crt[0])

    def _srand_entry(self, d, tid, ctx):
        if tid != self.game_tid:
            return
        k = len(self.srand_calls)
        orig = d.read_u32(ctx.Esp + 4)
        new = (self.srand_base + k + 1) & 0xffffffff
        d.write_u32(ctx.Esp + 4, new)
        self.srand_calls.append((orig, new))
        self.note('srand #%d: argument %d -> %d' % (k, orig, new))

    def arm_pins(self):
        """rand / srand as the game calls them: their addresses from the image's import table."""
        d = self.d
        rand = d.read_u32(BASE + IAT_RAND)
        srand = d.read_u32(BASE + IAT_SRAND)
        rva_rand, rva_srand = crt_exports(os.path.join(RUN_DIR, 'msvcr71.dll'))
        if (rand - rva_rand) != (srand - rva_srand):
            raise RuntimeError("rand %x / srand %x are not msvcr71.dll's" % (rand, srand))
        self.crt = (rand + 5, srand)
        d.bp(rand + 5, self._rand_after_getptd)
        d.bp(srand, self._srand_entry)

    # ---- start-up to InitializeWorld
    def _menu_to_new_game(self, d, tid, ctx):
        self.note('main menu reached: jumping to the new-game InitializeWorld call')
        d.clear(BASE + RVA_MENU_AFTER_MODELS)
        ctx.Ebx = 0  # the menu function's zero register
        ctx.Eip = BASE + RVA_MENU_NEW_GAME

    def _worldgen_entry(self, d, tid, ctx):
        self.game_tid = tid
        self.note('InitializeWorld(%d) entered, thread %d' % (d.read_u32(ctx.Esp + 4) & 0xff, tid))
        d.clear(BASE + RVA_INITIALIZE_WORLD)
        if self.scenario == 'worldgen':
            self.dump('before')
        self.arm_pins()

    # ---- keeping the user's machine alone
    # Win32 calls that reach outside the game's own desktop (display mode, keyboard state, focus, cursor): returned
    # from at once with success. (name, stdcall argument bytes, return value.)
    SKIPPED_USER32 = [
        ('ChangeDisplaySettingsA', 8, 0), ('ChangeDisplaySettingsW', 8, 0),
        ('ChangeDisplaySettingsExA', 20, 0), ('ChangeDisplaySettingsExW', 20, 0),
        ('SendInput', 12, 0), ('keybd_event', 16, 0), ('SetKeyboardState', 4, 1),
        ('SetForegroundWindow', 4, 1), ('SetActiveWindow', 4, 0), ('BringWindowToTop', 4, 1),
        ('ClipCursor', 4, 1), ('SetCursorPos', 8, 1),
    ]
    PP_WINDOWED = 0x20         # D3DPRESENT_PARAMETERS.Windowed
    PP_REFRESH_RATE = 0x30     # D3DPRESENT_PARAMETERS.FullScreen_RefreshRateInHz
    MAX_BACK_BUFFER = (640, 480)
    D3D9_CREATE_DEVICE_SLOT = 16  # IDirect3D9::CreateDevice

    def _skip(self, name, arg_bytes, value):
        def handler(d, tid, ctx):
            self.forced[name] = self.forced.get(name, 0) + 1
            d.force_return(ctx, value, arg_bytes)
        return handler

    def _create_device(self, d, tid, ctx):
        pp = d.read_u32(ctx.Esp + 0x18)
        width, height = d.read_u32(pp), d.read_u32(pp + 4)
        windowed = d.read_u32(pp + self.PP_WINDOWED)
        info = {'width': width, 'height': height, 'windowed': windowed}
        if not windowed:
            d.write_u32(pp + self.PP_WINDOWED, 1)
            d.write_u32(pp + self.PP_REFRESH_RATE, 0)
            d.write_u32(pp, min(width, self.MAX_BACK_BUFFER[0]))
            d.write_u32(pp + 4, min(height, self.MAX_BACK_BUFFER[1]))
            info['forced_windowed'] = True
        self.meta.setdefault('create_device', []).append(info)
        self.note('IDirect3D9::CreateDevice: %dx%d windowed=%d%s' % (width, height, windowed,
                                                                      '' if windowed else ' -> forced windowed'))

    def _direct3d_created(self, d, tid, ctx):
        d.clear(ctx.Eip)
        if ctx.Eax:
            vtable = d.read_u32(ctx.Eax)
            d.bp(d.read_u32(vtable + 4 * self.D3D9_CREATE_DEVICE_SLOT), self._create_device)

    def _direct3d_create(self, d, tid, ctx):
        d.bp(d.read_u32(ctx.Esp), self._direct3d_created)

    # Direct3D 9 cannot create a device on a desktop other than the input desktop ("Unable to initialize DirectX" on
    # a desktop of our own), so the game runs on the user's desktop with its windows kept out of the way: created and
    # moved far off-screen, shown without activation, never brought to the front, no taskbar button.
    OFF_SCREEN = -32000
    WS_EX_TOOLWINDOW = 0x80
    WS_EX_NOACTIVATE = 0x08000000
    SW_SHOWNOACTIVATE = 4
    SWP_NOMOVE = 0x2
    SWP_NOACTIVATE = 0x10
    SWP_NOZORDER = 0x4
    WS_CHILD = 0x40000000

    def _create_window(self, d, tid, ctx):
        # CreateWindowExA(exStyle, class, name, style, x, y, width, height, parent, menu, instance, param)
        style = d.read_u32(ctx.Esp + 16)
        if style & self.WS_CHILD:
            return
        ex = d.read_u32(ctx.Esp + 4)
        d.write_u32(ctx.Esp + 4, ex | self.WS_EX_TOOLWINDOW | self.WS_EX_NOACTIVATE)
        d.write_u32(ctx.Esp + 20, self.OFF_SCREEN)
        d.write_u32(ctx.Esp + 24, self.OFF_SCREEN)
        self.forced['CreateWindowExA (off-screen)'] = self.forced.get('CreateWindowExA (off-screen)', 0) + 1

    def _show_window(self, d, tid, ctx):
        # ShowWindow(hwnd, cmd): anything that shows becomes "show, do not activate"
        if d.read_u32(ctx.Esp + 8) != 0:
            d.write_u32(ctx.Esp + 8, self.SW_SHOWNOACTIVATE)

    def _move_window(self, d, tid, ctx):
        # MoveWindow(hwnd, x, y, width, height, repaint): the size is kept, the place is off-screen
        d.write_u32(ctx.Esp + 8, self.OFF_SCREEN)
        d.write_u32(ctx.Esp + 12, self.OFF_SCREEN)

    def _set_window_pos(self, d, tid, ctx):
        # SetWindowPos(hwnd, after, x, y, cx, cy, flags): never activates, never reorders, never comes on-screen
        flags = d.read_u32(ctx.Esp + 28)
        if not flags & self.SWP_NOMOVE:
            d.write_u32(ctx.Esp + 12, self.OFF_SCREEN)
            d.write_u32(ctx.Esp + 16, self.OFF_SCREEN)
        d.write_u32(ctx.Esp + 28, flags | self.SWP_NOACTIVATE | self.SWP_NOZORDER)

    def _single_instance(self, d, tid, ctx):
        d.write_u32(d.read_u32(ctx.Esp + 4), 0)  # *mutex: none
        self.forced['CheckSingleInstance'] = self.forced.get('CheckSingleInstance', 0) + 1
        d.force_return(ctx, 1, 4)  # it pops its one stack argument (ret 4)

    def _message_box(self, d, tid, ctx):
        """A message box would wait for a click nobody can give: noted with its text, and answered OK."""
        text = d.read_cstr(d.read_u32(ctx.Esp + 8), 512)
        caption = d.read_cstr(d.read_u32(ctx.Esp + 12), 128)
        self.note('MessageBoxA %r: %r' % (caption, text))
        self.meta.setdefault('message_boxes', []).append([(caption or b'').decode('utf-8', 'replace'),
                                                          (text or b'').decode('utf-8', 'replace')])
        d.force_return(ctx, 1, 16)

    def _on_load_dll(self, d, name, base):
        try:
            if name == 'user32.dll':
                for fn, handler in (('MessageBoxA', self._message_box), ('CreateWindowExA', self._create_window),
                                    ('ShowWindow', self._show_window), ('MoveWindow', self._move_window),
                                    ('SetWindowPos', self._set_window_pos)):
                    addr = d.export_address(base, fn)
                    if addr:
                        d.bp(addr, handler)
                for fn, arg_bytes, value in self.SKIPPED_USER32:
                    addr = d.export_address(base, fn)
                    if addr:
                        d.bp(addr, self._skip(fn, arg_bytes, value))
            elif name == 'd3d9.dll':
                addr = d.export_address(base, 'Direct3DCreate9')
                self.note('d3d9.dll at %x, Direct3DCreate9 at %s' % (base, '%x' % addr if addr else None))
                if addr:
                    d.bp(addr, self._direct3d_create)
        except dbg.DebugError as e:
            self.note('%s at %x: %s' % (name, base, e))

    other_game = None

    def _watch_other_games(self, done):
        """A Pirates! someone else starts during the run (the user sits down to play): ours is killed at once."""
        while not done.wait(OTHER_GAMES_POLL):
            running = other_games(self.d.pid)
            if running and self.d.hproc_own:
                self.other_game = ', '.join(running)
                self.note('stopping: %s started' % self.other_game)
                ctypes.windll.kernel32.TerminateProcess(wt.HANDLE(self.d.hproc_own), 1)
                return

    def start(self, on_create=None):
        wait_for_other_games(self.note)
        self.d.on_load_dll = self._on_load_dll

        def create(d):
            # Num Lock: WinMain sets it from the state it read and restores it at exit; nothing of it here.
            d.bp(BASE + RVA_SET_NUM_LOCK, self.force('SetNumLock'))
            # The single-instance check: with another Pirates! running (the user's own game, which shares the
            # mutex name) it would restore and bring that game's window to the front, then quit. It answers
            # "this is the only one" at once and touches nothing.
            d.bp(BASE + RVA_CHECK_SINGLE_INSTANCE, self._single_instance)
            d.bp(BASE + RVA_PLAY_BIK_MOVIE, self.force('PlayBikMovie'))
            d.bp(BASE + RVA_WAIT_WHILE_INACTIVE, self.force('WaitWhileInactive'))
            d.bp(BASE + RVA_MENU_AFTER_MODELS, self._menu_to_new_game)
            d.bp(BASE + RVA_INITIALIZE_WORLD, self._worldgen_entry)
            if on_create:
                on_create(d)
        self.d.on_create_process = create
        watch = threading.Event()
        watcher = threading.Thread(target=self._watch_other_games, args=(watch,), daemon=True)
        watcher.start()
        try:
            result = self.d.run(timeout=self.timeout)
        finally:
            watch.set()
        if self.other_game:
            result = 'stopped'
            self.d.fault = 'another Pirates! started during the run: %s' % self.other_game
        self.meta.update({
            'scenario': self.scenario, 'side': 'original', 'seed': self.seed, 'result': result, 'fault': self.d.fault,
            'exe': paths.EXE, 'srand_calls': self.srand_calls, 'forced_returns': self.forced,
            'seconds': round(time.time() - self.t0, 2), 'events': self.events,
            'debug_strings': self.d.debug_strings[-200:],
        })
        with open(os.path.join(self.out, 'run.json'), 'w') as f:
            json.dump(self.meta, f, indent=1)
        return self.meta


def run_worldgen(seed, out_root, timeout, log, months=None):
    r = Run('worldgen', seed, out_root, timeout, log)

    def returned(d, tid, ctx):
        r.note('InitializeWorld returned')
        r.dump('after')
        r.meta['holdrand_after'] = r.holdrand()
        d.stop('ok')

    return r.start(lambda d: d.bp(BASE + RVA_AFTER_INITIALIZE_WORLD, returned))


def data_section(d):
    if not hasattr(data_section, 'range'):
        pe = pefile.PE(paths.EXE, fast_load=True)
        s = [s for s in pe.sections if s.Name.rstrip(b'\0') == b'.data'][0]
        data_section.range = (s.VirtualAddress, s.Misc_VirtualSize)
    rva, size = data_section.range
    return rva, d.read(BASE + rva, size)


def write_data_image(d, phase_dir):
    """The whole .data section, for the tests' state load (tests/logic: every plain-data global with a known rva):
    _data.bin = the section's rva (uint32) and its bytes."""
    rva, data = data_section(d)
    with open(os.path.join(phase_dir, '_data.bin'), 'wb') as f:
        f.write(rva.to_bytes(4, 'little') + data)


def _labels():
    if not hasattr(_labels, 'table'):
        rows = []
        for line in open(os.path.join(paths.BUILD, 'gog', 'ghidra', 'facts', 'symbols.tsv'), encoding='utf-8'):
            f = line.rstrip('\n').split('\t')
            if len(f) == 3 and not f[0].startswith(('#', '-')):
                try:
                    rows.append((int(f[0], 16), f[2]))
                except ValueError:
                    pass
        rows.sort()
        _labels.table = rows
        _labels.keys = [r[0] for r in rows]
    return _labels.table


def label_of(rva):
    import bisect
    t = _labels()
    i = bisect.bisect_right(_labels.keys, rva) - 1
    return '%s+%x' % (t[i][1], rva - t[i][0]) if i >= 0 else '%x' % rva


def uncovered_writes(spec, base_rva, before, after):
    """The bytes that changed in .data outside every region of the scenario: {label: bytes}."""
    covered = [(rva, rva + regions.size(t) * c) for _n, rva, t, c, _r in spec]
    out = {}
    i = 0
    n = len(before)
    while i < n:
        if before[i] == after[i]:
            i += 1
            continue
        j = i
        while j < n and before[j] != after[j]:
            j += 1
        rva = base_rva + i
        if not any(lo <= rva < hi for lo, hi in covered):
            key = label_of(rva).split('+')[0]
            out[key] = out.get(key, 0) + (j - i)
        i = j
    return out


def run_monthly(seed, out_root, timeout, log, months=24, variant=None):
    """The career's start state (after PlayCareer's warm-up), then OnNewMonth called `months` times on the game
    thread, the game clock advanced by a month before each call, the regions dumped after each. A variant
    (tools/oracle/variants.py) edits the start state first, in the debuggee's memory."""
    r = Run('monthly' + ('.' + variant if variant else ''), seed, out_root, timeout, log)
    st = {'month': 0, 'saved': None, 'data': None, 'uncovered': {}}
    month_seed = (seed * 1000 + 1) & 0xffffffff

    def call_month(d, ctx):
        st['month'] += 1
        ticks = d.read_u32(BASE + RVA_ELAPSED_GAME_TICKS)
        d.write_u32(BASE + RVA_ELAPSED_GAME_TICKS, ticks + TICKS_PER_MONTH)
        d.call(ctx, BASE + RVA_ON_NEW_MONTH, [], BASE + RVA_RETURN_PAD)

    def career_started(d, tid, ctx):
        if tid != r.game_tid:
            return
        d.clear(BASE + RVA_CAREER_STARTED)
        r.note('career started (after the warm-up): start dump, then %d months' % months)
        r.dump('start')
        if variant:
            apply_variant(d, r, 'monthly', variant)
            r.dump('start')
        write_data_image(d, os.path.join(r.out, 'start'))
        # The month's pins: the random state is written directly (the thread's _tiddata is known by now), and
        # srand calls are counted from 0 again.
        if r.ptd is None:
            raise RuntimeError('no _tiddata yet')
        d.write_u32(r.ptd + TIDDATA_HOLDRAND, month_seed)
        r.srand_base = month_seed
        r.srand_calls = []
        r.meta['month_seed'] = month_seed
        st['saved'] = dbg.copy_ctx(ctx)
        st['data'] = data_section(d)
        d.bp(BASE + RVA_RETURN_PAD, month_returned)
        call_month(d, ctx)

    def month_returned(d, tid, ctx):
        if tid != r.game_tid:
            return
        m = st['month']
        phase = 'month%02d' % m
        r.dump(phase, roles=('out',))
        rva, data = data_section(d)
        for k, v in uncovered_writes(r.spec, rva, st['data'][1], data).items():
            st['uncovered'][k] = st['uncovered'].get(k, 0) + v
        st['data'] = (rva, data)
        r.meta.setdefault('holdrand', {})[phase] = r.holdrand()
        if m < months:
            call_month(d, ctx)
            return
        r.note('%d months done' % m)
        dbg.restore_ctx(ctx, st['saved'])
        r.meta['uncovered_writes'] = dict(sorted(st['uncovered'].items(), key=lambda kv: -kv[1]))
        d.stop('ok')

    def on_create(d):
        d.bp(BASE + RVA_SHOW_MESSAGE_BOX, r.force('ShowMessageBox'))
        d.bp(BASE + RVA_CAREER_STARTED, career_started)

    r.meta['months'] = months
    return r.start(on_create)


def apply_variant(d, r, scenario, variant):
    """The variant's edits made to the start dump's regions and written into the debuggee's memory."""
    start = os.path.join(r.out, 'start')
    data = {name: bytearray(open(os.path.join(start, name + '.bin'), 'rb').read())
            for name, _rva, _t, _c, _role in r.spec}
    changed = variants.apply(scenario, variant, data)
    for name, rva, _t, _c, _role in r.spec:
        if name in changed:
            d.write(BASE + rva, bytes(data[name]))
    r.meta['variant'] = {'name': variant, 'regions': sorted(changed)}
    r.note('variant %s: %s written' % (variant, ', '.join(sorted(changed))))


# ---- scenario: a land battle, stepped

RVA_START_LAND_TURN = 0x31840     # StartLandTurn(side in EAX)
RVA_SET_UP_LAND_BATTLE = 0x33cf0  # SetUpLandBattle(city): cdecl
RVA_UPDATE_LAND_SIDE = 0x36c30    # UpdateLandBattleSide(side): cdecl
RVA_SELECT_NEXT_LAND_UNIT = 0x337c0  # SelectNextLandUnit(bool): cdecl
RVA_IS_ANY_LAND_UNIT_ACTING = 0x318c0  # IsAnyLandUnitActing(): returns AL
RVA_ORDER_LAND_UNIT = 0x32a60     # OrderLandUnit(side, unit, direction): cdecl
RVA_GET_GROUND_HEIGHT = 0xe7510   # LandscapeManager::GetGroundHeight(bool in AL, x, y, bool; this in EDI): ST0
RVA_GET_ANIMATION = 0xbc0d0       # SceneModel::GetAnimation(id in EAX; this in ECX): SceneModelAnimation*, length at +0xc
RVA_PLACEMENT_INPUT_RETURN = 0x32587  # PlaceLandTroops, after its GetInput("menu"): the key it got in EAX
VK_ESCAPE = 0x1b                   # "start the battle" (the placement screen's Escape)
RVA_DRAW_LAND_BATTLE = 0x35260    # DrawLandBattle(): no arguments
LAND_ORDER_FIRE = -1
LAND_CONCEDE_FRAME = 30
RVA_ELAPSED_START = 0x4ed618      # GetElapsedTimeMs's start (a function static) and its guard bit
RVA_ELAPSED_GUARD = 0x4ed61c
ANIMATION_DURATION_OFFSET = 0xc
LAND_FRAME_MS = 30                # s_landFrameMs: g_landTimeStep and the scripted clock's step
LAND_OUTCOME_FRAMES = 1000        # s_landOutcomeFrames
LAND_NO_UNIT = -1
LAND_STEPS_DONE = -99
LAND_ROUTED = 100
GF_PAUSED = 4
LAND_CLOCK_START = 1000


def land_order(frame, facing):
    """The scripted order of a frame: mostly ahead, now and then a step to either side (both sides use it)."""
    return (facing + (frame // 11) % 3 - 1) % 8


def st0(ctx):
    """ST(0) of the thread's x87 state, as a Python float."""
    raw = bytes(ctx.FloatSave.RegisterArea[0:10])
    mantissa = int.from_bytes(raw[0:8], 'little')
    exp_sign = int.from_bytes(raw[8:10], 'little')
    sign = -1.0 if exp_sign & 0x8000 else 1.0
    exponent = exp_sign & 0x7fff
    if exponent == 0 and mantissa == 0:
        return 0.0 * sign
    if exponent == 0x7fff or exponent > 16383 + 1000 or exponent < 16383 - 1000:
        return 0.0  # not a float result (the function returned none), or out of a double's range
    return sign * mantissa / float(1 << 63) * 2.0 ** (exponent - 16383)


def run_landbattle(seed, out_root, timeout, log, months=None, frames=600, dump_every=30, watch=None,
                   script_name='advance'):
    """The career's start state, then a land battle set up by calling StartLandTurn and SetUpLandBattle on the game
    thread (as RunLandBattle does), then RunLandBattle's frame without its drawing and input, `frames` times, with
    scripted orders, a scripted clock, and the engine's answers (ground heights, animation lengths) recorded for our
    side to replay."""
    r = Run('landbattle' + ('' if script_name == 'advance' else '.' + script_name), seed, out_root, timeout, log)
    land_seed = (seed * 7919 + 17) & 0xffffffff
    draw_writes = []
    st = {'gen': None, 'saved': None, 'clock': 0, 'pinned_clock': False, 'engine': [], 'pending': {}}
    sym = {n: symbols_rva(n) for n in (
        'g_landUnits', 'g_landActiveSide', 'g_landSelectedUnit', 'g_landPlayerSide', 'g_landCombatActive',
        'g_landNewTurn', 'g_landBattleOutcome', 'g_landFrame', 'g_landCity', 'g_landTimeStep', 'g_gameFlags',
        'g_landFireTargetCount')}
    unit_size = regions.size('LandUnit')
    off = {f: variants.field_offset('LandUnit', f)[0] for f in ('movesLeft', 'stepCounter', 'panic', 'facing')}

    def rd(name):
        return int.from_bytes(r.d.read(BASE + sym[name], 4), 'little', signed=True)

    def wr(name, value):
        r.d.write_u32(BASE + sym[name], value)

    def unit_field(side, unit, field):
        a = BASE + sym['g_landUnits'] + (side * 16 + unit) * unit_size + off[field]
        return int.from_bytes(r.d.read(a, 2), 'little', signed=True)

    def script():
        d = r.d
        cities = d.read(BASE + symbols_rva('g_cityStats'), regions.size('CityStats') * 44)
        city = None
        for k in range(44):
            c = (seed + k) % 44
            fields = dict((n, v) for n, v, _f in regions.decode('CityStats', cities[c * 32:(c + 1) * 32]))
            if not fields['flags'] & 0x80000000 and fields['populationLevel'] > 0:
                city = c
                break
        r.note('land battle at city %d' % city)
        r.meta['city'] = city
        wr('g_landBattleOutcome', 0)
        wr('g_landFrame', 0)
        wr('g_landCity', city)
        yield ('call', RVA_START_LAND_TURN, [], 0)
        yield ('call', RVA_SET_UP_LAND_BATTLE, [city], None)
        wr('g_landBattleOutcome', 0)
        # The clock: GetElapsedTimeMs is timeGetTime minus a start that is now 0, and timeGetTime is scripted.
        d.write_u32(BASE + RVA_ELAPSED_START, 0)
        d.write_u32(BASE + RVA_ELAPSED_GUARD, d.read_u32(BASE + RVA_ELAPSED_GUARD) | 1)
        st['clock'] = LAND_CLOCK_START
        st['pinned_clock'] = True
        # Armed only now: they are hit thousands of times a second while the battle's models load.
        if st.get('time_get_time'):
            d.bp(st['time_get_time'], time_get_time)
        d.bp(d.read_u32(BASE + IAT_GET_ASYNC_KEY_STATE), async_key_state)
        d.bp(BASE + RVA_GET_GROUND_HEIGHT, ground_height)
        d.bp(BASE + RVA_GET_ANIMATION, get_animation)
        r.dump('start')
        write_data_image(d, os.path.join(r.out, 'start'))
        st['data'] = data_section(d)
        d.write_u32(r.ptd + TIDDATA_HOLDRAND, land_seed)
        r.srand_base = land_seed
        r.srand_calls = []
        r.meta['land_seed'] = land_seed
        st['engine'] = []
        frames_run = 0
        for frame in range(1, frames + 1):
            st['frame'] = frame
            st['clock'] += LAND_FRAME_MS
            wr('g_landCombatActive', 0)
            wr('g_landTimeStep', LAND_FRAME_MS)
            paused = rd('g_gameFlags') & GF_PAUSED
            if not paused:
                yield ('call', RVA_UPDATE_LAND_SIDE, [0], None)
                yield ('call', RVA_UPDATE_LAND_SIDE, [1], None)
                wr('g_landNewTurn', 0)
            sel, side = rd('g_landSelectedUnit'), rd('g_landActiveSide')
            if (sel == LAND_NO_UNIT or (side == 1 and unit_field(1, sel, 'movesLeft') == 0)
                    or unit_field(side, sel, 'stepCounter') == LAND_STEPS_DONE
                    or unit_field(side, sel, 'panic') >= LAND_ROUTED) and rd('g_landCombatActive') == 0:
                wr('g_landNewTurn', 1)
                yield ('call', RVA_SELECT_NEXT_LAND_UNIT, [0], None)
            # DrawLandBattle: drawn as the game does (it also lists the targets the selected unit can fire at);
            # what it writes into .data is recorded for our side, which does not draw. Its engine queries are not
            # part of the record.
            rva0, before = data_section(d)
            st['recording'] = False
            yield ('call', RVA_DRAW_LAND_BATTLE, [], None)
            st['recording'] = True
            _rva, after = data_section(d)
            # The drawing draws random numbers too (the figures' fidgets): the state after it is part of its record.
            draw_writes.append((frame, changed_runs(rva0, before, after), r.holdrand()))
            outcome = rd('g_landBattleOutcome')
            if outcome > LAND_OUTCOME_FRAMES or outcome < -LAND_OUTCOME_FRAMES:
                r.note('the battle is decided at frame %d (outcome %d)' % (frame, outcome))
                break
            if script_name == 'concede' and frame == LAND_CONCEDE_FRAME and outcome == 0:
                wr('g_landBattleOutcome', -1)  # the Q key: the party gives up
            if script_name == 'rout' and frame == LAND_CONCEDE_FRAME:
                # the defenders break: every unit's panic at the rout level (the party then wins)
                for j in range(16):
                    a = BASE + sym['g_landUnits'] + (16 + j) * unit_size + off['panic']
                    d.write(a, LAND_ROUTED.to_bytes(2, 'little'))
            sel, side = rd('g_landSelectedUnit'), rd('g_landActiveSide')
            if not paused and side == 0 and sel != LAND_NO_UNIT:
                acting = yield ('call', RVA_IS_ANY_LAND_UNIT_ACTING, [], None)
                if acting & 0xff == 0:
                    if script_name == 'attack' and rd('g_landFireTargetCount') > 0:
                        direction = LAND_ORDER_FIRE
                    else:
                        direction = land_order(frame, unit_field(0, sel, 'facing'))
                    yield ('call', RVA_ORDER_LAND_UNIT, [rd('g_landPlayerSide'), sel, direction], None)
            if not paused:
                wr('g_landFrame', rd('g_landFrame') + 1)
            frames_run = frame
            if frame % dump_every == 0:
                r.dump('frame%04d' % frame, roles=('out',))
                r.meta.setdefault('holdrand', {})['frame%04d' % frame] = r.holdrand()
        r.meta['frames_run'] = frames_run
        rva, data = data_section(d)
        r.meta['uncovered_writes'] = dict(sorted(uncovered_writes(r.spec, rva, st['data'][1], data).items(),
                                                 key=lambda kv: -kv[1]))
        r.meta['outcome'] = rd('g_landBattleOutcome')
        with open(os.path.join(r.out, 'draw_writes.bin'), 'wb') as f:
            for frame_no, runs, holdrand in draw_writes:
                f.write(struct.pack('<iiI', frame_no, len(runs), holdrand))
                for at, data in runs:
                    f.write(struct.pack('<Ii', at, len(data)) + data)
        r.meta['outcome_final'] = rd('g_landBattleOutcome')
        r.dump('final', roles=('out',))
        r.meta.setdefault('holdrand', {})['final'] = r.holdrand()
        with open(os.path.join(r.out, 'engine_calls.txt'), 'w') as f:
            for row in st['engine']:
                f.write(' '.join(str(x) for x in row) + '\n')
        r.meta['engine_calls'] = len(st['engine'])

    def advance(d, ctx, value):
        try:
            req = st['gen'].send(value)
        except StopIteration:
            st['pinned_clock'] = False
            dbg.restore_ctx(ctx, st['saved'])
            d.stop('ok')
            return
        _kind, rva, args, eax = req
        d.call(ctx, BASE + rva, args, BASE + RVA_RETURN_PAD, stack_top=st['saved'].Esp)
        if eax is not None:
            ctx.Eax = eax

    def watched(d, tid, ctx):
        # watch = (address, first frame, last frame): who writes it, frame by frame
        if watch[1] <= st.get('frame', 0) <= watch[2]:
            value = int.from_bytes(d.read(watch[0], 2), 'little', signed=True)
            r.note('watch: frame %d, %x wrote %d (%s)' % (st['frame'], ctx.Eip - BASE, value, d.where(tid)))

    def career_started(d, tid, ctx):
        if tid != r.game_tid:
            return
        d.clear(BASE + RVA_CAREER_STARTED)
        if watch:
            d.on_watch = watched
            d.set_watch(ctx, watch[0], 2)
        st['saved'] = dbg.copy_ctx(ctx)
        d.bp(BASE + RVA_RETURN_PAD, returned)
        st['gen'] = script()
        advance(d, ctx, None)

    def returned(d, tid, ctx):
        if tid != r.game_tid:
            return
        advance(d, ctx, ctx.Eax)

    # The engine's answers, recorded in call order (only while the battle is stepped).
    def ground_height(d, tid, ctx):
        if tid != r.game_tid or not st['pinned_clock'] or not st.get('recording', True):
            return
        # LTCG's convention here: the landscape in EDI, the first bool in AL, x, y and the second bool on the stack.
        args = [ctx.Eax & 0xff] + [d.read_u32(ctx.Esp + 4 * k) for k in (1, 2, 3)]
        ret = d.read_u32(ctx.Esp)
        st['pending'][ret] = ('G', args)
        d.bp(ret, engine_return)

    def get_animation(d, tid, ctx):
        if tid != r.game_tid or not st['pinned_clock'] or not st.get('recording', True):
            return
        ret = d.read_u32(ctx.Esp)
        st['pending'][ret] = ('A', [ctx.Eax])  # the animation id in EAX (LTCG), the model in ECX
        d.bp(ret, engine_return)

    def engine_return(d, tid, ctx):
        if tid != r.game_tid:
            return
        kind, args = st['pending'].pop(ctx.Eip)
        d.clear(ctx.Eip)
        if kind == 'G':
            st['engine'].append(['G'] + [args[0] & 0xff, '%08x' % args[1], '%08x' % args[2], args[3] & 0xff,
                                         repr(st0(ctx)), 'frame', st.get('frame', 0)])
        else:
            dur = None
            if ctx.Eax:
                dur = struct.unpack('<f', d.read(ctx.Eax + ANIMATION_DURATION_OFFSET, 4))[0]
            st['engine'].append(['A', args[0], 'none' if dur is None else repr(dur), 'frame', st.get('frame', 0)])

    def time_get_time(d, tid, ctx):
        if tid == r.game_tid and st['pinned_clock']:
            d.force_return(ctx, st['clock'], 0)

    def async_key_state(d, tid, ctx):
        # OrderLandUnit reads Ctrl (turn instead of step) from the live keyboard: the user's. No key is down here.
        if tid == r.game_tid and st['pinned_clock']:
            d.force_return(ctx, 0, 4)

    def on_load_dll(d, name, base):
        r._on_load_dll(d, name, base)
        if name == 'winmm.dll':
            st['time_get_time'] = d.export_address(base, 'timeGetTime')

    def placement_key(d, tid, ctx):
        # The troop placement screen waits for a key: Escape starts the battle with the troops where they stand.
        r.forced['PlaceLandTroops key'] = r.forced.get('PlaceLandTroops key', 0) + 1
        ctx.Eax = VK_ESCAPE

    def on_create(d):
        d.on_load_dll = on_load_dll
        d.bp(BASE + RVA_SHOW_MESSAGE_BOX, r.force('ShowMessageBox'))
        d.bp(BASE + RVA_CAREER_STARTED, career_started)
        d.bp(BASE + RVA_PLACEMENT_INPUT_RETURN, placement_key)

    r.meta['frames'] = frames
    return r.start(on_create)


def changed_runs(base_rva, before, after):
    """[(rva, bytes)]: the runs of bytes that differ."""
    runs = []
    i, n = 0, len(before)
    while i < n:
        if before[i] == after[i]:
            i += 1
            continue
        j = i
        while j < n and before[j] != after[j]:
            j += 1
        runs.append((base_rva + i, after[i:j]))
        i = j
    return runs


def symbols_rva(name):
    import symbols
    return symbols.rva(name)


# ---- scenario: the save round trip

RVA_SAVE_GAME = 0x1ee0             # SaveGame(name, confirmOverwriteGraphic, showFeedback): cdecl


def run_save(seed, out_root, timeout, log, months=None, variant=None, **_):
    """The career's start state, dumped, then the original's own SaveGame of it, called on the game thread into
    build/oracle/save/<seed>/original/original.pirates_savegame (a full path: the game then uses it as given)."""
    r = Run('save' + ('.' + variant if variant else ''), seed, out_root, timeout, log)
    path = os.path.join(r.out, 'original.pirates_savegame')
    st = {'saved': None}

    def career_started(d, tid, ctx):
        if tid != r.game_tid:
            return
        d.clear(BASE + RVA_CAREER_STARTED)
        r.dump('start')
        if variant:
            # a richer career to save: the monthly variant's edits (a fleet, deliveries, ...)
            apply_variant(d, r, 'monthly', variant)
            r.dump('start')
        write_data_image(d, os.path.join(r.out, 'start'))
        st['saved'] = dbg.copy_ctx(ctx)
        # The name, below the call frame dbg.call builds.
        name_at = (ctx.Esp - 0x1000) & ~0xf
        d.write(name_at, path.encode('mbcs') + b'\0')
        d.bp(BASE + RVA_RETURN_PAD, saved)
        d.call(ctx, BASE + RVA_SAVE_GAME, [name_at, 0, 0], BASE + RVA_RETURN_PAD)

    def saved(d, tid, ctx):
        if tid != r.game_tid:
            return
        r.meta['save_result'] = ctx.Eax & 0xff
        r.meta['save_size'] = os.path.getsize(path) if os.path.exists(path) else None
        r.note('SaveGame returned %d, %s bytes' % (ctx.Eax & 0xff, r.meta['save_size']))
        dbg.restore_ctx(ctx, st['saved'])
        d.stop('ok')

    def on_create(d):
        d.bp(BASE + RVA_SHOW_MESSAGE_BOX, r.force('ShowMessageBox'))
        d.bp(BASE + RVA_CAREER_STARTED, career_started)

    return r.start(on_create)


# ---- scenario: sailing (the sailing loop's frame, free sailing after the career's start)

RVA_SAIL_LOOP_TOP = 0x724d0        # PlayCareer's sailing loop: the start of a frame
RVA_SAIL_PRE_MOVE = 0x7255a        # before MoveShip(0) (the frame's logic: MoveShip(0), UpdateWorldShips)
RVA_SAIL_POST_LOGIC = 0x72576      # after UpdateWorldShips returned
RVA_DRAW_MAP_SHIP = 0x67430        # DrawMapShip(index): drawing, with writes into the ship (screen place, fade)
RVA_IS_SURFACE_TYPE_AT = 0xe7760   # LandscapeManager::IsSurfaceTypeAt (this in EAX): al
IAT_QUERY_PERFORMANCE_COUNTER = 0x2c011c
IAT_SLEEP = 0x2c017c
IAT_TIME_GET_TIME = 0x2c0430
RVA_VISIT_TOWN = 0x10d30           # VisitTown(city), cdecl: bool
SAIL_PORT_FRAMES = 200             # loop tops to wait for the home port's visit before starting without one
RVA_IS_INPUT_ACTIVE = 0x2d460      # IsInputActive(key, inputType): al
RVA_GET_INPUT_AXIS = 0x2d500       # GetInputAxis(key, inputType): ST0
RVA_DRAW_WORLD_TEXT = 0xaec30      # DrawWorldText (text in ECX, colour in EAX)
RVA_ENTER_PORT = 0x66f00           # EnterPort(city): the town visit (skipped) and back out to sea
RVA_PLACE_LANDING_PARTY = 0x75850  # PlaceLandingParty(): al (a shore to land on: asked, answered "no")
# The calls the logic makes that our side replays (drawing, the terrain, the input mapping)
SAIL_RECORDED = (RVA_DRAW_MAP_SHIP, RVA_GET_GROUND_HEIGHT, RVA_IS_SURFACE_TYPE_AT, RVA_IS_INPUT_ACTIVE,
                 RVA_GET_INPUT_AXIS, RVA_DRAW_WORLD_TEXT, RVA_PLACE_LANDING_PARTY,
                 RVA_ENTER_PORT)
SAIL_KEYS = {  # the scripted keyboard by script: the virtual keys held, from a frame on
    'calm': [],
    'left': [(1, (0x25, 0x64))],     # VK_LEFT, VK_NUMPAD4
    'right': [(1, (0x27, 0x66))],    # VK_RIGHT, VK_NUMPAD6
    'sails': [],
    'cardinal': [],
}
SAIL_SAILS = {'sails': [(60, False), (150, True)]}  # PGF_FullSails off / on at those frames (the 2 / 8 keys)
# The flagship's heading at the start, by script: east + 5, as PlayCareer's DirectionToHeading(dir) + half turn + 5
# gives for a cardinal direction (its north-south component falls in the sine table's last step)
SAIL_START_HEADING = {'cardinal': 0x40000005}
PGF_FULL_SAILS = 1


class _Snapshots:
    """.data snapshots and their differences, fast (numpy)."""

    def __init__(self, d):
        import numpy
        self.np = numpy
        self.d = d

    def take(self):
        rva, data = data_section(self.d)
        return rva, self.np.frombuffer(data, dtype=self.np.uint8)

    def runs(self, a, b):
        np = self.np
        base, x = a
        _b, y = b
        diff = np.flatnonzero(x != y)
        out = []
        if diff.size == 0:
            return out
        breaks = np.flatnonzero(np.diff(diff) != 1)
        starts = np.concatenate(([diff[0]], diff[breaks + 1]))
        ends = np.concatenate((diff[breaks], [diff[-1]])) + 1
        for s, e in zip(starts.tolist(), ends.tolist()):
            out.append((base + s, y[s:e].tobytes()))
        return out


def write_records(path, records):
    """records: [(kind, frame, eax, st0, rng, runs)] -> the file our side replays."""
    with open(path, 'wb') as f:
        for kind, frame, eax, st0_value, rng, runs in records:
            f.write(struct.pack('<iiIdIi', kind, frame, eax & 0xffffffff, st0_value, rng & 0xffffffff, len(runs)))
            for at, data in runs:
                f.write(struct.pack('<Ii', at, len(data)) + data)


REC_SEGMENT_A = -1   # the frame before its logic (the HUD)
REC_SEGMENT_B = -2   # the frame after its logic (drawing, sea life, the clock's update)
REC_POST_LOGIC = -3  # not replayed: the state after the logic, for the comparison


def run_sailing(seed, out_root, timeout, log, months=None, frames=300, script_name='calm', **_):
    """The career's start state, then PlayCareer's own sailing loop for `frames` frames with the clock
    (QueryPerformanceCounter), the keyboard (GetAsyncKeyState) and the random state pinned. Each frame's logic
    (MoveShip(0), UpdateWorldShips) is our side's to run; everything else the frame does is recorded (its writes into
    .data and the random state after it) for our side to replay, and so are the drawing and the terrain queries the
    logic makes (DrawMapShip, GetGroundHeight, IsSurfaceTypeAt). After each frame's logic the whole .data is
    recorded too, to be compared with ours, global by global."""
    r = Run('sailing' + ('' if script_name == 'calm' else '.' + script_name), seed, out_root, timeout, log)
    sail_seed = (seed * 104729 + 7) & 0xffffffff
    keys = SAIL_KEYS[script_name]
    st = {'frame': 0, 'active': False, 'records': [], 'depth': 0, 'pending': {}, 'snap': None, 'last': None,
          'logic': False}
    sym = {n: symbols_rva(n) for n in ('g_qpFrequency', 'g_player', 'g_ships')}
    heading_off = variants.field_offset('Ship', 'heading')[0]
    flags_off = variants.field_offset('PlayerData', 'gameFlags')[0]

    def held(vk):
        held_keys = set()
        for first, vks in keys:
            if st['frame'] >= first:
                held_keys |= set(vks)
        return vk in held_keys

    def qpc(d, tid, ctx):
        if tid == r.game_tid and st['active']:
            d.write(d.read_u32(ctx.Esp + 4), st['counter'].to_bytes(8, 'little'))
            d.force_return(ctx, 1, 4)

    def time_get_time(d, tid, ctx):
        if tid == r.game_tid and st['active']:
            d.force_return(ctx, st['ms'] & 0xffffffff, 0)

    # The clocks (timeGetTime, the frame's; QueryPerformanceCounter) stand still within a frame; the frame's closing
    # wait (Sleep(2) until FRAME_MS have passed) is what moves them, by the time asked for, without sleeping: every
    # frame is the same length.
    def sleep(d, tid, ctx):
        if tid == r.game_tid and st['active']:
            ms = d.read_u32(ctx.Esp + 4)
            st['ms'] += ms
            st['counter'] += st['freq'] * ms // 1000
            d.force_return(ctx, 0, 4)

    # The career starts beside the home port and the first frame's MoveShip(0) enters it: the town visit is skipped
    # (VisitTown answers "visited" at once), EnterPort backs the flagship out to sea, and the scenario starts at the
    # next frame: the ship just out of port, as after leaving the town card. A port entered later is skipped the same
    # way (EnterPort is one of the recorded calls).
    def visit_town(d, tid, ctx):
        if tid == r.game_tid:
            r.forced['VisitTown'] = r.forced.get('VisitTown', 0) + 1
            st['left_port'] = True
            d.force_return(ctx, 1, 0)

    def async_key(d, tid, ctx):
        if tid == r.game_tid and st['active']:
            d.force_return(ctx, 0x8000 if held(d.read_u32(ctx.Esp + 4) & 0xff) else 0, 4)

    def loop_top(d, tid, ctx):
        if tid != r.game_tid:
            return
        snap = st['snaps']
        if not st['active']:
            st['tops'] = st.get('tops', 0) + 1
            if not st.get('left_port') and st['tops'] < SAIL_PORT_FRAMES:
                return
            r.note('sailing from loop top %d (%s)' % (st['tops'], 'out of port' if st.get('left_port')
                                                       else 'no port visit'))
            if script_name in SAIL_START_HEADING:
                d.write_u32(BASE + sym['g_ships'] + heading_off, SAIL_START_HEADING[script_name])
            # The first frame: the state is dumped and everything pinned.
            r.dump('start')
            write_data_image(d, os.path.join(r.out, 'start'))
            d.write_u32(r.ptd + TIDDATA_HOLDRAND, sail_seed)
            r.srand_base = sail_seed
            r.srand_calls = []
            r.meta['sail_seed'] = sail_seed
            freq = int.from_bytes(d.read(BASE + sym['g_qpFrequency'], 8), 'little')
            counter = ctypes.c_longlong()
            ctypes.windll.kernel32.QueryPerformanceCounter(ctypes.byref(counter))
            st.update(active=True, freq=freq, counter=counter.value, ms=ctypes.windll.winmm.timeGetTime())
            r.meta['qp_frequency'] = freq
            st['last'] = snap.take()
        else:
            now = snap.take()
            # what the frame did after its logic (or all of it, in a frame without logic)
            st['records'].append((REC_SEGMENT_B if st['logic'] else REC_SEGMENT_A, st['frame'], 0, 0.0, r.holdrand(),
                                  snap.runs(st['last'], now)))
            st['last'] = now
            if st['frame'] >= frames:
                r.meta['frames_run'] = st['frame']
                write_records(os.path.join(r.out, 'sailing_calls.bin'), st['records'])
                d.stop('ok')
                return
        st['frame'] += 1
        st['logic'] = st['in_logic'] = False
        if st['frame'] % 30 == 0:
            r.note('frame %d' % st['frame'])
        for at_frame, on in SAIL_SAILS.get(script_name, []):
            if st['frame'] == at_frame:
                a = BASE + sym['g_player'] + flags_off
                value = d.read_u32(a)
                d.write_u32(a, (value | PGF_FULL_SAILS) if on else (value & ~PGF_FULL_SAILS))

    def pre_move(d, tid, ctx):
        if tid != r.game_tid or not st['active']:
            return
        now = st['snaps'].take()
        st['records'].append((REC_SEGMENT_A, st['frame'], 0, 0.0, r.holdrand(), st['snaps'].runs(st['last'], now)))
        st['last'] = now
        st['logic'] = st['in_logic'] = True

    def post_logic(d, tid, ctx):
        if tid != r.game_tid or not st['active']:
            return
        now = st['snaps'].take()
        st['records'].append((REC_POST_LOGIC, st['frame'], 0, 0.0, r.holdrand(), st['snaps'].runs(st['image0'], now)))
        st['last'] = now
        st['in_logic'] = False

    # The calls the logic makes into drawing and the terrain: recorded with their writes and results, not nested.
    def recorded_entry(rva):
        def handler(d, tid, ctx):
            if tid != r.game_tid or not st['active'] or not st.get('in_logic'):
                return
            st['depth'] += 1
            if st['depth'] > 1:
                return
            ret = d.read_u32(ctx.Esp)
            st['pending'][ret] = (rva, st['snaps'].take())
            d.bp(ret, recorded_return)
        return handler

    def recorded_return(d, tid, ctx):
        if tid != r.game_tid or ctx.Eip not in st['pending']:
            return
        rva, before = st['pending'].pop(ctx.Eip)
        d.clear(ctx.Eip)
        st['depth'] = 0
        after = st['snaps'].take()
        st['records'].append((rva, st['frame'], ctx.Eax, st0(ctx), r.holdrand(), st['snaps'].runs(before, after)))
        st['last'] = after

    def on_create(d):
        st['snaps'] = _Snapshots(d)
        d.bp(BASE + RVA_SHOW_MESSAGE_BOX, r.force('ShowMessageBox'))
        d.bp(BASE + RVA_CAREER_STARTED, career_started)

    def career_started(d, tid, ctx):
        if tid != r.game_tid:
            return
        d.clear(BASE + RVA_CAREER_STARTED)
        d.bp(d.read_u32(BASE + IAT_QUERY_PERFORMANCE_COUNTER), qpc)
        d.bp(d.read_u32(BASE + IAT_SLEEP), sleep)
        d.bp(d.read_u32(BASE + IAT_TIME_GET_TIME), time_get_time)
        d.bp(BASE + RVA_VISIT_TOWN, visit_town)
        d.bp(d.read_u32(BASE + IAT_GET_ASYNC_KEY_STATE), async_key)
        d.bp(BASE + RVA_SAIL_LOOP_TOP, loop_top)
        d.bp(BASE + RVA_SAIL_PRE_MOVE, pre_move)
        d.bp(BASE + RVA_SAIL_POST_LOGIC, post_logic)
        for rva in SAIL_RECORDED:
            d.bp(BASE + rva, recorded_entry(rva))

    orig_top = loop_top

    def loop_top_with_image(d, tid, ctx):
        first = not st['active']
        orig_top(d, tid, ctx)
        if first and st['active']:
            st['image0'] = st['last']
    loop_top = loop_top_with_image  # noqa: F811

    r.meta['frames'] = frames
    r.meta['script'] = script_name
    return r.start(on_create)


def _runner(scenario):
    if scenario == 'worldgen':
        return run_worldgen
    if scenario.startswith('sailing'):
        name = scenario.partition('.')[2] or 'calm'
        return lambda *a, **k: run_sailing(*a, script_name=name, **{x: y for x, y in k.items() if x != 'dump_every'})
    if scenario.startswith('save'):
        variant = scenario.partition('.')[2] or None
        return lambda *a, **k: run_save(*a, variant=variant, **k)
    if scenario.startswith('landbattle'):
        name = scenario.partition('.')[2] or 'advance'
        return lambda *a, **k: run_landbattle(*a, script_name=name, **k)
    base, _, variant = scenario.partition('.')
    return lambda *a, **k: run_monthly(*a, variant=variant or None, **k)


RUNNERS = {name: _runner(name) for name in regions.SCENARIOS.keys()}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('scenario', choices=sorted(regions.SCENARIOS))
    ap.add_argument('seeds', nargs='+', type=int)
    ap.add_argument('--timeout', type=float, default=240)
    ap.add_argument('--months', type=int, default=24)
    ap.add_argument('--frames', type=int, default=600, help='landbattle: frames to step')
    ap.add_argument('--dump-every', type=int, default=30, help='landbattle: frames between dumps')
    ap.add_argument('--out', default=os.path.join(paths.BUILD, 'oracle'))
    a = ap.parse_args()
    bad = 0
    for seed in a.seeds:
        before = visible_desktop_state()
        extra = ({'frames': a.frames, 'dump_every': a.dump_every} if a.scenario.startswith(('landbattle', 'sailing'))
                 else {})
        meta = RUNNERS[a.scenario](seed, a.out, a.timeout, log=lambda s: print('  ' + s, flush=True),
                                   months=a.months, **extra)
        after = visible_desktop_state()
        print('seed %d: %s in %.1f s%s' % (seed, meta['result'], meta['seconds'],
                                           '' if not meta['fault'] else ' (%s)' % meta['fault']))
        if before != after:
            # The user may have clicked something meanwhile: reported, not a failure of the run.
            print('  WARNING: the visible desktop changed during the run: %s -> %s' % (before, after))
        bad += meta['result'] != 'ok'
    sys.exit(1 if bad else 0)


def visible_desktop_state():
    """The user's display mode and foreground window: a run must leave both as they were."""
    u32 = dbg.u32
    return {'screen': (u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)), 'foreground': u32.GetForegroundWindow()}


if __name__ == '__main__':
    main()
