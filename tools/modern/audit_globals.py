#!/usr/bin/env python3
"""Audit the initial data of the game's globals against the original image.

    python tools/modern/audit_globals.py [--no-compile] [-j N] [--all] [files.cpp ...]

Every source of pirates.vcxproj (or the files given) is compiled with the modern x86 compiler (the flags
tools/modern/scan.py recorded in build/modern/flags.Win32.txt, but /Od, so that unreferenced file statics stay in the
object) into build/tmp_globals/obj/. Each data symbol of each object (globals, class statics, file statics; not
string literals, floating-point constants, vtables or function-local statics) is looked up by name in the names
tables (checks/names/*.tsv, then build/gog/idb/names.tsv, then the `// rva` comments of the headers' externs), and its
bytes are compared with the gog image's (addresses past a section's raw data read as zero):

    identical       the same bytes; every pointer points at the same string, or at the address its target maps to
    pointer         the bytes match; a pointer's target has no address on record (null-ness agrees)
    DIFFERENT       bytes differ (the first differing offsets are shown, with the element they fall in)
    zero-ours       ours is all zero (or a dynamic initialiser) where the image has data
    TRUNCATED?      the image has non-zero bytes between our end and the next labelled address
    OVERLAPS        ours runs past the next labelled address (too long, or two originals merged)
    unmapped        no address for the name
    alias           two of our symbols at one address

Rows of checks/globals_audit.tsv (name, verdict, reason) mark a difference as checked and legitimate: the tool shows
them as `known` and does not count them. Output: build/tmp_globals/audit.tsv (everything) and a summary on stdout
(--all: every row, not only the problems).
"""
import argparse
import bisect
import os
import re
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'build' / 'tmp_globals'
OBJ = OUT / 'obj'
KNOWN = ROOT / 'checks' / 'globals_audit.tsv'
EXTERN_RE = re.compile(r'^extern\s+(?P<type>.+?)\s*\b(?P<name>\w+)\s*(?P<dims>(\[[^\]]*\])*)\s*;(?P<rest>.*)$')
SKIP_PREFIX = ('??_C@', '$SG', '__real@', '__xmm@', '__ymm@', '??_7', '??_R', '??_8', '??__', '__imp_', '$', '.',
               '__@@_', '__guard', '___guard', '??_E', '??_G', '__TI', '__CT', '__CTA', '_TI', '_CT', '_CTA')


# ------------------------------------------------------------------------------------------------- names

def local_key(sym):
    """A function-local static's decorated name without the block number the compilers number differently."""
    return re.sub(r'^\?(\w+)@\?(\d|[A-P]+@)', r'?\1@?#', sym)  # 1..10 as one digit, more as A-P letters and @


def ident_of(sym):
    """A decorated data symbol -> the names the tables may use for it (most specific first), or None to skip."""
    if sym.startswith(SKIP_PREFIX):
        return None
    if sym.startswith('?'):
        if sym.startswith('??'):
            return None
        m = re.match(r'\?(\w+)@(.*)$', sym)
        if not m:
            return None
        ident, rest = m.groups()
        if rest.startswith('@3') or re.match(r'\?A0x[0-9a-f]+@@3', rest):  # global, or an anonymous namespace's
            return [sym, ident]
        if rest.startswith('?'):
            return [sym, local_key(sym)]  # a function-local static: its full name, or without the scope number
        scope = re.match(r'(\w+)@@[0-2]', rest)
        if scope:
            return [sym, f'{scope.group(1)}::{ident}', ident]
        return [sym]
    if sym.startswith('_'):
        return [sym, sym[1:]]
    return [sym]


def load_names():
    """name -> gog rva (data), name -> rva (functions, for pointer targets), and the labelled data addresses."""
    data, funcs, sources = {}, {}, {}
    by_rva = {}
    for p in sorted((ROOT / 'checks' / 'names').glob('*.tsv')):
        for line in p.read_text(encoding='utf-8', errors='replace').splitlines():
            f = line.split('\t')
            if len(f) < 3 or not re.fullmatch(r'[0-9a-f]{3,6}', f[0]):
                continue
            rva = int(f[0], 16)
            if f[1] == 'data':
                if f[2] not in data:
                    data[f[2]] = rva
                    sources[f[2]] = p.name
                by_rva.setdefault(rva, set()).add((f[2], p.name))
            elif f[1] in ('func', 'proto'):
                funcs.setdefault(f[2], rva)
    for p in sorted((ROOT / 'checks' / 'claims').glob('*.tsv')):
        for line in p.read_text(encoding='utf-8', errors='replace').splitlines():
            f = line.split('\t')
            if len(f) >= 2 and re.fullmatch(r'[0-9a-f]{3,6}', f[1]):
                funcs.setdefault(f[0], int(f[1], 16))
    idb = ROOT / 'build' / 'gog' / 'idb' / 'names.tsv'
    idb_labels = set()
    for line in idb.read_text(encoding='utf-8').splitlines()[1:]:
        f = line.split('\t')
        if len(f) >= 4:
            rva = int(f[0], 16)
            if f[1] == 'data':
                idb_labels.add(rva)
                if f[2] == '1' and f[3] not in data:
                    data[f[3]] = rva
                    sources[f[3]] = 'idb'
            elif f[1] == 'func':
                funcs.setdefault(f[3], rva)
    for h in sorted((ROOT / 'src').rglob('*.h')):
        for line in h.read_text(encoding='utf-8', errors='replace').splitlines():
            m = EXTERN_RE.match(line)
            if m:
                c = re.search(r'//\s*((?=[0-9a-f]*\d)[0-9a-f]{5,6})\b', m['rest'])  # a digit: not "added"
                if c:
                    data[m['name']] = int(c.group(1), 16)  # the header's comment is the lead's word
                    sources[m['name']] = 'header'
    for k in [k for k in data if k.startswith('?') and '@?' in k]:
        data.setdefault(local_key(k), data[k])
    # Labels that bound an object: the names tables and the database's person-given names (what the generator uses),
    # and every database data label for the "what is in the gap" hint.
    strong = sorted(set(data.values()))
    weak = set(idb_labels)
    for fn in ('data.tsv', 'symbols.tsv'):  # Ghidra's defined data and its labels (a referenced address has one)
        facts = ROOT / 'build' / 'gog' / 'ghidra' / 'facts' / fn
        if facts.exists():
            for line in facts.read_text(encoding='utf-8', errors='replace').splitlines()[1:]:
                f = line.split('\t')
                try:
                    a = int(f[0], 16)
                except (ValueError, IndexError):
                    continue
                if a > 0 and not f[-1].startswith(('LAB_', 'switchD', 'caseD')):
                    weak.add(a)
    return data, funcs, sources, strong, sorted(weak), by_rva


# ------------------------------------------------------------------------------------------------- compile

def sources_of_project():
    text = (ROOT / 'pirates.vcxproj').read_text(encoding='utf-8')
    return [m.group(1) for m in re.finditer(r'<ClCompile Include="([^"]+)"\s*/>', text)]


def obj_path(src):
    return OBJ / (src.replace('\\', '/').replace('/', '__').rsplit('.', 1)[0] + '.obj')


def compile_all(files, jobs):
    flags_file = ROOT / 'build' / 'modern' / 'flags.Win32.txt'
    if not flags_file.exists():
        sys.exit('build/modern/flags.Win32.txt is missing: run python tools/modern/scan.py -p Win32 <one file> once')
    exe, flags, inc = flags_file.read_text(encoding='utf-8').splitlines()[:3]
    drop = {'/O2', '/O1', '/Ob1', '/Ob2', '/Ob3', '/Oi', '/Oy', '/GL', '/Gw'}
    fl = [f for f in flags.split(' ') if f and f not in drop] + ['/Od', '/Gw']
    mask = ROOT / 'build' / 'modern' / 'mask_h3d.h'
    if mask.exists():
        fl.append(f'/FI"{mask}"')
    env = dict(os.environ)
    env['INCLUDE'] = inc[len('INCLUDE='):]
    log = (ROOT / 'build' / 'modern' / 'probe_Win32.log').read_text(encoding='utf-8', errors='replace')
    m = re.search(r'^\s*ExternalIncludePath = (.*)$', log, re.M)
    env['EXTERNAL_INCLUDE'] = m.group(1) if m else ''
    OBJ.mkdir(parents=True, exist_ok=True)

    def one(src):
        obj = obj_path(src)
        if obj.exists():
            obj.unlink()
        r = subprocess.run(f'"{exe}" /c ' + ' '.join(fl) + f' /Fo"{obj}" "{src}"', cwd=ROOT, env=env,
                           capture_output=True, text=True, errors='replace')
        errs = [l for l in r.stdout.splitlines() if ' error ' in l]
        return src, r.returncode == 0 and obj.exists(), errs[:3]

    def sizes(src):
        """sizeof each data symbol of the object: the source compiled once more with `sizeof` lines appended (the
        offsets in a shared .bss section include the padding before the next one). Lines that do not compile are
        dropped and the rest tried again."""
        obj = obj_path(src)
        if not obj.exists():
            return
        exprs = {}
        for nm, _si, _off, _sz, _st in Coff(obj).data_symbols():
            c = ident_of(nm)
            if not c or nm.startswith('?') and len(c) < 2:
                continue
            e = c[1] if len(c) > 1 else c[0]
            if not re.fullmatch(r'\w+(::\w+)*', e) or e.startswith('_'):
                continue  # a local static, an anonymous namespace's, the CRT's: no name to write
            if '::' not in e:
                e = '::' + e
            exprs[nm] = e
        wrap = OBJ / (obj.stem + '.sizes.cpp')
        wobj = OBJ / (obj.stem + '.sizes.obj')
        out = OBJ / (obj.stem + '.sizes.tsv')
        items = sorted(exprs.items())
        for _attempt in range(4):
            lines = [f'#include "{(ROOT / src).as_posix()}"']
            base_line = len(lines) + 1
            lines += [f'extern "C" const unsigned audit_size_{i} = sizeof({e});' for i, (_n, e) in enumerate(items)]
            wrap.write_text('\n'.join(lines) + '\n', encoding='utf-8')
            r = subprocess.run(f'"{exe}" /c ' + ' '.join(fl) + f' /Fo"{wobj}" "{wrap}"', cwd=ROOT, env=env,
                               capture_output=True, text=True, errors='replace')
            if r.returncode == 0:
                break
            bad = set()
            for l in r.stdout.splitlines():
                m = re.search(re.escape(wrap.name) + r'\((\d+)', l)
                if m and ' error ' in l:
                    bad.add(int(m.group(1)) - base_line)
            if not bad:
                return
            items = [x for i, x in enumerate(items) if i not in bad]
        else:
            return
        co = Coff(wobj)
        res = []
        for i, (nm, v, sec, _t, _c) in co.syms.items():
            if nm.startswith('_audit_size_') and sec > 0:
                k = int(nm[len('_audit_size_'):])
                res.append(f'{items[k][0]}\t{struct.unpack_from("<I", co.secs[sec - 1]["data"], v)[0]}')
        out.write_text('\n'.join(res) + '\n', encoding='utf-8')

    with ThreadPoolExecutor(jobs) as pool:
        res = list(pool.map(one, files))
        list(pool.map(sizes, [s for s, ok, _e in res if ok]))
    failed = [(s, e) for s, ok, e in res if not ok]
    (OUT / 'compile_failures.txt').write_text(
        '\n'.join(f'{s}\n    ' + '\n    '.join(e) for s, e in failed) + '\n', encoding='utf-8')
    return failed


# ------------------------------------------------------------------------------------------------- COFF

class Coff:
    def __init__(self, path):
        d = self.d = path.read_bytes()
        mach, nsec, _ts, symptr, nsym = struct.unpack_from('<HHIII', d, 0)
        assert mach == 0x14c, f'{path}: not an i386 object'
        strtab = symptr + 18 * nsym
        self.secs = []
        for s in range(nsec):
            h = 20 + 40 * s
            _vsz, _va, rawsz, rawptr, relptr, _ln, nrel, _nln, chars = struct.unpack_from('<IIIIIIHHI', d, h + 8)
            rel = {}
            for r in range(nrel):
                off, si, typ = struct.unpack_from('<IIH', d, relptr + 10 * r)
                rel[off] = (si, typ)
            uninit = bool(chars & 0x80)
            self.secs.append({'size': rawsz, 'data': b'\0' * rawsz if uninit or not rawptr else d[rawptr:rawptr + rawsz],
                              'rel': rel, 'chars': chars})
        self.syms = {}
        i = 0
        while i < nsym:
            e = symptr + 18 * i
            raw = d[e:e + 8]
            value, sec, typ, cls, naux = struct.unpack_from('<IhHBB', d, e + 8)
            if raw[:4] == b'\0\0\0\0':
                so = strtab + struct.unpack_from('<I', raw, 4)[0]
                nm = d[so:d.index(b'\0', so)]
            else:
                nm = raw.rstrip(b'\0')
            self.syms[i] = (nm.decode('ascii', 'replace'), value, sec, typ, cls)
            i += 1 + naux

    def data_symbols(self):
        """(name, section index, offset, size, static) of each data definition."""
        per_sec = {}
        for i, (nm, v, sec, typ, cls) in self.syms.items():
            if sec <= 0 or cls not in (2, 3) or typ == 0x20:
                continue
            s = self.secs[sec - 1]
            if s['chars'] & 0x20 or not s['chars'] & 0xc0:   # code, or not data
                continue
            if cls == 3 and v == 0 and nm.startswith('.'):    # the section's own symbol
                continue
            per_sec.setdefault(sec - 1, []).append((v, nm, cls))
        out = []
        for si, lst in per_sec.items():
            lst.sort()
            for k, (v, nm, cls) in enumerate(lst):
                end = lst[k + 1][0] if k + 1 < len(lst) else self.secs[si]['size']
                if end > v:
                    out.append((nm, si, v, end - v, cls == 3))
        return out

    def string_of(self, symidx, addend):
        nm, v, sec, _t, _c = self.syms[symidx]
        if sec <= 0:
            return None
        data = self.secs[sec - 1]['data']
        st = v + addend
        end = data.find(b'\0', st)
        return data[st:end if end >= 0 else len(data)]


# ------------------------------------------------------------------------------------------------- compare

def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('files', nargs='*')
    ap.add_argument('--no-compile', action='store_true', help='reuse the objects in build/tmp_globals/obj')
    ap.add_argument('-j', type=int, default=os.cpu_count() or 4)
    ap.add_argument('--all', action='store_true', help='print every row, not only the problems')
    a = ap.parse_args()

    files = [f.replace('/', '\\') for f in a.files] if a.files else sources_of_project()
    if not a.no_compile:
        failed = compile_all(files, a.j)
        if failed:
            print(f'{len(failed)} file(s) did not compile (their globals are not audited): '
                  f'build/tmp_globals/compile_failures.txt')
            for s, _e in failed:
                print('   ', s)

    data, funcs, sources, strong, weak, names_by_rva = load_names()
    pe = pefile.PE(str(ROOT / 'artifacts' / 'target' / 'gog' / 'Pirates!.exe'), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    image = pe.get_memory_mapped_image()
    secs = [(s.VirtualAddress, max(s.Misc_VirtualSize, s.SizeOfRawData), s.SizeOfRawData,
             s.Name.rstrip(b'\0').decode()) for s in pe.sections]

    def section_of(rva):
        for va, vs, raw, nm in secs:
            if va <= rva < va + vs:
                return nm
        return None

    def img(rva, n):
        b = bytes(image[rva:rva + n])
        return b + b'\0' * (n - len(b))

    def img_string(va):
        rva = va - base
        if not 0 < rva < len(image):
            return None
        end = image.find(b'\0', rva, rva + 4096)
        return bytes(image[rva:end]) if end >= 0 else None

    def next_strong(rva):
        i = bisect.bisect_right(strong, rva)
        return strong[i] if i < len(strong) else None

    def first_weak(lo, hi):
        i = bisect.bisect_left(weak, lo)
        return weak[i] if i < len(weak) and weak[i] < hi else None

    # Every 4-byte value at every offset of .text (the addresses the code names directly), sorted.
    text_refs = []
    for va, vs, raw, nm in secs:
        if nm == '.text':
            t = bytes(image[va:va + raw])
            for sh in range(4):
                n = (len(t) - sh) // 4
                text_refs.extend(struct.unpack_from(f'<{n}I', t, sh))
    text_refs.sort()

    def code_refs(lo, hi):
        """Code operands that are addresses in [lo, hi) (rvas)."""
        i = bisect.bisect_left(text_refs, base + lo)
        out = []
        while i < len(text_refs) and text_refs[i] < base + hi and len(out) < 4:
            out.append(text_refs[i] - base)
            i += 1
        return out

    lo_d = min(va for va, vs, raw, nm in secs if nm in ('.rdata', '.data'))
    hi_d = max(va + raw for va, vs, raw, nm in secs if nm in ('.rdata', '.data'))

    def find_all(needle, start=lo_d, end=hi_d, align=1):
        out, i = [], image.find(needle, start, end)
        while i >= 0 and len(out) < 64:
            if i % align == 0:
                out.append(i)
            i = image.find(needle, i + 1, end)
        return out

    def by_content(co, ours, rels):
        """The image address of an unnamed global, by what it holds: a run of string pointers whose strings are
        ours, or (no pointers) a distinctive byte pattern found once. None when not unique."""
        strs = []
        for ro, (symidx, typ) in sorted(rels.items()):
            tname = co.syms[symidx][0]
            if typ != 6 or not tname.startswith(('??_C@', '$SG')):
                return None
            strs.append((ro, co.string_of(symidx, struct.unpack_from('<I', ours, ro)[0])))
        if strs:
            ro0, s0 = strs[0]
            if not s0:
                return None
            hits = set()
            for pos in find_all(b'\0' + s0 + b'\0'):
                for p in find_all(struct.pack('<I', base + pos + 1), align=4):
                    cand = p - ro0
                    if all(img_string(struct.unpack_from('<I', img(cand + ro, 4))[0]) == s for ro, s in strs):
                        hits.add(cand)
            return hits.pop() if len(hits) == 1 else None
        if len(ours) < 8 or len(set(ours)) < 4:
            return None
        hits = find_all(bytes(ours), align=4)
        return hits[0] if len(hits) == 1 else None

    known = {}
    if KNOWN.exists():
        for line in KNOWN.read_text(encoding='utf-8').splitlines():
            f = line.split('\t')
            if len(f) >= 3 and not line.startswith('#'):
                known[f[0]] = (f[1], f[2])

    seen = {}
    rows = []
    for src in files:
        op = obj_path(src)
        if not op.exists():
            continue
        co = Coff(op)
        # Globals with a dynamic initialiser (??__E<name>...): their bytes are made at startup, not in the object.
        dynamic = {m.group(1) for nm, _v, _sec, _t, _c in co.syms.values()
                   for m in [re.match(r'\?\?__E(\w+)@', nm)] if m}
        exact = {}
        sp = OBJ / (op.stem + '.sizes.tsv')
        if sp.exists():
            for line in sp.read_text(encoding='utf-8').splitlines():
                if '\t' in line:
                    k, v = line.split('\t')
                    exact[k] = int(v)
        for sym, si, off, size, static in co.data_symbols():
            if sym in exact and 0 < exact[sym] <= size:
                size = exact[sym]
            cands = ident_of(sym)
            if not cands:
                continue
            if sym in seen and not static:
                continue  # an inline / header definition seen in an earlier object
            seen[sym] = src
            name = next((c for c in cands if c in data), None)
            disp = cands[1] if len(cands) > 1 and not cands[0].startswith('?') else (
                cands[1] if len(cands) > 1 else cands[0])
            sec = co.secs[si]
            ours = sec['data'][off:off + size]
            rels = {o - off: r for o, r in sec['rel'].items() if off <= o < off + size}
            row = {'name': disp, 'sym': sym, 'file': src.replace('\\', '/'), 'size': size, 'rva': None,
                   'verdict': '', 'detail': ''}
            rows.append(row)
            if re.match(r'(Ni\w+(registerloaderreturn|SDMObject)|_ehfuncinfo\$|_tryblocktable\$|_unwindtable\$|'
                        r'_catchsym\$|CLSID_|IID_|_Avx2|\?_OptionsStorage@)', disp) or disp.startswith('s_g_'):
                rows.pop()  # the engine's, the CRT's, the compiler's, or the generator's own string backing
                continue
            how = ''
            if name is None:
                rva = by_content(co, ours, rels)
                if rva is None:
                    row['verdict'] = 'unmapped'
                    continue
                how = 'found by content; '
            else:
                rva = data[name]
            row['rva'] = rva
            row['src'] = sources.get(name, '')
            if section_of(rva) not in ('.data', '.rdata'):
                row['verdict'] = 'unmapped'
                row['detail'] = f'{rva:x} is not in .data / .rdata'
                continue
            exe = img(rva, size)
            notes = []
            ptr_bad, ptr_unknown = [], 0
            mask = bytearray(size)
            for ro, (symidx, typ) in sorted(rels.items()):
                if typ != 6 or ro + 4 > size:
                    continue
                for k in range(4):
                    mask[ro + k] = 1
                tname = co.syms[symidx][0]
                addend = struct.unpack_from('<I', ours, ro)[0]
                w = struct.unpack_from('<I', exe, ro)[0]
                if tname.startswith(('??_C@', '$SG')) or (tname.startswith('?s_g_') and co.syms[symidx][2] > 0):
                    # a string literal, or the generator's static char array behind a non-const char* (s_<global>N)
                    s_ours = co.string_of(symidx, addend)
                    s_exe = img_string(w) if w else None
                    if s_ours != s_exe:
                        ptr_bad.append(f'+{ro:x}: "{s_ours.decode("utf-8", "replace") if s_ours is not None else None}" vs '
                                       f'{("\"" + s_exe.decode("utf-8", "replace") + "\"") if s_exe is not None else hex(w)}')
                    continue
                trva = None
                for c in (ident_of(tname) or [tname]):
                    trva = data.get(c, funcs.get(c))
                    if trva is not None:
                        break
                if trva is None:
                    trva = funcs.get(tname)
                if w == 0:
                    ptr_bad.append(f'+{ro:x}: ours -> {tname}, the image null')
                elif trva is not None and trva + addend != w - base:
                    ptr_bad.append(f'+{ro:x}: ours -> {tname} ({trva + addend:x}), the image {w - base:x}')
                elif trva is None:
                    ptr_unknown += 1
            diffs = [i for i in range(size) if not mask[i] and ours[i] != exe[i]]
            # pointers the image has where ours has a plain value
            nxt = next_strong(rva)
            gap = (nxt - rva) if nxt is not None else None
            verdict = 'identical'
            if diffs:
                verdict = 'zero-ours' if not any(ours[i] for i in range(size) if not mask[i]) else 'DIFFERENT'
                if verdict == 'zero-ours' and any(c in dynamic for c in cands):
                    verdict = 'dynamic'
                    notes.append('made by a dynamic initialiser (constructor): compare its arguments by hand')
                shown = ', '.join(f'+{i:x}:{ours[i]:02x}/{exe[i]:02x}' for i in diffs[:6])
                notes.append(f'{len(diffs)} bytes differ ({shown})')
            if ptr_bad:
                verdict = 'DIFFERENT'
                notes.append('pointers: ' + '; '.join(ptr_bad[:4]))
            if verdict == 'identical' and ptr_unknown:
                verdict = 'pointer'
                notes.append(f'{ptr_unknown} pointer(s) to a target with no address')
            if gap is not None and gap < size:
                hit = sorted(names_by_rva.get(nxt, {('?', '')}))[0][0]
                notes.append(f'runs {size - gap:#x} past the next label {nxt:x} ({hit})')
                verdict = 'OVERLAPS' if verdict in ('identical', 'pointer') else verdict + '+OVERLAPS'
            elif gap is not None and gap > size:
                # The bytes after our end up to the next label of any kind (a referenced address is someone else's).
                w = first_weak(rva + size, nxt)
                tail_end = min(nxt, w if w is not None else nxt, rva + size + 0x4000)
                tail = img(rva + size, tail_end - rva - size)
                nz = sum(1 for c in tail if c)
                if nz:
                    refs = code_refs(rva + size, tail_end)
                    notes.append(f'image has {nz} non-zero byte(s) in the {tail_end - rva - size:#x} after our end '
                                 f'(next label {tail_end:x}); ' +
                                 (f'code names {", ".join(format(r, "x") for r in refs)}' if refs else
                                  'no code operand addresses them'))
                    tag = 'TRUNCATED?' if refs else 'tail'
                    verdict = tag if verdict in ('identical', 'pointer') else verdict + '+' + tag
            row['verdict'] = verdict
            row['detail'] = how + '; '.join(notes)
            row['gap'] = gap

    # aliases: two of our symbols at one address
    by_addr = {}
    for r in rows:
        if r['rva'] is not None:
            by_addr.setdefault(r['rva'], []).append(r)
    for rva, lst in by_addr.items():
        if len({r['sym'] for r in lst}) > 1:
            for r in lst:
                r['detail'] = (r['detail'] + '; ' if r['detail'] else '') + 'ALIAS with ' + ', '.join(
                    f'{x["name"]} ({x["file"]})' for x in lst if x is not r)
                if r['verdict'] == 'identical':
                    r['verdict'] = 'alias'

    import fnmatch
    for r in rows:
        k = known.get(r['name']) or known.get(r['sym']) or next(
            (v for p, v in known.items() if '*' in p and fnmatch.fnmatchcase(r['name'], p)), None)
        if k and r['verdict'] not in ('identical',):
            r['known'] = f'{k[0]}: {k[1]}'

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / 'audit.tsv', 'w', encoding='utf-8') as f:
        f.write('name\trva\tsize\tgap\tverdict\tknown\tfile\tdetail\tsymbol\n')
        for r in sorted(rows, key=lambda r: (r['rva'] is None, r['rva'] or 0, r['name'])):
            f.write(f'{r["name"]}\t{"" if r["rva"] is None else format(r["rva"], "x")}\t{r["size"]}\t'
                    f'{r.get("gap") if r.get("gap") is not None else ""}\t{r["verdict"]}\t{r.get("known", "")}\t'
                    f'{r["file"]}\t{r["detail"]}\t{r["sym"]}\n')

    from collections import Counter
    cnt = Counter(('known' if r.get('known') else r['verdict']) for r in rows)
    problems = ['OVERLAPS', 'TRUNCATED?', 'DIFFERENT', 'zero-ours', 'alias', 'unmapped']
    order = problems + ['dynamic', 'tail', 'pointer', 'identical', 'known']
    print(f'{len(rows)} data symbols: ' + ', '.join([f'{k} {cnt[k]}' for k in order if cnt[k]] +
                                                     [f'{k} {v}' for k, v in cnt.items() if k not in order]))
    pr = lambda r: print(f'  {r["verdict"]:<12} {r["name"]:<40} {"" if r["rva"] is None else format(r["rva"], "x"):>6} '
                         f'size {r["size"]:<6} {r["file"]}  {r["detail"]}' + (f'  [known: {r["known"]}]' if r.get('known') else ''))
    first = lambda r: r['verdict'].split('+')[0]
    for r in sorted(rows, key=lambda r: (order.index(first(r)) if first(r) in order else 0, r['name'])):
        if a.all or (any(v in problems for v in r['verdict'].split('+')) and not r.get('known')):
            pr(r)
    print('rows: build/tmp_globals/audit.tsv; checked differences: checks/globals_audit.tsv')


if __name__ == '__main__':
    main()
