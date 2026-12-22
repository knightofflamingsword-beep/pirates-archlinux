"""A minimal Win32 debugger for the 32-bit game, driven from 64-bit Python (ctypes, no GUI, no human).

The debuggee runs under WOW64, so its threads are read and written through Wow64GetThreadContext /
Wow64SetThreadContext, and its int3 and single-step traps arrive as STATUS_WX86_BREAKPOINT /
STATUS_WX86_SINGLE_STEP (the native codes are accepted too).

    d = Debugger(exe, args, cwd)
    d.on_create_process = lambda d: d.bp(0x46c8d0, handler)   # handler(d, tid, ctx) -> None
    d.run(timeout=120)

Breakpoints are software (0xCC). A handler gets the thread's WOW64_CONTEXT, may change it (it is written back
after the handler returns), and may remove its breakpoint (d.clear). A breakpoint that stays
is re-armed after one single step. Handlers never make the debuggee call anything.
"""
import ctypes
import ctypes.wintypes as wt
import os
import time

k32 = ctypes.WinDLL('kernel32', use_last_error=True)
u32 = ctypes.WinDLL('user32', use_last_error=True)
u32.CreateDesktopW.argtypes = [wt.LPCWSTR, wt.LPCWSTR, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
u32.CreateDesktopW.restype = wt.HANDLE
u32.CloseDesktop.argtypes = [wt.HANDLE]
u32.GetForegroundWindow.restype = wt.HWND
GENERIC_ALL = 0x10000000

DEBUG_ONLY_THIS_PROCESS = 0x2
CREATE_NEW_CONSOLE = 0x10
INFINITE = 0xFFFFFFFF
DBG_CONTINUE = 0x00010002
DBG_EXCEPTION_NOT_HANDLED = 0x80010001

EXCEPTION_DEBUG_EVENT = 1
CREATE_THREAD_DEBUG_EVENT = 2
CREATE_PROCESS_DEBUG_EVENT = 3
EXIT_THREAD_DEBUG_EVENT = 4
EXIT_PROCESS_DEBUG_EVENT = 5
LOAD_DLL_DEBUG_EVENT = 6
UNLOAD_DLL_DEBUG_EVENT = 7
OUTPUT_DEBUG_STRING_EVENT = 8
RIP_EVENT = 9

STATUS_BREAKPOINT = 0x80000003
STATUS_SINGLE_STEP = 0x80000004
STATUS_WX86_BREAKPOINT = 0x4000001F
STATUS_WX86_SINGLE_STEP = 0x4000001E
BREAKPOINT_CODES = (STATUS_BREAKPOINT, STATUS_WX86_BREAKPOINT)
SINGLE_STEP_CODES = (STATUS_SINGLE_STEP, STATUS_WX86_SINGLE_STEP)

WOW64_CONTEXT_i386 = 0x00010000
WOW64_CONTEXT_FULL = WOW64_CONTEXT_i386 | 0x1 | 0x2 | 0x4 | 0x8 | 0x10  # control, integer, segments, x87, debug
PAGE_EXECUTE_READWRITE = 0x40


class EXCEPTION_RECORD(ctypes.Structure):
    _fields_ = [('ExceptionCode', wt.DWORD), ('ExceptionFlags', wt.DWORD), ('ExceptionRecord', ctypes.c_void_p),
                ('ExceptionAddress', ctypes.c_void_p), ('NumberParameters', wt.DWORD),
                ('ExceptionInformation', ctypes.c_ulonglong * 15)]


class EXCEPTION_DEBUG_INFO(ctypes.Structure):
    _fields_ = [('ExceptionRecord', EXCEPTION_RECORD), ('dwFirstChance', wt.DWORD)]


class CREATE_THREAD_DEBUG_INFO(ctypes.Structure):
    _fields_ = [('hThread', wt.HANDLE), ('lpThreadLocalBase', ctypes.c_void_p), ('lpStartAddress', ctypes.c_void_p)]


class CREATE_PROCESS_DEBUG_INFO(ctypes.Structure):
    _fields_ = [('hFile', wt.HANDLE), ('hProcess', wt.HANDLE), ('hThread', wt.HANDLE),
                ('lpBaseOfImage', ctypes.c_void_p), ('dwDebugInfoFileOffset', wt.DWORD),
                ('nDebugInfoSize', wt.DWORD), ('lpThreadLocalBase', ctypes.c_void_p),
                ('lpStartAddress', ctypes.c_void_p), ('lpImageName', ctypes.c_void_p), ('fUnicode', wt.WORD)]


class EXIT_THREAD_DEBUG_INFO(ctypes.Structure):
    _fields_ = [('dwExitCode', wt.DWORD)]


class EXIT_PROCESS_DEBUG_INFO(ctypes.Structure):
    _fields_ = [('dwExitCode', wt.DWORD)]


class LOAD_DLL_DEBUG_INFO(ctypes.Structure):
    _fields_ = [('hFile', wt.HANDLE), ('lpBaseOfDll', ctypes.c_void_p), ('dwDebugInfoFileOffset', wt.DWORD),
                ('nDebugInfoSize', wt.DWORD), ('lpImageName', ctypes.c_void_p), ('fUnicode', wt.WORD)]


class OUTPUT_DEBUG_STRING_INFO(ctypes.Structure):
    _fields_ = [('lpDebugStringData', ctypes.c_void_p), ('fUnicode', wt.WORD), ('nDebugStringLength', wt.WORD)]


class _U(ctypes.Union):
    _fields_ = [('Exception', EXCEPTION_DEBUG_INFO), ('CreateThread', CREATE_THREAD_DEBUG_INFO),
                ('CreateProcessInfo', CREATE_PROCESS_DEBUG_INFO), ('ExitThread', EXIT_THREAD_DEBUG_INFO),
                ('ExitProcess', EXIT_PROCESS_DEBUG_INFO), ('LoadDll', LOAD_DLL_DEBUG_INFO),
                ('DebugString', OUTPUT_DEBUG_STRING_INFO)]


class DEBUG_EVENT(ctypes.Structure):
    _fields_ = [('dwDebugEventCode', wt.DWORD), ('dwProcessId', wt.DWORD), ('dwThreadId', wt.DWORD), ('u', _U)]


class WOW64_FLOATING_SAVE_AREA(ctypes.Structure):
    _fields_ = [('ControlWord', wt.DWORD), ('StatusWord', wt.DWORD), ('TagWord', wt.DWORD),
                ('ErrorOffset', wt.DWORD), ('ErrorSelector', wt.DWORD), ('DataOffset', wt.DWORD),
                ('DataSelector', wt.DWORD), ('RegisterArea', ctypes.c_ubyte * 80), ('Cr0NpxState', wt.DWORD)]


class WOW64_CONTEXT(ctypes.Structure):
    _fields_ = [('ContextFlags', wt.DWORD), ('Dr0', wt.DWORD), ('Dr1', wt.DWORD), ('Dr2', wt.DWORD),
                ('Dr3', wt.DWORD), ('Dr6', wt.DWORD), ('Dr7', wt.DWORD), ('FloatSave', WOW64_FLOATING_SAVE_AREA),
                ('SegGs', wt.DWORD), ('SegFs', wt.DWORD), ('SegEs', wt.DWORD), ('SegDs', wt.DWORD),
                ('Edi', wt.DWORD), ('Esi', wt.DWORD), ('Ebx', wt.DWORD), ('Edx', wt.DWORD), ('Ecx', wt.DWORD),
                ('Eax', wt.DWORD), ('Ebp', wt.DWORD), ('Eip', wt.DWORD), ('SegCs', wt.DWORD), ('EFlags', wt.DWORD),
                ('Esp', wt.DWORD), ('SegSs', wt.DWORD), ('ExtendedRegisters', ctypes.c_ubyte * 512)]


assert ctypes.sizeof(WOW64_CONTEXT) == 716


class STARTUPINFO(ctypes.Structure):
    _fields_ = [('cb', wt.DWORD), ('lpReserved', wt.LPWSTR), ('lpDesktop', wt.LPWSTR), ('lpTitle', wt.LPWSTR),
                ('dwX', wt.DWORD), ('dwY', wt.DWORD), ('dwXSize', wt.DWORD), ('dwYSize', wt.DWORD),
                ('dwXCountChars', wt.DWORD), ('dwYCountChars', wt.DWORD), ('dwFillAttribute', wt.DWORD),
                ('dwFlags', wt.DWORD), ('wShowWindow', wt.WORD), ('cbReserved2', wt.WORD),
                ('lpReserved2', ctypes.c_void_p), ('hStdInput', wt.HANDLE), ('hStdOutput', wt.HANDLE),
                ('hStdError', wt.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('hProcess', wt.HANDLE), ('hThread', wt.HANDLE), ('dwProcessId', wt.DWORD),
                ('dwThreadId', wt.DWORD)]


k32.CreateProcessW.argtypes = [wt.LPCWSTR, wt.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, wt.BOOL, wt.DWORD,
                               ctypes.c_void_p, wt.LPCWSTR, ctypes.POINTER(STARTUPINFO),
                               ctypes.POINTER(PROCESS_INFORMATION)]
k32.WaitForDebugEvent.argtypes = [ctypes.POINTER(DEBUG_EVENT), wt.DWORD]
k32.ContinueDebugEvent.argtypes = [wt.DWORD, wt.DWORD, wt.DWORD]
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.POINTER(ctypes.c_size_t)]
k32.WriteProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                   ctypes.POINTER(ctypes.c_size_t)]
k32.VirtualProtectEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD, ctypes.POINTER(wt.DWORD)]
k32.FlushInstructionCache.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t]
k32.Wow64GetThreadContext.argtypes = [wt.HANDLE, ctypes.POINTER(WOW64_CONTEXT)]
k32.Wow64SetThreadContext.argtypes = [wt.HANDLE, ctypes.POINTER(WOW64_CONTEXT)]
k32.TerminateProcess.argtypes = [wt.HANDLE, wt.UINT]
k32.GetFinalPathNameByHandleW.argtypes = [wt.HANDLE, wt.LPWSTR, wt.DWORD, wt.DWORD]
k32.CloseHandle.argtypes = [wt.HANDLE]
k32.DebugSetProcessKillOnExit.argtypes = [wt.BOOL]


def copy_ctx(ctx):
    c = WOW64_CONTEXT()
    ctypes.memmove(ctypes.byref(c), ctypes.byref(ctx), ctypes.sizeof(WOW64_CONTEXT))
    return c


def restore_ctx(ctx, saved):
    ctypes.memmove(ctypes.byref(ctx), ctypes.byref(saved), ctypes.sizeof(WOW64_CONTEXT))


class DebugError(Exception):
    pass


def _check(ok, what):
    if not ok:
        raise DebugError('%s failed: %d' % (what, ctypes.get_last_error()))


class Debugger:
    def __init__(self, exe, args='', cwd=None, log=None, desktop=None):
        self.exe = exe
        self.args = args
        self.cwd = cwd or os.path.dirname(exe)
        self.log = log or (lambda s: None)
        self.hproc = None
        self.pid = None
        self.main_tid = None
        self.threads = {}        # tid -> handle
        self.modules = {}        # lowercase basename -> base
        self.bps = {}            # addr -> [orig byte, handler, enabled]
        self.rearm = {}          # tid -> addr to re-write after the single step
        self.on_create_process = None
        self.on_load_dll = None  # f(d, name, base)
        self.on_watch = None     # f(d, tid, ctx): a watch (set_watch) was written
        self.debug_strings = []
        self.done = False
        self.exit_code = None
        self.result = None
        self.fault = None
        self.desktop = desktop
        self.hdesk = None
        self.hproc_own = None

    # ---- memory
    def read(self, addr, size):
        buf = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t()
        _check(k32.ReadProcessMemory(self.hproc, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)),
               'ReadProcessMemory(%x, %d)' % (addr, size))
        return buf.raw[:got.value]

    def read_u32(self, addr):
        return int.from_bytes(self.read(addr, 4), 'little')

    def export_address(self, base, name):
        """The address of a module's export, read from the module's export directory in the debuggee."""
        if self.read(base, 2) != b'MZ':
            raise DebugError('no module at %x' % base)
        pe = base + self.read_u32(base + 0x3c)
        exports_rva = self.read_u32(pe + 0x78)  # PE32 optional header: data directory 0
        if not exports_rva:
            return None
        d = base + exports_rva
        n_names = self.read_u32(d + 0x18)
        functions = base + self.read_u32(d + 0x1c)
        names = base + self.read_u32(d + 0x20)
        ordinals = base + self.read_u32(d + 0x24)
        want = name.encode()
        for i in range(n_names):
            if self.read_cstr(base + self.read_u32(names + 4 * i), 128) == want:
                ordinal = int.from_bytes(self.read(ordinals + 2 * i, 2), 'little')
                return base + self.read_u32(functions + 4 * ordinal)
        return None

    def read_cstr(self, addr, limit=4096):
        if addr == 0:
            return None
        out = b''
        while len(out) < limit:
            chunk = self.read(addr + len(out), 64)
            i = chunk.find(b'\0')
            if i >= 0:
                return out + chunk[:i]
            out += chunk
        return out

    def write(self, addr, data, code=False):
        old = wt.DWORD()
        if code:
            _check(k32.VirtualProtectEx(self.hproc, ctypes.c_void_p(addr), len(data), PAGE_EXECUTE_READWRITE,
                                        ctypes.byref(old)), 'VirtualProtectEx')
        n = ctypes.c_size_t()
        _check(k32.WriteProcessMemory(self.hproc, ctypes.c_void_p(addr), data, len(data), ctypes.byref(n)),
               'WriteProcessMemory(%x)' % addr)
        if code:
            k32.VirtualProtectEx(self.hproc, ctypes.c_void_p(addr), len(data), old.value, ctypes.byref(old))
            k32.FlushInstructionCache(self.hproc, ctypes.c_void_p(addr), len(data))

    def write_u32(self, addr, value):
        self.write(addr, (value & 0xffffffff).to_bytes(4, 'little'))

    # ---- threads
    def get_ctx(self, tid):
        ctx = WOW64_CONTEXT()
        ctx.ContextFlags = WOW64_CONTEXT_FULL
        _check(k32.Wow64GetThreadContext(self.threads[tid], ctypes.byref(ctx)), 'Wow64GetThreadContext')
        return ctx

    def set_ctx(self, tid, ctx):
        ctx.ContextFlags = WOW64_CONTEXT_FULL
        _check(k32.Wow64SetThreadContext(self.threads[tid], ctypes.byref(ctx)), 'Wow64SetThreadContext')

    def where(self, tid):
        """The thread's EIP and the return addresses near the top of its stack, by module."""
        ctx = self.get_ctx(tid)

        def name(a):
            best = max(((b, n) for n, b in self.modules.items() if b and b <= a), default=None)
            exe_base = 0x400000
            if best is None or (exe_base <= a < exe_base + 0x4f0000 and best[0] < exe_base):
                return 'exe+%x' % (a - exe_base)
            return '%s+%x' % (best[1], a - best[0])
        words = []
        for i in range(1024):
            try:
                w = self.read_u32(ctx.Esp + 4 * i)
            except DebugError:
                break
            if 0x401000 <= w < 0x534410:
                words.append('exe+%x' % (w - 0x400000))
        return '%s (esp %x); stack: %s' % (name(ctx.Eip), ctx.Esp, ' '.join(words[:16]))

    def set_watch(self, ctx, address, size=2):
        """A hardware breakpoint on writes of size bytes at address, in debug register 0 of this thread's context."""
        ctx.ContextFlags |= 0x10010  # WOW64_CONTEXT_DEBUG_REGISTERS
        ctx.Dr0 = address
        length = {1: 0, 2: 1, 4: 3}[size]
        ctx.Dr7 = (ctx.Dr7 & ~0xf0003) | 1 | (1 << 16) | (length << 18)  # local enable, break on write

    def call(self, ctx, function, args, return_address, stack_top=None):
        """Make the thread call function(args...) (cdecl) next, returning to return_address, where the caller has a
        breakpoint. The new frame is built well below the current stack pointer, so the interrupted frame is left
        intact; copy_ctx before and restore_ctx after the call put the thread back where it was."""
        # Below the interrupted frame (stack_top: the thread's stack pointer when it was interrupted, so that a
        # chain of calls does not creep down the stack).
        esp = ((stack_top or ctx.Esp) - 0x400) & ~0xf
        for a in reversed(args):
            esp -= 4
            self.write_u32(esp, a)
        esp -= 4
        self.write_u32(esp, return_address)
        ctx.Esp = esp
        ctx.Eip = function

    def force_return(self, ctx, value=0, arg_bytes=0):
        """At a function's first instruction: return to the caller at once (cdecl when arg_bytes is 0)."""
        ret = self.read_u32(ctx.Esp)
        ctx.Esp += 4 + arg_bytes
        ctx.Eip = ret
        ctx.Eax = value & 0xffffffff

    # ---- breakpoints
    def bp(self, addr, handler):
        if addr in self.bps:
            self.bps[addr][1] = handler
            # A module unloaded and mapped again at the same place has lost the 0xCC: write it again.
            if self.read(addr, 1) != b'\xcc':
                self.bps[addr][0] = self.read(addr, 1)
                self.write(addr, b'\xcc', code=True)
            return
        orig = self.read(addr, 1)
        self.write(addr, b'\xcc', code=True)
        self.bps[addr] = [orig, handler, True]

    def clear(self, addr):
        b = self.bps.pop(addr, None)
        if b is not None:
            self.write(addr, b[0], code=True)

    # ---- the loop
    def stop(self, result=None):
        self.result = result
        self.done = True
        if self.hproc:
            k32.TerminateProcess(self.hproc, 0)

    def start(self):
        si = STARTUPINFO()
        si.cb = ctypes.sizeof(si)
        if self.desktop:
            # A desktop of its own in the interactive window station: the debuggee's windows, focus changes, cursor
            # and clipping stay off the user's desktop, which is never switched to.
            self.hdesk = u32.CreateDesktopW(self.desktop, None, None, 0, GENERIC_ALL, None)
            _check(self.hdesk, 'CreateDesktopW')
            self._desktop_name = ctypes.create_unicode_buffer('WinSta0\\' + self.desktop)
            si.lpDesktop = ctypes.cast(self._desktop_name, wt.LPWSTR)
        pi = PROCESS_INFORMATION()
        cmd = ctypes.create_unicode_buffer('"%s" %s' % (self.exe, self.args))
        _check(k32.CreateProcessW(self.exe, cmd, None, None, False, DEBUG_ONLY_THIS_PROCESS, None, self.cwd,
                                  ctypes.byref(si), ctypes.byref(pi)), 'CreateProcessW')
        k32.DebugSetProcessKillOnExit(True)
        self.pid = pi.dwProcessId
        self.main_tid = pi.dwThreadId
        self.hproc_own = pi.hProcess

    def _module_name(self, hfile):
        if not hfile:
            return None
        buf = ctypes.create_unicode_buffer(1024)
        n = k32.GetFinalPathNameByHandleW(hfile, buf, 1024, 0)
        return os.path.basename(buf.value).lower() if n else None

    def run(self, timeout=300.0):
        self.start()
        try:
            return self._loop(timeout)
        finally:
            self._finish()

    def _finish(self):
        """Whatever happened (a handler raised, a timeout, Ctrl+C): the debuggee is killed and reaped, and its
        desktop closed. No Pirates!.exe outlives the run."""
        if self.exit_code is None and self.hproc_own:
            k32.TerminateProcess(self.hproc_own, 1)
            ev = DEBUG_EVENT()
            end = time.time() + 10
            while time.time() < end and k32.WaitForDebugEvent(ctypes.byref(ev), 500):
                k32.ContinueDebugEvent(ev.dwProcessId, ev.dwThreadId, DBG_CONTINUE)
                if ev.dwDebugEventCode == EXIT_PROCESS_DEBUG_EVENT:
                    self.exit_code = ev.u.ExitProcess.dwExitCode
                    break
        if self.hdesk:
            u32.CloseDesktop(self.hdesk)
            self.hdesk = None

    def _loop(self, timeout):
        deadline = time.time() + timeout
        ev = DEBUG_EVENT()
        while True:
            if time.time() > deadline and not self.done:
                self.log('timeout after %.0f s' % timeout)
                self.fault = 'timeout'
                try:
                    self.fault += ': main thread at ' + self.where(self.main_tid)
                except Exception as e:  # the diagnosis must not hide the timeout
                    self.fault += ' (%s)' % e
                self.stop()
            if not k32.WaitForDebugEvent(ctypes.byref(ev), 500):
                continue
            status = DBG_CONTINUE
            code = ev.dwDebugEventCode
            tid = ev.dwThreadId
            if code == CREATE_PROCESS_DEBUG_EVENT:
                info = ev.u.CreateProcessInfo
                self.hproc = info.hProcess
                self.threads[tid] = info.hThread
                if info.hFile:
                    k32.CloseHandle(info.hFile)
                if self.on_create_process:
                    self.on_create_process(self)
            elif code == CREATE_THREAD_DEBUG_EVENT:
                self.threads[tid] = ev.u.CreateThread.hThread
            elif code == EXIT_THREAD_DEBUG_EVENT:
                self.threads.pop(tid, None)
            elif code == LOAD_DLL_DEBUG_EVENT:
                info = ev.u.LoadDll
                name = self._module_name(info.hFile)
                if info.hFile:
                    k32.CloseHandle(info.hFile)
                if name:
                    base = info.lpBaseOfDll or 0
                    self.modules[name] = base
                    if self.on_load_dll and not self.done:
                        self.on_load_dll(self, name, base)
            elif code == OUTPUT_DEBUG_STRING_EVENT:
                info = ev.u.DebugString
                try:
                    s = self.read(info.lpDebugStringData, info.nDebugStringLength)
                    s = s.decode('utf-16-le' if info.fUnicode else 'utf-8', 'replace').rstrip('\0')
                    self.debug_strings.append(s)
                except DebugError:
                    pass
            elif code == EXCEPTION_DEBUG_EVENT:
                status = self._exception(tid, ev.u.Exception)
            elif code == EXIT_PROCESS_DEBUG_EVENT:
                self.exit_code = ev.u.ExitProcess.dwExitCode
                k32.ContinueDebugEvent(ev.dwProcessId, tid, DBG_CONTINUE)
                break
            k32.ContinueDebugEvent(ev.dwProcessId, tid, status)
        return self.result

    def _exception(self, tid, info):
        rec = info.ExceptionRecord
        exc = rec.ExceptionCode
        addr = rec.ExceptionAddress or 0
        if self.done:
            return DBG_CONTINUE
        if exc in BREAKPOINT_CODES:
            b = self.bps.get(addr)
            if b is None:
                return DBG_CONTINUE  # the loader's breakpoints (native and WOW64)
            ctx = self.get_ctx(tid)
            ctx.Eip = addr
            self.write(addr, b[0], code=True)
            b[1](self, tid, ctx)
            if self.done:
                return DBG_CONTINUE
            if addr in self.bps:  # still wanted: step one instruction, then write the 0xCC back
                if ctx.Eip == addr:
                    ctx.EFlags |= 0x100
                    self.rearm[tid] = addr
                else:
                    self.write(addr, b'\xcc', code=True)
            self.set_ctx(tid, ctx)
            return DBG_CONTINUE
        if exc in SINGLE_STEP_CODES and tid in self.rearm:
            a = self.rearm.pop(tid)
            if a in self.bps:
                self.write(a, b'\xcc', code=True)
            return DBG_CONTINUE
        if exc in SINGLE_STEP_CODES and self.on_watch is not None:
            # A hardware data breakpoint (watch): Dr6 says which; the handler gets the instruction after the write.
            ctx = self.get_ctx(tid)
            if ctx.Dr6 & 0xf:
                self.on_watch(self, tid, ctx)
                ctx.Dr6 = 0
                self.set_ctx(tid, ctx)
                return DBG_CONTINUE
        if not info.dwFirstChance:
            self.fault = 'unhandled exception %08x at %x (thread %d)' % (exc, addr, tid)
            self.log(self.fault)
        return DBG_EXCEPTION_NOT_HANDLED
