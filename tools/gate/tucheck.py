"""The per-function gate: compile one translation unit with the original compiler and compare
each function in it with the original function it claims to be.

    python tools/gate/tucheck.py <file.cpp> [--claims FILE] [--diff SYMBOLPART] [-I dir ...]

The game was built /GL, and a /GL object holds no machine code until the whole program is
linked, so a single file cannot be compiled the way the original was. It is compiled here with
the same compiler and optimisation but without /GL (cl 13.10 /O2 /Gy /MD /GR-): the code is
what the compiler makes of the source alone, before whole-program inlining and private calling
conventions. Against the original function this is a structural comparison, not a byte one.

Per function (a claim: decorated symbol -> rva in the target, in the claims file):

    sim      similarity of the two instruction streams with every address field masked
             (tools/map/fnmap.py's signature); 1.000 means the same instructions
    ins      instruction counts, ours / original
    calls    callees only the original has (-) and only ours has (+)
    consts   immediate constants of 0x100 and above only one side has
    globals  globals only one side refers to; `~name+off`: a field of a shared global only one side
             addresses directly (shown, does not decide)

Both sides are reduced to addresses before comparing: our object's symbols are looked up in the
project's names (the Ghidra facts, checks/names/*.tsv, checks/claims/*.tsv), so a global or a callee
is the same thing whatever either side calls it. A symbol of ours with no address on record is
listed as `?name`: give it one in checks/names/<unit>.tsv (rva, kind data|func, name). Compared as
sets, not counts (the original merges identical tails; a switch is lowered differently), and
string literals, floating-point constants and vtables are left out. Small constants are shown
(`~`) but do not decide the verdict: `imul x, 0x1c` against `lea` / `shl` is the compiler's choice.
An immediate counts on both sides unless it is itself an address; jump tables after the code are
compared as tables on both sides; a CRT thunk (`_CIfmod`) is the same callee as its import. A claimed
function that is inline in a header and has no out-of-line copy in the object is emitted by compiling
the file once more with its address taken (keep_out_of_line).

    verdict  identical   sim == 1
             match       no difference in calls, constants >= 0x100 or globals
             inlined     the only differences: callees ours has and the original does not (helpers it
                         inlined) and globals only the original touches (what those helpers touch).
                         Not proven: the lead checks these against the helpers' bodies.
             inlined+    (was open) every difference is a helper one side calls and the other inlined, checked
                         against the original's bodies (class Inliner): a callee only one side has is reachable
                         within DEPTH calls from such a helper X in the original, a global or constant >= 0x100
                         only one side has is in X's body (or the bodies between X and that depth); a helper that
                         explains nothing has its whole body's callees, constants and globals on the inlining side;
                         and the inlining side is not shorter than the other by more than MARGIN. The note column
                         says which helper explains what ("via X: Y, Z" for the original inlining X, "ours inlines
                         X: ..." for the reverse) so it can be audited.
             open        anything else; when part of it is explained, the note lists what is not

Output: the table on stdout and results/gate/<file stem>.tsv. --diff prints both instruction
streams of one function side by side.
"""
import collections, difflib, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'pirlib'))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'toolchain'))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'map'))
import paths, vc71, fnmap
import capstone
from capstone import x86 as cx

CFLAGS = ['/nologo', '/c', '/O2', '/Gy', '/MD', '/GR-', '/W3', '/DWIN32', '/DNDEBUG', '/D_WINDOWS', '/D_DX9']


OPERATORS = {'??2@': 'operator_new', '??3@': 'operator_delete', '??_U@': 'operator_new', '??_V@': 'operator_delete',
             'operator_new[]': 'operator_new', 'operator_delete[]': 'operator_delete',
             'kGameAlloc': 'operator_new'}                # the facts' name for the operator new thunk at 133c9d   # scalar and array forms: one family


def short(name):
    """A decorated or namespaced name -> the part two tools can agree on."""
    n = name
    if n.startswith('__imp_'):
        n = n[6:]
    for k, v in OPERATORS.items():
        if n.startswith(k) or n == v:
            return v
    if n.startswith('?'):
        m = re.match(r'\?+([^@?]+)@(?:([^@]+)@)?', n)
        if m:
            return m.group(1)
    n = n.split('::')[-1]
    n = re.split(r'[.\[]', n)[0]                      # g_player.crew, g_ships[3] -> the global
    n = n.lstrip('_')
    return n.split('@')[0]


class Names(dict):
    """rva -> name, plus the defined data items for addresses inside one."""

    def __init__(self):
        dict.__init__(self)
        self.items = []

    def inside(self, rva):
        import bisect
        i = bisect.bisect_right(self.items, (rva, 1 << 40, '')) - 1
        if i >= 0:
            a, n, nm = self.items[i]
            if a <= rva < a + n and not nm.startswith(('DAT_', 'PTR_', 's_')):
                return nm
        return None

    def size(self, rva):
        import bisect
        i = bisect.bisect_right(self.items, (rva, 1 << 40, '')) - 1
        if i >= 0 and self.items[i][0] == rva:
            return self.items[i][1]
        return 4

    def offset(self, rva):
        """How far rva is into the named data item that holds it (0 when it is a symbol of its own)."""
        import bisect
        i = bisect.bisect_right(self.items, (rva, 1 << 40, '')) - 1
        if i >= 0:
            a, n, nm = self.items[i]
            if a <= rva < a + n:
                return rva - a
        return 0


class Resolver:
    """Our object's symbol names -> rva in the target."""

    def __init__(self, names):
        self.by = {}
        for rva, nm in dict.items(names):
            self.by.setdefault(short(nm), rva)
            self.by.setdefault(nm.split('::')[-1], rva)
        for a, n, nm in names.items:
            self.by[nm] = a
        import glob
        for path in glob.glob(os.path.join(paths.ROOT, 'checks', 'names', '*.tsv')):
            for line in open(path, encoding='utf-8', errors='replace'):
                r = line.rstrip('\n').split('\t')
                if not line.startswith('#') and len(r) >= 3 and r[0] and r[1] in ('func', 'data', 'proto'):
                    try:
                        self.by[r[2]] = int(r[0], 16)
                    except ValueError:
                        pass
        for path in glob.glob(os.path.join(paths.ROOT, 'checks', 'claims', '*.tsv')) + \
                glob.glob(os.path.join(paths.ROOT, 'tests', 'pilot', 'claims.tsv')):
            for line in open(path, encoding='utf-8', errors='replace'):
                r = line.rstrip('\n').split('\t')
                if not line.startswith('#') and len(r) >= 2:
                    try:
                        self.by[short(r[0])] = int(r[1], 16)
                        self.by[r[0]] = int(r[1], 16)
                    except ValueError:
                        pass

    def __call__(self, name):
        if name in self.by:
            return self.by[name]
        return self.by.get(short(name))


def gkey(name, off):
    """A global and the fixed offset into it: which field, not only which variable."""
    return '%s+%x' % (name, off) if off else name


class Obj:
    """The code of an i386 COFF object: per function, bytes and relocations with symbol names."""

    def __init__(self, path):
        d = self.d = open(path, 'rb').read()
        mach, nsec, _ts, symptr, nsym, _optsz, _ch = struct.unpack_from('<HHIIIHH', d, 0)
        assert mach == 0x14c, 'not an i386 object (a /GL object has no code)'
        strtab = symptr + 18 * nsym
        self.syms = []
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
            self.syms.append((nm.decode('ascii', 'replace'), value, sec, typ, cls))
            for _ in range(naux):
                self.syms.append(None)
            i += 1 + naux
        self.funcs = {}
        self.labels = {}                              # function -> {code label ($L..., a jump table): offset in it}
        self.static = set()                           # file-local functions: helpers, no claim expected
        for s in range(nsec):
            h = 20 + 40 * s
            _vsz, _va, rawsz, rawptr, relptr, _ln, nrel, _nln, chars = struct.unpack_from('<IIIIIIHHI', d, h + 8)
            if not chars & 0x20 or rawsz == 0:
                continue
            data = d[rawptr:rawptr + rawsz]
            rel = {}
            for r in range(nrel):
                off, si, typ = struct.unpack_from('<IIH', d, relptr + 10 * r)
                rel[off] = (self.syms[si][0], typ)
            here = sorted((v, n) for (n, v, sec, typ, cls) in (x for x in self.syms if x)
                          if sec == s + 1 and typ == 0x20)
            self.static.update(n for (n, v, sec, typ, cls) in (x for x in self.syms if x)
                               if sec == s + 1 and typ == 0x20 and cls == 3)
            labels = [(v, n) for (n, v, sec, typ, cls) in (x for x in self.syms if x)
                      if sec == s + 1 and n.startswith('$L')]
            for k, (v, n) in enumerate(here):
                end = here[k + 1][0] if k + 1 < len(here) else rawsz
                self.funcs[n] = (data[v:end], {o - v: x for o, x in rel.items() if v <= o < end})
                self.labels[n] = {ln: lv - v for lv, ln in labels if v <= lv < end}


def stream(code, rel, md, res, labels=None):
    """-> [(masked bytes, text)], callees, constants, globals for our function (keys: rva, or '?name').
    Jump tables after the code (references to the function's own labels) are tokens as fnmap makes them for the
    original: a dword pointing back into the function is its offset, anything else (the index bytes) raw words."""
    toks, calls, consts, globs = [], collections.Counter(), collections.Counter(), collections.Counter()
    labels = labels or {}
    limit = len(code)
    for off, (name, typ) in rel.items():
        if name in labels and labels[name] > off:
            limit = min(limit, labels[name] + struct.unpack_from('<i', code, off)[0])
    p = 0
    for ins in md.disasm(code[:limit], 0):
        raw = bytearray(ins.bytes)
        text = '%s %s' % (ins.mnemonic, ins.op_str)
        hit = False
        for o in range(len(raw)):
            r = rel.get(ins.address + o)
            if r and r[0] in labels:
                raw[o:o + 4] = struct.pack('<I', 0x7ab1e)
                hit = True
                text += ' ; table'
            elif r:
                addend = struct.unpack_from('<i', bytes(raw[o:o + 4]).ljust(4, b'\0'))[0]
                raw[o:o + 4] = b'\0\0\0\0'
                hit = True
                name, typ = r
                a = res(name)
                if (typ == 0x14 and ins.mnemonic in ('call', 'jmp')) or ins.mnemonic == 'call':
                    sn = short(name)
                    # a CRT thunk (jmp [import]): the original's side keys it by the import's name
                    imported = name.startswith('__imp_') or (a is not None and '.DLL::' in res.names.get(a, '').upper())
                    calls[sn if sn in OPERATORS.values() or a is None or imported else a] += 1
                    text = '%s %s' % (ins.mnemonic, sn)
                elif name.startswith('__imp_'):
                    calls[short(name)] += 1
                    text += ' ; import ' + short(name)
                elif a is not None and res.rdata[0] <= a < res.rdata[1]:
                    pass                              # a vtable or constant named as data: the original side drops .rdata too
                elif not name.startswith(('$', '__real', '??_C', '??_7', '__fltused')):
                    globs[(a + addend) if a is not None else '?' + gkey(short(name), addend)] += 1
                    text += ' ; ' + gkey(short(name), addend)
        # An immediate counts unless it is itself a relocated address; an instruction that also addresses a global
        # keeps its immediate (`or [g + x], 0x1000` against `or [reg + 0x20], 0x1000`: the same constant).
        if not (ins.encoding.imm_size == 4 and (ins.address + ins.encoding.imm_offset) in rel):
            for op in ins.operands:
                if op.type == cx.X86_OP_IMM and ins.mnemonic not in ('call', 'jmp') and not ins.mnemonic.startswith('j') \
                        and not ins.op_str.startswith('esp'):      # stack clean-up after a call: the convention, not the code
                    consts[op.imm & 0xffffffff] += 1
        toks.append((bytes(raw), text))
    while toks and toks[-1][0] in fnmap.PAD:
        toks.pop()
    q = limit
    while q + 4 <= len(code):
        r = rel.get(q)
        if r and r[0] in labels:
            toks.append((b'T' + struct.pack('<I', labels[r[0]] + struct.unpack_from('<i', code, q)[0]), 'table'))
        else:
            w = code[q:q + 4]
            if w == b'\xcc\xcc\xcc\xcc':
                break
            toks.append((b'R' + w, 'table'))
        q += 4
    return toks, calls, consts, globs


def original(im, rva, names, md):
    f = im.fns.get(rva)
    if f is None:
        return None
    toks, calls, consts, globs = [], collections.Counter(), collections.Counter(), collections.Counter()
    p = rva
    for tok in f.toks:
        if tok[:1] in (b'T', b'R') and len(tok) == 5:
            toks.append((tok, 'table'))
            continue
        d = im.decode(p)
        ins = next(md.disasm(im.text[p - im.lo:p - im.lo + 16], im.base + p, 1))
        text = '%s %s' % (ins.mnemonic, ins.op_str)
        refs = d[2]
        ext = [(k, v) for k, v, o in refs if not (f.s <= v < f.e)
               and not (k == 'a' and o == ins.encoding.imm_offset and ins.mnemonic in ('or', 'and', 'test', 'xor'))]
        for k, v in ext:
            nm = names.get(v)
            if nm is None or nm.startswith(('DAT_', 'PTR_')):
                nm = names.inside(v) or nm            # an address inside a named array or struct
            sn = short(nm) if nm else '%x' % v
            if v in im.iat:
                calls[short(im.iat[v])] += 1
                text += ' ; import ' + im.iat[v]
                continue
            if k == 'c' or ins.mnemonic == 'call':
                imported = nm is not None and ('.DLL::' in nm.upper() or nm.startswith(('__imp_', 'PTR_')) or v >= im.rdata[0])
                if imported:
                    sn = short(re.sub(r'^PTR_', '', nm).rsplit('_', 1)[0] if nm.startswith('PTR_') else nm)
                calls[sn if sn in OPERATORS.values() or imported else v] += 1
                text = '%s %s' % (ins.mnemonic, sn)
            elif not (im.rdata[0] <= v < im.rdata[1]):       # .rdata: string literals, float constants, vtables
                globs[v] += 1
                text += ' ; ' + gkey(sn, names.offset(v))
        imm_is_address = any(o == ins.encoding.imm_offset
                             and not (k == 'a' and ins.mnemonic in ('or', 'and', 'test', 'xor')) for k, v, o in refs)
        if not imm_is_address:
            for op in ins.operands:
                if op.type == cx.X86_OP_IMM and ins.mnemonic not in ('call', 'jmp') and not ins.mnemonic.startswith('j') \
                        and not ins.op_str.startswith('esp'):      # stack clean-up after a call: the convention, not the code
                    consts[op.imm & 0xffffffff] += 1
        toks.append((tok, text))
        p += d[0]
    return toks, calls, consts, globs


DEPTH = 2          # inlined+: how many calls down from a helper its callees are looked for
MARGIN = (8, 0.05) # inlined+: the inlining side may be shorter by at most 8 instructions + 5% (measured: NOTES 2026-11-13)


class Inliner:
    """The inlined+ rule: a difference is explained when it is part of a helper that one side calls and the other
    has inlined, judged from the original's bodies only. A helper X (a callee only one side has) explains a callee Y
    within DEPTH calls of X in the original, and a global item or constant >= 0x100 of X's body or of the bodies
    between X and DEPTH (the functions X calls, at DEPTH 2)."""

    def __init__(self, im, names, md):
        self.im, self.names, self.md = im, names, md
        self.fp, self.rc = {}, {}

    def footprint(self, rva):
        """-> (callees, constants >= 0x100, global items, instructions) of an original function, or None."""
        if rva not in self.fp:
            o = original(self.im, rva, self.names, self.md) if isinstance(rva, int) else None
            self.fp[rva] = None if o is None else (set(o[1]), set(k for k in o[2] if k >= 0x100),
                                                   set(k - self.names.offset(k) for k in o[3]), len(o[0]))
        return self.fp[rva]

    def reach(self, x, depth):
        """-> ({callee: path}, {global item: path}, {constant: path}) that inlining x brings into its caller."""
        key = (x, depth)
        if key not in self.rc:
            calls, globs, consts = {}, {}, {}
            frontier, seen = [(x, (x,))], {x}
            for _ in range(depth):
                nxt = []
                for f, path in frontier:
                    fp = self.footprint(f)
                    if fp is None:
                        continue
                    for g in fp[2]:
                        globs.setdefault(g, path)
                    for k in fp[1]:
                        consts.setdefault(k, path)
                    for c in fp[0]:
                        calls.setdefault(c, path + (c,))
                        if isinstance(c, int) and c not in seen:
                            seen.add(c)
                            nxt.append((c, path + (c,)))
                frontier = nxt
            self.rc[key] = (calls, globs, consts)
        return self.rc[key]

    def judge(self, rva, oc, gc, ok, gk, oi, gi, og, gg, na, nb, show):
        """The function at rva; ours / original: callee counters oc / gc, constant sets ok / gk (>= 0x100), global
        item sets oi / gi and the items only one side has og / gg (after the gate's near rule), instruction counts
        na / nb. -> (verdict, note)."""
        plus_c, minus_c = set(oc) - set(gc), set(gc) - set(oc)
        plus_k, minus_k = ok - gk, gk - ok
        # Never the function itself: a recursive call of ours shows as +self (the original's side drops references
        # into its own body), and its body would "explain" everything the original calls.
        ok_fn = lambda x: x != rva and self.footprint(x)
        used = collections.defaultdict(list)                                 # helper -> what it explains
        explained, left = set(), []

        def explain(item, kind, helpers, label):
            for x in helpers:
                if x == item:
                    continue
                hit = self.reach(x, DEPTH)[kind].get(item)
                if hit is not None:
                    mid = hit[1:-1] if kind == 0 else hit[1:]
                    used[x].append(label + (' (in %s)' % ' < '.join(show['c'](p) for p in reversed(mid)) if mid else ''))
                    explained.add(item)
                    return True
            return False

        # Roles are fixed in two passes, so a callee is never both explained and a helper: first every callee only
        # ours has is taken as a helper the original inlined (the common case) and explains the original's extra
        # callees, globals and constants; then the original's callees that pass left unexplained are taken as helpers
        # ours inlined, and explain our extra globals and constants and those of our extra callees that explained
        # nothing in the first pass.
        fwd = [x for x in sorted(plus_c, key=str) if ok_fn(x)]              # the original inlined x
        for y in sorted(minus_c, key=str):
            if not explain(y, 0, fwd, show['c'](y)) and not ok_fn(y):
                left.append('-' + show['c'](y))
        for g in sorted(gg, key=str):
            if not explain(g, 1, fwd, show['g'](g)):
                left.append('-' + show['g'](g))
        for k in sorted(minus_k):
            if not explain(k, 2, fwd, '%#x' % k):
                left.append('-%#x' % k)
        rev = [x for x in sorted(minus_c, key=str) if x not in explained and ok_fn(x)]     # ours inlined x
        for y in sorted(plus_c, key=str):
            if y not in used and not explain(y, 0, rev, show['c'](y)) and y not in fwd:
                left.append('+' + show['c'](y))
        for g in sorted(og, key=str):
            if not explain(g, 1, rev, show['g'](g)):
                left.append('+' + show['g'](g))
        for k in sorted(plus_k):
            if not explain(k, 2, rev, '%#x' % k):
                left.append('+%#x' % k)
        # A helper that is not itself explained and explains nothing is taken as inlined only when its own body's
        # callees, constants and globals are all on the side that is supposed to hold the inlined copy.
        helpers = [(x, True) for x in fwd if x in used or x not in explained] + [(x, False) for x in rev]
        quiet = []
        for x, forward in helpers:
            if x in used:
                continue
            calls, consts, items = self.footprint(x)[:3]
            if forward and calls <= set(gc) and consts <= gk and items <= gi or \
                    not forward and calls <= set(oc) and consts <= ok and items <= oi:
                quiet.append(x)
            else:
                left.append(('+' if forward else '-') + show['c'](x))
        if not used and not quiet:
            return 'open', ''
        if left:
            return 'open', 'unexplained: ' + ' '.join(left)
        # Instruction counts: the side that inlined a helper holds a copy of its body per call site.
        hs = [x for x, _ in helpers]
        grow = sum(oc[x] * self.footprint(x)[3] for x in hs if x in plus_c) - \
               sum(gc[x] * self.footprint(x)[3] for x in hs if x in minus_c)
        parts = ['%s %s: %s' % ('via' if x in plus_c else 'ours inlines', show['c'](x), ', '.join(used[x]))
                 for x in hs if x in used]
        if quiet:
            parts.append('also %s' % ', '.join(('-' if x in minus_c else '+') + show['c'](x) for x in quiet))
        note = '; '.join(parts) + '; ins %d/%d, expected %+d' % (na, nb, grow)
        bad = self.too_long(na, nb, grow)
        if bad:
            return 'open', 'not inlined+ (%s): %s' % (bad, note)
        return 'inlined+', note

    def too_long(self, na, nb, grow):
        """The side that holds the inlined copies must not be the shorter one by more than MARGIN. Only the direction
        is checked: an inlined body shrinks by any amount (PlayMenuSound's 15-case switch folds to one case)."""
        slack, frac = MARGIN
        if grow > 0 and na - nb > slack + frac * nb:
            return 'ours is %d instructions longer though the original is the side that inlined' % (na - nb)
        if grow < 0 and nb - na > slack + frac * na:
            return 'the original is %d instructions longer though ours is the side that inlined' % (nb - na)
        return ''


def delta(a, b, show=None):
    """ours a, original b (collections of keys) -> '-x +y' text of what only one side has."""
    a, b = set(a), set(b)
    show = show or (lambda k: ('%#x' % k) if isinstance(k, int) else k)
    out = ['-%s' % show(k) for k in sorted(b - a, key=str)] + ['+%s' % show(k) for k in sorted(a - b, key=str)]
    return ' '.join(out)


UNDNAME = re.compile(r'^(?:(?:public|protected|private): )?(static |virtual )?(.+?) (__cdecl|__stdcall|__fastcall|__thiscall) '
                     r'([^()]+)\((.*)\)\s*(const)?\s*$')


def keep_out_of_line(o, missing, src, stem, out, inc):
    """A claimed function that is inline in a header has no out-of-line copy in its owner's object when nothing
    there calls it (or every call was inlined). Compile the file once more with a global holding each such
    function's address, which makes the compiler emit the copy, and take those functions from that object.
    Constructors, destructors and operators the expression below cannot name stay missing."""
    r = vc71.run(['undname'] + missing, cwd=out, check=False, capture=True)
    und = re.findall(r'Undecoration of :- "(.*)"\s*\nis :- "(.*)"', r.stdout)
    lines, k = ['#include "%s"' % src.replace('\\', '/')], 0
    for dec, text in und:
        m = UNDNAME.match(text)
        if not m:
            continue
        static, ret, cc, name, args, const = m.groups()
        cls, _, base = name.rpartition('::')
        if base.startswith('~') or (cls and base == cls.rpartition('::')[2].split('<')[0]):
            continue
        if cls and not static:
            lines.append('typedef %s (%s::*GateKeep%d)(%s) %s;' % (ret, cls, k, args, const or ''))
        else:
            lines.append('typedef %s (%s *GateKeep%d)(%s);' % (ret, cc, k, args))
        lines.append('GateKeep%d g_gateKeep%d = &%s;' % (k, k, name))
        k += 1
    if not k:
        return
    keep = os.path.join(out, stem + '.keep.cpp')
    with open(keep, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    kobj = os.path.join(out, stem + '.keep.obj')
    r = vc71.run(['cl'] + CFLAGS + inc + ['/Fo' + kobj, keep], cwd=out, check=False, capture=True)
    if r.returncode:
        print('note: the out-of-line copies of %s could not be emitted' % ', '.join(missing))
        return
    ko = Obj(kobj)
    for s in missing:
        if s in ko.funcs:
            o.funcs[s] = ko.funcs[s]
            o.labels[s] = ko.labels[s]


def main():
    args = sys.argv[1:]
    incs, claims_path, diff = [], None, None
    files = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == '-I':
            incs.append(args[i + 1]); i += 2
        elif a == '--claims':
            claims_path = args[i + 1]; i += 2
        elif a == '--diff':
            diff = args[i + 1]; i += 2
        else:
            files.append(a); i += 1
    if len(files) != 1:
        sys.exit(__doc__)
    src = os.path.abspath(files[0])
    stem = os.path.splitext(os.path.basename(src))[0]
    if claims_path is None:                           # a table beside the source (tests/pilot), else the tree's
        claims_path = os.path.join(os.path.dirname(src), 'claims.tsv')
        if not os.path.exists(claims_path):
            claims_path = os.path.join(paths.ROOT, 'checks', 'claims', stem + '.tsv')   # one table per source file
    claims = {}
    if os.path.exists(claims_path):
        for line in open(claims_path, encoding='utf-8'):
            if not line.startswith('#') and line.strip():
                r = line.rstrip('\n').split('\t')
                claims[r[0]] = int(r[1], 16)

    out = os.path.join(paths.BUILD, 'gate')
    os.makedirs(out, exist_ok=True)
    obj = os.path.join(out, stem + '.obj')
    inc = ['/I' + os.path.abspath(p) for p in incs] + ['/I' + os.path.join(paths.BUILD, 'idb'), '/I' + paths.SRC]
    r = vc71.run(['cl'] + CFLAGS + inc + ['/Fo' + obj, src], cwd=out, check=False, capture=True)
    msgs = [l for l in r.stdout.splitlines() if ': error' in l or ': warning' in l]
    for l in msgs:
        print(l)
    if r.returncode:
        sys.exit('cl failed')

    o = Obj(obj)
    missing = [s for s in claims if s not in o.funcs]
    if missing:
        keep_out_of_line(o, missing, src, stem, out, inc)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    md.detail = True
    im = fnmap.Image(paths.TARGET)
    im.build()
    names = Names()
    for line in open(os.path.join(paths.FACTS, 'symbols.tsv'), encoding='utf-8', errors='replace'):
        r = line.rstrip('\n').split('\t')
        if not line.startswith('#') and len(r) >= 3:
            rva = int(r[0], 16)
            if rva not in names or names[rva].startswith(('FUN_', 'DAT_', 'LAB_', '?')):
                names[rva] = r[2]
    for line in open(os.path.join(paths.FACTS, 'data.tsv'), encoding='utf-8', errors='replace'):
        r = line.rstrip('\n').split('\t')
        if not line.startswith('#') and len(r) >= 4 and r[3] and int(r[1], 16) > 1:
            names.items.append((int(r[0], 16), int(r[1], 16), r[3]))
    names.items.sort()
    res = Resolver(names)
    res.names = names
    rd =[x for x in im.pe.secs if x.name == '.rdata'][0]
    im.rdata = (rd.va, rd.va + rd.vsize)
    res.rdata = im.rdata
    im.iat = {}
    for dll, _first, ents in im.pe.imports():
        for hint, name, slot in ents:
            im.iat[slot] = name or ('%s#%d' % (dll, hint))

    inliner = Inliner(im, names, md)
    rows = []
    for sym in sorted(o.funcs):
        code, rel = o.funcs[sym]
        if sym not in claims:
            if sym not in o.static:
                rows.append((sym, None, 'unclaimed', '', '', '', '', '', ''))
            continue
        rva = claims[sym]
        ours = stream(code, rel, md, res, o.labels.get(sym))
        orig = original(im, rva, names, md)
        if orig is None:
            rows.append((sym, rva, 'no function at rva', '', '', '', '', '', ''))
            continue
        ta, tb = [t for t, _ in ours[0]], [t for t, _ in orig[0]]
        sim = 1.0 if ta == tb else difflib.SequenceMatcher(None, ta, tb, autojunk=False).ratio()
        def fname(k):
            if not isinstance(k, int):
                return k
            nm = names.get(k)
            return short(nm) if nm else '%x' % k

        def gname(k):
            if not isinstance(k, int):
                return k
            nm = names.get(k)
            if nm is None or nm.startswith(('DAT_', 'PTR_')):
                nm = names.inside(k) or nm
            return gkey(short(nm), names.offset(k)) if nm else '%x' % k

        show = {'c': fname, 'g': gname}
        big = lambda c: [k for k in c if k >= 0x100]
        small = lambda c: [k for k in c if k < 0x100]
        # Globals decide by item (which variable), not by offset: the original addresses a field absolutely
        # where ours goes through a register, and the reverse. An address just past an item's end is also taken
        # as the next item (`arr[count - 1]` compiles to the neighbour's address). Offsets that only one side
        # has are still shown, marked ~, for the reader.
        def items(c):
            out = {}
            for k in c:
                if isinstance(k, int):
                    b = k - names.offset(k)
                    out.setdefault(b, set()).add(k)
                else:
                    out.setdefault(k, set()).add(k)
            return out

        def near(b, other):
            return isinstance(b, int) and any(isinstance(o, int) and 0 < abs(o - x) <= 0x40 for o in other for x in (b, b + names.size(b)))

        io, ig = items(ours[3]), items(orig[3])
        only_o = [b for b in io if b not in ig and not near(b, ig)]
        only_g = [b for b in ig if b not in io and not near(b, io)]
        dg = ' '.join(['-%s' % gname(b) for b in sorted(only_g, key=str)] + ['+%s' % gname(b) for b in sorted(only_o, key=str)])
        soft = delta([k for b in io if b in ig for k in io[b]], [k for b in ig if b in io for k in ig[b]], gname)
        dc = delta(ours[1], orig[1], fname)
        dk = delta(big(ours[2]), big(orig[2]))
        ds = delta(small(ours[2]), small(orig[2]))
        verdict = 'identical' if sim == 1.0 else ('match' if not (dc or dk or dg) else 'open')
        hard_g = ' '.join(['-%s' % gname(b) for b in only_g] + ['+%s' % gname(b) for b in only_o])
        if verdict == 'open' and dc and all(x.startswith('+') for x in dc.split()) and not dk \
                and all(x.startswith('-') for x in hard_g.split()):
            verdict = 'inlined'       # ours calls helpers the original has inlined; what they touch shows as -globals
        note = ''
        if verdict == 'open':
            verdict, note = inliner.judge(rva, ours[1], orig[1], set(big(ours[2])), set(big(orig[2])), set(io), set(ig),
                                          set(only_o), set(only_g), len(ta), len(tb), show)
        if ds:
            dk = (dk + ' ~' + ds.replace(' ', ' ~')).strip()
        if soft:
            dg = (dg + ' ~' + soft.replace(' ', ' ~')).strip()
        rows.append((sym, rva, verdict, '%.3f' % sim, '%d/%d' % (len(ta), len(tb)), dc, dk, dg, note))
        if diff and diff in sym:
            xa, xb = [x for _, x in ours[0]], [x for _, x in orig[0]]
            m = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
            print('--- %s: ours | original %x' % (sym, rva))
            for tag, i1, i2, j1, j2 in m.get_opcodes():
                n = max(i2 - i1, j2 - j1)
                for k in range(n):
                    l = xa[i1 + k] if i1 + k < i2 else ''
                    rgt = xb[j1 + k] if j1 + k < j2 else ''
                    print('  %s %-44s | %s' % (' ' if tag == 'equal' else '!', l[:44], rgt))

    res = os.path.join(paths.RESULTS, 'gate')
    os.makedirs(res, exist_ok=True)
    with open(os.path.join(res, stem + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('#symbol\trva\tverdict\tsim\tins\tcalls\tconsts\tglobals\tnote\n')
        for r in rows:
            f.write('\t'.join('%x' % x if isinstance(x, int) else (x or '') for x in r) + '\n')
    print('%-44s %-7s %-9s %-6s %-8s %s' % ('symbol', 'rva', 'verdict', 'sim', 'ins', 'calls / consts / globals'))
    for sym, rva, verdict, sim, ins, dc, dk, dg, note in rows:
        print('%-44s %-7s %-9s %-6s %-8s %s' % (sym[:44], ('%x' % rva) if rva is not None else '', verdict, sim, ins,
                                                 ' / '.join(x for x in (dc, dk, dg) if x) + ('  [%s]' % note if note else '')))
    c = collections.Counter(r[2] for r in rows)
    print(', '.join('%s %d' % kv for kv in c.most_common()))


if __name__ == '__main__':
    main()
