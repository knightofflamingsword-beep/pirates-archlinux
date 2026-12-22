"""The strict gate: what tucheck.py leaves out, compared per claimed function.

    python tools/gate/strict.py <file.cpp> [--show SYMBOLPART]
    python tools/gate/strict.py --all [substring of a path ...]

tucheck.py decides on callees, constants >= 0x100 and globals, compared as sets; it leaves out string literals,
floating-point constants and vtables, does not let immediates below 0x100 decide, and compares no order. This
compiles the file the same way (its own intermediate directory, build/strict, so it never collides with a tucheck
run), takes the same claims and the same reading of the original, and compares per function:

    string   string literals referenced, by contents (ours: ??_C@ / $SG symbols, read from the object; the
             original: an address in .rdata holding a NUL-terminated printable string, narrow or UTF-16)
    float    floating-point constants, by value rounded to float (ours: __real@ symbols, constant data; the
             original: x87 / SSE operands in .rdata, a 4- or 8-byte load from .rdata with no index; both: fld1 /
             fldz, and an immediate that is a short decimal as a float bit pattern, pushed or stored). c against
             -c or 1/c, and float against double of the same value, are reported low
    small    immediates below 0x100 that are values: pushed, stored (not to the stack frame), compared, or loaded
             into a register that is then pushed / stored / compared, or reaches a call unread (`regarg`: the
             original's LTCG passes arguments in registers). Compared per value over all classes; a value in a
             different class only is low
    args     the ordered calls with their constant arguments (immediates, strings, floats, vtables; a stack slot
             holding anything else is `*`; `r:` a register argument). Calls are aligned on callee with a
             sequence matcher: the same callee with different constants is high, the same constants in another
             order is high, a constant on one side only (computed on the other) is low
    order    the same callees in another order (layout: the compilers place blocks freely), low
    vtable   vtables and other tables of code pointers stored or pushed, by class name where names know it

A difference is explained, and low, when it is in the body of a helper one side calls and the other inlined
(tucheck's inlined+ rule, to the same depth, on the original's bodies).

Severity: high (look at it), medium (small immediates), low (explained, related, counts, order).
Output: results/strict/<file stem>.tsv and a summary on stdout. --show prints both sides' events of one function.
"""
import collections, difflib, glob, math, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tucheck as T
import paramflow
from tucheck import paths, vc71, fnmap
import capstone
from capstone import x86 as cx

OUT = os.path.join(paths.BUILD, 'strict')
DEPTH = T.DEPTH

FULL = {}
for _r in ('eax', 'ebx', 'ecx', 'edx'):
    for _s in (_r, _r[1:], _r[1] + 'l', _r[1] + 'h'):
        FULL[_s] = _r
for _r in ('esi', 'edi', 'ebp', 'esp'):
    FULL[_r] = _r
    FULL[_r[1:]] = _r
    FULL[_r[1:] + 'l'] = _r
VOLATILE = ('eax', 'ecx', 'edx')
FPU_NOT_CONST = ('fnstcw', 'fstcw', 'fldcw', 'fnstsw', 'fstsw', 'fldenv', 'fnstenv', 'fstenv', 'frstor', 'fnsave',
                 'fsave', 'fst', 'fstp', 'fist', 'fistp', 'fisttp', 'fbstp', 'fbld')


# --- values ---------------------------------------------------------------------------------------------------

def f32(x):
    try:
        return struct.unpack('<f', struct.pack('<f', x))[0]
    except OverflowError:
        return x


def plausible(x):
    return x == x and not math.isinf(x) and (x == 0.0 or 1e-6 <= abs(x) <= 1e7)


def short_decimal(bits):
    """An immediate that reads as a float with a short decimal form (1.5, 0.1, 255): a float bit pattern."""
    if bits < 0x100 or bits in (0x80000000,):
        return None
    x = struct.unpack('<f', struct.pack('<I', bits & 0xffffffff))[0]
    if not plausible(x) or x == 0.0:
        return None
    s = '%.6g' % x
    if f32(float(s)) != x:
        return None
    digits = re.sub(r'e.*$', '', s).replace('-', '').replace('.', '').strip('0')
    return x if len(digits) <= 4 else None


def ftext(key):
    v, w = key if isinstance(key, tuple) else (key, 4)
    return ('%.7g' % v) + ('d' if w == 8 else '')


def esc(s):
    out = []
    for c in s:
        value = ord(c)
        if c == '\\n':
            out.append('\\\\n')
        elif c == '\\t':
            out.append('\\\\t')
        elif c == '\\r':
            out.append('\\\\r')
        elif 0xDC80 <= value <= 0xDCFF:
            out.append('\\\\x%02x' % (value - 0xDC00))
        elif value < 0x20:
            out.append('\\\\x%02x' % value)
        else:
            out.append(c)
    return ''.join(out)


def lit_bytes(x):
    """A string token's bytes (without the NUL), or None."""
    wide = x.startswith('L')
    body = x[2:-1] if wide else x[1:-1]
    body = body.replace('\\n', '\n').replace('\\t', '\t').replace('\\r', '\r')
    try:
        return body.encode('utf-16-le' if wide else 'utf-8', 'surrogateescape')
    except UnicodeEncodeError:
        return None


def printable(bs):
    # 1..13 and 0x7f..0x9f are glyphs in the game's fonts too (1 is the coin: "@NUM \x01")
    return all(c >= 0x20 or 1 <= c <= 13 for c in bs)


def cstring(read, isimm, back=True):
    """read(off, n) -> bytes around a referenced address. -> text or None."""
    # UTF-16
    w = read(0, 4)
    if len(w) == 4 and w[1] == 0 and w[3] == 0 and (0x20 <= w[0] < 0x7f or w[0] in (9, 10, 13)) and (0x20 <= w[2] < 0x7f or w[2] in (9, 10, 13)):
        out, o = [], 0
        while o < 1024:
            c = struct.unpack('<H', read(o, 2))[0]
            if c == 0:
                break
            if not (0x20 <= c < 0x7f or c in (9, 10, 13) or 0xa0 <= c < 0x100):
                out = None
                break
            out.append(chr(c))
            o += 2
        if out:
            return 'L"%s"' % esc(''.join(out))
    start = 0
    if back:
        while start > -256:
            b = read(start - 1, 1)
            if not b or b[0] == 0 or not printable(b):
                break
            start -= 1
        if start < 0 and read(start - 1, 1) != b'\0':
            return None                               # not NUL-delimited before: not the inside of a literal
    data = read(start, 2048)
    end = data.find(b'\0')
    if end < 0:
        return None
    s = data[:end]
    if not s:
        return '""' if isimm and read(-1, 1) == b'\0' else None
    if not printable(s) or not (any(0x20 <= c < 0x7f for c in s) or (all(c in (9, 10, 13) for c in s) and (isimm or read(start - 1, 1) == b'\0'))):
        return None
    if any(c < 0x20 and c not in (9, 10, 13) for c in s) and sum(1 for c in s if 0x41 <= (c | 0x20) - 0x20 <= 0x5a) < 4:
        return None                                   # glyph bytes only inside text: not three bytes of a vtable
    return '"%s"' % esc(s.decode('utf-8', 'surrogateescape'))


def mem_op(ins):
    for op in ins.operands:
        if op.type == cx.X86_OP_MEM:
            return op
    return None


def fp_width(ins):
    """-> 4 / 8 when the instruction reads a floating-point memory operand, else None."""
    m = ins.mnemonic
    op = mem_op(ins)
    if op is None:
        return None
    if m.startswith('f'):
        if m.startswith('fi') or m in FPU_NOT_CONST:
            return None
        return op.size if op.size in (4, 8) else None
    if m.endswith('ss') or m in ('cvtss2sd', 'comiss', 'ucomiss'):
        return 4
    if (m.endswith('sd') and m != 'movsd') or m in ('cvtsd2ss', 'comisd', 'ucomisd') or \
            (m == 'movsd' and any(o.type == cx.X86_OP_REG and ins.reg_name(o.reg).startswith('xmm') for o in ins.operands)):
        return 8
    return None


def classify(ins, isimm, read, code_ptr, vkey):
    """A reference to constant data. read(off, n): its bytes; code_ptr(u32): the dword points at code; vkey: the
    key of a table of code pointers. -> ('s', text) / ('f', (value, width)) / ('v', key) / None."""
    if isimm:
        d = read(0, 4)
        if len(d) == 4 and code_ptr(struct.unpack('<I', d)[0]):
            return ('v', vkey)
    w = fp_width(ins)
    if w:
        d = read(0, w)
        x = struct.unpack('<f' if w == 4 else '<d', d)[0]
        return ('f', (f32(x), w)) if x == x and not math.isinf(x) else None
    op = mem_op(ins)
    if not isimm and op is not None and op.mem.index != 0:
        return None                                   # a table indexed by a register
    s = cstring(read, isimm, back=not isimm)
    if s is not None:
        return ('s', s)
    if not isimm and op is not None and op.size in (4, 8) and ins.mnemonic in ('mov', 'push'):
        d = read(0, op.size)
        x = struct.unpack('<f' if op.size == 4 else '<d', d)[0]
        if plausible(x) and x != 0.0:
            return ('f', (f32(x), op.size))
    return None


BYVALUE = {'class NiPoint3': 3, 'class NiPoint2': 2, 'class NiColor': 3, 'class NiColorA': 4, 'struct NiPoint3': 3}


def dwords(text, types=None):
    """An undecorated function's text -> stack dwords its parameters take, or None when unknown. types: a list that
    receives each dword's parameter type."""
    i = text.find('(', text.find('__'))
    if i < 0:
        return None
    depth, cur, parts = 0, '', []
    for ch in text[i + 1:]:
        if ch in '(<':
            depth += 1
        elif ch in ')>':
            if depth == 0:
                break
            depth -= 1
        if ch == ',' and depth == 0:
            parts.append(cur.strip())
            cur = ''
        else:
            cur += ch
    parts.append(cur.strip())
    if parts == ['void'] or parts == ['']:
        return 0
    n = 0
    for p in parts:
        p = re.sub(r'\b(const|volatile)\b', '', p).strip()
        if p == '...':
            return None
        if types is not None:
            k = 2 if p in ('double', '__int64', 'unsigned __int64') else BYVALUE.get(p, 1)
            types.extend([p] * k)
        if p.endswith(('*', '&')) or '(' in p:
            n += 1
        elif p in ('double', '__int64', 'unsigned __int64'):
            n += 2
        elif p.startswith('class NiPointer<'):
            n += 1
        elif p.startswith(('class ', 'struct ', 'union ')):
            if p in BYVALUE:
                n += BYVALUE[p]
            else:
                return None
        else:
            n += 1
    return n


# --- the two sides as instruction lists with typed references ---------------------------------------------------

class XObj(T.Obj):
    """tucheck's object reader, plus the data sections and where each symbol is defined."""

    def __init__(self, path):
        T.Obj.__init__(self, path)
        d = self.d
        nsec = struct.unpack_from('<H', d, 2)[0]
        self.secdata = []
        for s in range(nsec):
            h = 20 + 40 * s
            rawsz, rawptr = struct.unpack_from('<II', d, h + 16)
            chars = struct.unpack_from('<I', d, h + 36)[0]
            self.secdata.append((d[rawptr:rawptr + rawsz] if rawptr and not chars & 0x80 else b'', chars))
        self.where = {}
        for x in self.syms:
            if x and x[2] > 0 and not x[0].startswith('.'):
                self.where.setdefault(x[0], (x[2], x[1]))
        self.secrel = []                              # per section: offset -> symbol name of a relocation there
        for s in range(nsec):
            h = 20 + 40 * s
            relptr, nrel = struct.unpack_from('<I', d, h + 24)[0], struct.unpack_from('<H', d, h + 32)[0]
            self.secrel.append({struct.unpack_from('<I', d, relptr + 10 * r)[0]: self.syms[struct.unpack_from('<I', d, relptr + 10 * r + 4)[0]][0]
                                for r in range(nrel)})

    def table(self, name):
        """The symbols a table of pointers (a vtable) of ours holds, in order, up to the first slot without one."""
        if name not in self.where:
            return []
        sec, val = self.where[name]
        rel, out = self.secrel[sec - 1], []
        while val + 4 * len(out) in rel:
            out.append(rel[val + 4 * len(out)])
        return out

    def reader(self, name, addend, literal=False):
        sec, val = self.where[name]
        data, chars = self.secdata[sec - 1]
        if chars & 0x20 or (chars & 0x80000000 and not literal) or not data:
            return None                               # code, or a variable: only read-only data is a constant
        base = val + addend

        def read(off, n):
            a = base + off
            if a < 0:
                return b''
            return data[a:a + n]
        return read


class Ctx:
    """What both sides need: the image, the names, the resolver."""

    def __init__(self):
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
        self.md.detail = True
        im = self.im = fnmap.Image(paths.TARGET)
        im.build()
        names = self.names = T.Names()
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
        res = self.res = T.Resolver(names)
        res.names = names
        rd = [x for x in im.pe.secs if x.name == '.rdata'][0]
        im.rdata = (rd.va, rd.va + rd.vsize)
        res.rdata = im.rdata
        im.iat = {}
        for dll, _first, ents in im.pe.imports():
            for hint, name, slot in ents:
                im.iat[slot] = name or ('%s#%d' % (dll, hint))
        self.vtbl = {}
        for rva, nm in dict.items(names):
            if re.search(r'_vtbl(_\d+)?$', nm):
                self.vtbl.setdefault(re.sub(r'_vtbl(_\d+)?$', '', nm), rva)
        self.retn, self.orig_cache, self.argc, self.cc, self.cdecl, self.ptypes = {}, {}, {}, {}, {}, {}
        self.tindex = None
        self.regmap = load_regmap()
        self.votes = load_votes()
        self.votes_new = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))

    def regmap_votes(self, c):
        """Our parameter slot -> the original's register, from the callers: the register holding the same constant
        as that slot in at least 80 % of the calls where both are constants (and at least three such calls)."""
        v = self.votes.get(c)
        if not v:
            return {}
        best = {}
        for (slot, reg), (n, agree) in v.items():
            if n >= 3 and agree >= 0.8 * n and agree > best.get(slot, (None, 0))[1]:
                best[slot] = (reg, agree)
        regs = collections.Counter(r for r, _a in best.values())
        return {slot: r for slot, (r, _a) in best.items() if regs[r] == 1 and not r.startswith('S')}

    def callers_agree(self, c, slot, q):
        """Do the callers' constants say that our slot is the original's stack slot q?"""
        n, agree = self.votes.get(c, {}).get((slot, 'S%d' % q), (0, 0))
        return n >= 2 and agree >= 0.8 * n

    def code_ptr(self, u):
        return (u - self.im.base) in self.im.starts       # a function's first byte: a table of code pointers

    def orig_read(self, v):
        im = self.im

        def read(off, n):
            a = v + off
            if not (im.rdata[0] <= a < im.rdata[1]):
                return b''
            return im.pe.read(a, min(n, im.rdata[1] - a))
        return read

    def vname(self, k):
        if isinstance(k, int):
            nm = self.names.get(k)
            return (re.sub(r'_vtbl(_\d+)?$', '', nm) if nm else nm) or ('table@%x' % k)
        return k

    def find_table(self, entries):
        """Our vtable's slots as rvas (None where unknown) -> the original's vtable with those slots, if exactly one."""
        known = [(k, e) for k, e in enumerate(entries) if isinstance(e, int) and e in self.im.starts]   # not __purecall's import
        if not known:
            return None
        if self.tindex is None:
            im, self.tindex = self.im, collections.defaultdict(list)
            for a in range(im.rdata[0], im.rdata[1] - 3, 4):
                u = im.pe.u32(a) - im.base
                if im.lo <= u < im.hi:
                    self.tindex[u].append(a)
        # Slots vote: the linker's ICF folds identical functions, so a slot may hold another function's address
        votes = collections.Counter()
        for k, e in known:
            for a in self.tindex.get(e, ()):
                votes[a - 4 * k] += 1
        good = [a for a, n in votes.items() if n >= max(2, len(known) - 1)]
        return good[0] if len(good) == 1 else None    # two candidates: a class that overrides nothing we know of

    def learn_argc(self, names_, cwd):
        """Our callees' decorated names -> how many stack dwords each takes (self.argc), from undname."""
        todo = sorted(n for n in set(names_) if n not in self.argc and n.startswith('?'))
        for k in range(0, len(todo), 200):
            r = vc71.run(['undname'] + todo[k:k + 200], cwd=cwd, check=False, capture=True)
            for dec, text in re.findall(r'Undecoration of :- "(.*)"\s*\nis :- "(.*)"', r.stdout):
                self.ptypes[dec] = []
                self.argc[dec] = dwords(text, self.ptypes[dec])
                self.cc[dec] = '__thiscall' in text
                self.cdecl[dec] = '__cdecl' in text
        for n in names_:
            self.argc.setdefault(n, None)

    def ret_bytes(self, rva):
        """Bytes of arguments the original function at rva pops (ret N), 0 when it pops none."""
        if rva not in self.retn:
            n = 0
            f = self.im.fns.get(rva)
            p = rva
            if f is not None:
                for tok in f.toks:
                    if tok[:1] in (b'T', b'R') and len(tok) == 5:
                        continue
                    if tok[:1] == b'\xc2' and len(tok) == 3:
                        n = struct.unpack_from('<H', tok, 1)[0]
                        break
            self.retn[rva] = n
        return self.retn[rva]

    # -- ours --
    def ours(self, o, sym):
        code, rel = o.funcs[sym]
        labels = o.labels.get(sym) or {}
        res, names = self.res, self.names
        limit = len(code)
        for off, (name, typ) in rel.items():
            if name in labels and labels[name] > off:
                limit = min(limit, labels[name] + struct.unpack_from('<i', code, off)[0])
        out = []
        for ins in self.md.disasm(code[:limit], 0):
            refs = []
            enc = ins.encoding
            for k in range(ins.size):
                r = rel.get(ins.address + k)
                if not r or r[0] in labels:
                    continue
                name, typ = r
                addend = struct.unpack_from('<i', bytes(ins.bytes[k:k + 4]).ljust(4, b'\0'))[0]
                isimm = (k == enc.imm_offset and enc.imm_size == 4)
                a = res(name)
                if ins.mnemonic == 'call' or (typ == 0x14 and ins.mnemonic == 'jmp'):
                    sn = T.short(name)
                    imported = name.startswith('__imp_') or (a is not None and '.DLL::' in names.get(a, '').upper())
                    refs.append((k, 'call', (sn if sn in T.OPERATORS.values() or a is None or imported else a, name)))
                    continue
                if name.startswith('__imp_'):
                    refs.append((k, 'call', (T.short(name), name)))
                    continue
                tok = None
                if name.startswith('??_C@'):
                    rd = o.reader(name, 0, True) if name in o.where else None
                    if rd is not None:
                        if name.startswith('??_C@_1'):
                            chars, q = [], 0
                            while q < 2048:
                                c = struct.unpack('<H', rd(q, 2).ljust(2, b'\0'))[0]
                                if not c:
                                    break
                                chars.append(chr(c))
                                q += 2
                            tok = ('s', 'L"%s"' % esc(''.join(chars)))
                        else:
                            data = rd(0, 4096)
                            s = data[:data.find(b'\0')] if b'\0' in data else data
                            tok = ('s', '"%s"' % esc(s.decode('utf-8', 'surrogateescape')))
                elif name.startswith('$SG'):
                    rd = o.reader(name, 0, True) if name in o.where else None
                    tok = ('s', cstring(rd, True, back=False) or '?') if rd else None
                elif name.startswith('__real@'):
                    hx = name[7:]
                    if len(hx) == 8:
                        tok = ('f', (f32(struct.unpack('<f', bytes.fromhex(hx)[::-1])[0]), 4))
                    elif len(hx) == 16:
                        tok = ('f', (f32(struct.unpack('<d', bytes.fromhex(hx)[::-1])[0]), 8))
                elif name.startswith('??_7'):
                    cls = name[4:].split('@@6B')[0]
                    a = res.by.get(name)                  # by the exact name: short() of ??_7?$T@ is nonsense
                    key = a if a is not None else self.vtbl.get(cls.lstrip('?$').split('@')[0] if not cls.startswith('?$') else cls)
                    if key is None:
                        g = self.find_table([res.by.get(e, res.by.get('??_G' + e[4:]) if e.startswith('??_E') else None)
                                                    for e in o.table(name)])
                        key = ('g', g, cls) if g is not None else cls      # a guess from the slots
                    tok = ('v', key)
                elif a is not None and self.im.rdata[0] <= a < self.im.rdata[1]:
                    if a in self.im.iat:
                        refs.append((k, 'call', (T.short(self.im.iat[a]), None)))
                        continue
                    tok = classify(ins, isimm, self.orig_read(a + addend), self.code_ptr, a + addend)
                elif a is None and name in o.where and not name.startswith('$'):
                    rd = o.reader(name, addend)
                    if rd is not None:
                        tok = classify(ins, isimm, rd, lambda u: False, name)
                elif a is not None:
                    refs.append((k, 'glob', a + addend))
                    continue
                refs.append((k, 'tok', tok))
            out.append((ins, refs))
        while out and bytes(out[-1][0].bytes) in fnmap.PAD:
            out.pop()
        return out

    # -- the original --
    def orig(self, rva):
        if rva in self.orig_cache:
            return self.orig_cache[rva]
        im, names = self.im, self.names
        f = im.fns.get(rva)
        if f is None:
            self.orig_cache[rva] = None
            return None
        out = []
        p = rva
        for tok in f.toks:
            if tok[:1] in (b'T', b'R') and len(tok) == 5:
                continue
            d = im.decode(p)
            ins = next(self.md.disasm(im.text[p - im.lo:p - im.lo + 16], im.base + p, 1))
            refs = []
            enc = ins.encoding
            for kind, v, o in d[2]:
                if f.s <= v < f.e:
                    continue
                if v in im.iat:
                    refs.append((o, 'call', (T.short(im.iat[v]), None)))
                    continue
                if kind == 'c' or ins.mnemonic == 'call':
                    if kind == 'a' and o == enc.imm_offset and ins.mnemonic in ('or', 'and', 'test', 'xor'):
                        continue
                    nm = names.get(v)
                    if nm is None or nm.startswith(('DAT_', 'PTR_')):
                        nm = names.inside(v) or nm
                    sn = T.short(nm) if nm else '%x' % v
                    imported = nm is not None and ('.DLL::' in nm.upper() or nm.startswith(('__imp_', 'PTR_')) or v >= im.rdata[0])
                    if imported:
                        sn = T.short(re.sub(r'^PTR_', '', nm).rsplit('_', 1)[0] if nm.startswith('PTR_') else nm)
                    refs.append((o, 'call', (sn if sn in T.OPERATORS.values() or imported else v, None)))
                    continue
                tok = None
                if im.rdata[0] <= v < im.rdata[1]:
                    tok = classify(ins, o == enc.imm_offset, self.orig_read(v), self.code_ptr, v)
                elif not (kind == 'a' and o == enc.imm_offset and ins.mnemonic in ('or', 'and', 'test', 'xor')):
                    refs.append((o, 'glob', v))
                    continue
                if kind == 'a' and o == enc.imm_offset and ins.mnemonic in ('or', 'and', 'test', 'xor'):
                    # a large mask that happens to look like an address, unless it is a string: `c ? "x" : NULL`
                    # is `sbb eax, eax; not eax; and eax, offset "x"`
                    if not (tok and tok[0] == 's'):
                        continue
                refs.append((o, 'tok', tok))
            out.append((ins, refs))
            p += d[0]
        self.orig_cache[rva] = out
        return out


# --- events ------------------------------------------------------------------------------------------------------

class Ev:
    __slots__ = ('strs', 'flts', 'vts', 'small', 'calls', 'n', 'imms', 'cname')

    def __init__(self):
        self.imms = set()
        self.strs, self.flts, self.vts, self.small = (collections.Counter() for _ in range(4))
        self.calls = []
        self.cname = {}                               # ours: callee key -> decorated name


def tokstr(ctx, t):
    if t == '*':
        return '*'
    if t[0] == 'r':
        return 'r:' + tokstr(ctx, t[1])
    k, v = t
    if k == 'i':
        return '%#x' % v if v >= 0x100 else str(v)
    if k == 'f':
        return ftext(v)
    if k == 's':
        return v if len(v) < 60 else v[:56] + '..."'
    if k == 'v':
        return 'vt:' + ctx.vname(v)
    if k == 'r':
        return 'r:' + tokstr(ctx, v)
    if k == 'alt':
        return '|'.join(sorted(tokstr(ctx, x) for x in v))
    return str(t)


def imm_token(v):
    x = short_decimal(v)
    return ('f', (x, 4)) if x is not None else ('i', v & 0xffffffff)


def merge_tok(x, y):
    if x == y:
        return x
    alts = set()
    for t in (x, y):
        alts.update(t[1] if isinstance(t, tuple) and t[0] == 'alt' else (t,))
    return ('alt', frozenset(alts))


class Flow:
    """The stack of pushed arguments and the registers holding constants, at one point of the code."""
    __slots__ = ('pending', 'track')

    def __init__(self, pending=None, track=None):
        self.pending = pending if pending is not None else []
        self.track = track if track is not None else {}

    def copy(self):
        return Flow(list(self.pending), {r: list(v) for r, v in self.track.items()})

    def merge(self, other):
        """Two paths meet: the stack slot by slot (`a ? "x" : "y"` pushes one of two), the registers that agree."""
        if len(other.pending) == len(self.pending):
            self.pending = [merge_tok(x, y) for x, y in zip(self.pending, other.pending)]
        for r in list(self.track):
            if r not in other.track or other.track[r][0] != self.track[r][0]:
                del self.track[r]


def events(seq, ctx, side):
    """The instruction list of one function -> Ev. Straight-line with the jumps followed forward: the argument stack
    and the constants in registers flow along jumps to their targets and merge where paths meet."""
    ev = Ev()
    ev.n = len(seq)
    smalls, retracted, lids = [], set(), [0]
    fl = Flow()                                       # track: register -> [token, read since loaded, load id]
    saved = {}                                        # address -> Flow arriving there by a jump
    dead = False
    prologue = True
    frame = any(i.mnemonic == 'mov' and i.op_str == 'ebp, esp' for i, _ in seq[:6])
    lo = seq[0][0].address if seq else 0
    hi = seq[-1][0].address + seq[-1][0].size if seq else 0
    # loop heads: a register that held a constant on the way in may hold anything when the back edge arrives
    heads = collections.defaultdict(set)              # loop head -> registers the loop writes
    for i_, _r in seq:
        if i_.mnemonic.startswith('j') and i_.operands and i_.operands[0].type == cx.X86_OP_IMM \
                and lo <= i_.operands[0].imm <= i_.address:
            h = i_.operands[0].imm
            for j_, _q in seq:
                if h <= j_.address <= i_.address:
                    try:
                        heads[h].update(FULL.get(j_.reg_name(r)) for r in j_.regs_access()[1])
                    except capstone.CsError:
                        pass
                    if j_.mnemonic == 'call':
                        heads[h].update(VOLATILE)
    for idx, (ins, refs) in enumerate(seq):
        A = ins.address
        if dead:
            fl = saved.pop(A, None) or Flow()
            dead = False
        elif A in saved:
            fl.merge(saved.pop(A))
        if A in heads:
            for r in heads[A]:
                fl.track.pop(r, None)
        pending, track = fl.pending, fl.track
        m, ops = ins.mnemonic, ins.operands
        enc = ins.encoding
        imm_ref = disp_ref = None
        call_key = call_name = None
        for o, kind, val in refs:
            if kind == 'glob':
                kind, val = 'tok', None                   # an address, not a constant (as before globals had refs)
            if kind == 'call':
                call_key, call_name = val
            elif o == enc.imm_offset:
                imm_ref = ('ref', val)
            else:
                disp_ref = ('ref', val)
            if kind == 'tok' and val is not None:
                k, x = val
                if k == 's':
                    ev.strs[x] += 1
                elif k == 'f':
                    ev.flts[x] += 1
                elif k == 'v':
                    ev.vts[x] += 1
        if m == 'fld1':
            ev.flts[(1.0, 4)] += 1
        elif m == 'fldz':
            ev.flts[(0.0, 4)] += 1
        reg = lambda op: FULL.get(ins.reg_name(op.reg))
        if prologue:
            if (m == 'push' and ops and ops[0].type == cx.X86_OP_REG) or \
                    (m in ('sub', 'and') and ops and ops[0].type == cx.X86_OP_REG and reg(ops[0]) == 'esp') or \
                    (m == 'mov' and ins.op_str == 'ebp, esp'):
                continue
            prologue = False
        imm = None
        for op in ops:
            if op.type == cx.X86_OP_IMM:
                imm = op.imm & 0xffffffff
        if imm_ref is not None:
            imm_tok = imm_ref[1]                      # an address: a constant's token, or None (a global)
            imm_small = None
        elif imm is not None:
            ev.imms.add(imm)
            imm_tok = imm_token(imm)
            imm_small = imm if imm < 0x100 else None
        else:
            imm_tok = imm_small = None

        def tracked(op):
            if op.type == cx.X86_OP_REG:
                r = reg(op)
                if r in track:
                    track[r][1] = True
                    return track[r][0]
            return None

        def stack_mem(op):
            b = ins.reg_name(op.mem.base) if op.mem.base else ''
            return b == 'esp' or (frame and b == 'ebp')

        handled_reads = set()
        if m == 'push' and ops:
            op = ops[0]
            if op.type == cx.X86_OP_IMM:
                t = imm_tok or '*'
                if imm_small is not None:
                    smalls.append(('pushed', imm_small, None))
                if imm_tok and imm_tok[0] == 'f' and imm_ref is None:
                    ev.flts[imm_tok[1]] += 1
            elif op.type == cx.X86_OP_REG:
                t = tracked(op) or '*'
                handled_reads.add(reg(op))
                if t != '*' and t[0] == 'i' and t[1] < 0x100:
                    smalls.append(('pushed', t[1], track[reg(op)][2]))
            else:
                t = disp_ref[1] if disp_ref and disp_ref[1] else '*'
            pending.append(t)
        elif m == 'mov' and len(ops) == 2 and ops[0].type == cx.X86_OP_MEM:
            st = stack_mem(ops[0])
            if ops[1].type == cx.X86_OP_IMM:
                if imm_small is not None and not st:
                    smalls.append(('stored', imm_small, None))
                if imm_tok and imm_tok[0] == 'f' and imm_ref is None:
                    ev.flts[imm_tok[1]] += 1
            elif ops[1].type == cx.X86_OP_REG:
                t = tracked(ops[1])
                handled_reads.add(reg(ops[1]))
                if t and t[0] == 'i' and t[1] < 0x100 and not st:
                    smalls.append(('stored', t[1], track[reg(ops[1])][2]))
        elif m == 'cmp' and len(ops) == 2:
            prev = seq[idx - 1][0] if idx else None
            loop_end = prev is not None and prev.mnemonic in ('add', 'inc') and prev.operands and ops[0].type == cx.X86_OP_REG \
                and prev.operands[0].type == cx.X86_OP_REG and prev.operands[0].reg == ops[0].reg
            if ops[1].type == cx.X86_OP_IMM and imm_small is not None and not loop_end:
                # (not the end of a loop counted in bytes: dd esi, 0x3c; cmp esi, 0x78 against dec esi; jnz)
                smalls.append(('compared', imm_small, None))
            elif ops[1].type == cx.X86_OP_REG:
                t = tracked(ops[1])
                handled_reads.add(reg(ops[1]))
                if t and t[0] == 'i' and t[1] < 0x100:
                    smalls.append(('compared', t[1], track[reg(ops[1])][2]))
        elif m == 'sub' and len(ops) == 2 and ops[0].type == cx.X86_OP_REG and reg(ops[0]) == 'esp' \
                and ops[1].type == cx.X86_OP_IMM and imm is not None and imm <= 0x40:
            pending.extend(['*'] * (imm // 4))
        if m == 'call' or (m == 'jmp' and call_key is not None):
            key = call_key
            if key is None:
                op = ops[0] if ops else None
                if op is not None and op.type == cx.X86_OP_MEM and op.mem.base and not op.mem.index:
                    key = 'ind+%x' % (op.mem.disp & 0xffffffff)
                else:
                    key = 'ind'
            nxt = seq[idx + 1][0] if idx + 1 < len(seq) else None
            imp = re.search(r'@(\d+)$', call_name or '') if (call_name or '').startswith('__imp_') else None
            if call_name and ctx.argc.get(call_name) is not None:
                n = ctx.argc[call_name]
            elif imp:
                n = int(imp.group(1)) // 4
            elif nxt is not None and nxt.mnemonic == 'add' and nxt.op_str.startswith('esp, '):
                n = (nxt.operands[1].imm & 0xffffffff) // 4
            elif side == 'orig' and isinstance(key, int) and key in ctx.im.fns:   # ret N, or a cdecl callee
                n = ctx.ret_bytes(key) // 4
                if not n:
                    # cdecl: the clean-up may come a few instructions later (`call f; sub [g], ebp; ...; add esp, 0x10`)
                    n = 0
                    for later, _r in seq[idx + 1:idx + 8]:
                        if later.mnemonic == 'add' and later.op_str.startswith('esp, '):
                            n = (later.operands[1].imm & 0xffffffff) // 4
                            break
                        if later.mnemonic in ('call', 'ret', 'push') or later.mnemonic.startswith('j'):
                            break
            else:
                n = len(pending)
            n = min(n, len(pending))
            args = tuple(reversed(pending[len(pending) - n:])) if n else ()
            del pending[len(pending) - n:]
            regs = []
            for r, st in sorted(track.items()):
                if not st[1]:
                    regs.append(('r', st[0], r))
                    if st[0][0] == 'i' and st[0][1] < 0x100:
                        smalls.append(('regarg', st[0][1], st[2]))
                    st[1] = True
            ev.calls.append((key, args, tuple(regs)))
            if call_name:
                ev.cname[key] = call_name
            for r in VOLATILE:
                track.pop(r, None)
            if m == 'jmp':
                dead = True
            continue
        if m == 'ret' or m == 'jmp' or m.startswith('j'):
            # a jump: what flows to a forward target inside the function; after ret / jmp nothing falls through
            if ops and ops[0].type == cx.X86_OP_IMM and A < ops[0].imm < hi:
                tgt = ops[0].imm
                if tgt in saved:
                    saved[tgt].merge(fl)
                else:
                    saved[tgt] = fl.copy()
            if m in ('ret', 'jmp'):
                dead = True
                continue
        try:
            rd, wr = ins.regs_access()
        except capstone.CsError:
            rd, wr = [], []
        for r in rd:
            fr = FULL.get(ins.reg_name(r))
            if fr in track and fr not in handled_reads:
                track[fr][1] = True
        if m in ('dec', 'inc', 'add', 'sub') and ops and ops[0].type == cx.X86_OP_REG and reg(ops[0]) in track:
            retracted.add(track[reg(ops[0])][2])          # a loop counter, not a value
        for r in wr:
            track.pop(FULL.get(ins.reg_name(r)), None)
        # loads of a constant into a register
        if len(ops) == 2 and ops[0].type == cx.X86_OP_REG and (ops[0].size == 4 or (ops[0].size == 1 and
                                                                     ins.reg_name(ops[0].reg).endswith('l'))):
            dst = reg(ops[0])
            tok = None
            if m == 'mov' and ops[1].type == cx.X86_OP_IMM and imm_tok is not None:
                tok = imm_tok
                if tok[0] == 'f' and imm_ref is None:
                    ev.flts[tok[1]] += 1              # a float's bits through a register (`mov eax, 0xc9742400`)
            elif m == 'xor' and ops[1].type == cx.X86_OP_REG and ops[1].reg == ops[0].reg:
                tok = ('i', 0)
            elif m == 'or' and ops[1].type == cx.X86_OP_IMM and imm == 0xffffffff:
                tok = ('i', 0xffffffff)
            elif m == 'lea' and ops[1].type == cx.X86_OP_MEM and disp_ref and disp_ref[1] \
                    and not ops[1].mem.base and not ops[1].mem.index:
                tok = disp_ref[1]
            if tok is not None:
                lids[0] += 1
                track[dst] = [tok, False, lids[0]]
    for c, v, lid in smalls:
        if lid is None or lid not in retracted:
            ev.small[(c, v)] += 1
    return ev


# --- comparison ----------------------------------------------------------------------------------------------------

class Judge:
    def __init__(self, ctx, owner=None):
        self.ctx = ctx
        self.owner = owner or {}                      # our decorated names -> the object holding the body
        self.fp, self.fpo = {}, {}

    def footprint_ours(self, name):
        """The same from our own body of a helper (one that is inline in a header: the original has no copy)."""
        if name in self.fpo:
            return self.fpo[name]
        self.fpo[name] = None
        out = {'string': set(), 'float': set(), 'vtable': set(), 'small': set(), 'calls': set()}
        frontier, seen = [name], {name}
        for _ in range(DEPTH):
            nxt = []
            for f in frontier:
                o = self.owner.get(f)
                if o is None or f not in o.funcs:
                    continue
                e = events(self.ctx.ours(o, f), self.ctx, 'ours')
                out['string'].update(e.strs)
                out['float'].update(v for v, w in e.flts)
                out['vtable'].update(e.vts)
                out['small'].update(v for c, v in e.small)
                for c, n in e.cname.items():
                    out['calls'].add(c)
                    if n not in seen:
                        seen.add(n)
                        nxt.append(n)
            frontier = nxt
        self.fpo[name] = out
        return out

    def footprint(self, rva):
        """kind -> set of keys in an original function's body and the bodies it calls, to DEPTH."""
        if rva in self.fp:
            return self.fp[rva]
        self.fp[rva] = None
        out = {'string': set(), 'float': set(), 'vtable': set(), 'small': set(), 'calls': set()}
        frontier, seen = [rva], {rva}
        for _ in range(DEPTH):
            nxt = []
            for f in frontier:
                seq = self.ctx.orig(f) if isinstance(f, int) else None
                if seq is None:
                    continue
                e = events(seq, self.ctx, 'orig')
                out['string'].update(e.strs)
                out['float'].update(v for v, w in e.flts)
                out['vtable'].update(e.vts)
                out['small'].update(v for c, v in e.small)
                for c, _a, _r in e.calls:
                    out['calls'].add(c)
                    if isinstance(c, int) and c not in seen:
                        seen.add(c)
                        nxt.append(c)
            frontier = nxt
        self.fp[rva] = out
        return out

    def explain(self, kind, key, helpers, names=None):
        for x in helpers:
            fp = self.footprint(x) if isinstance(x, int) else None
            if fp and key in fp[kind]:
                return x
            n = (names or {}).get(x)
            fp = self.footprint_ours(n) if n else None
            if fp and key in fp[kind]:
                return x
        return None

    def compare(self, rva, a, b):
        """ours a, the original b (Ev) -> [(kind, ours-only, original-only, severity, note)]."""
        ctx = self.ctx
        out = []
        ca = collections.Counter(c for c, _x, _r in a.calls)
        cb = collections.Counter(c for c, _x, _r in b.calls)
        fwd = sorted((x for x in set(ca) - set(cb) if x != rva), key=str)   # the original inlined x (its body: the original's, or ours)
        rev = sorted((x for x in set(cb) - set(ca) if isinstance(x, int) and x != rva), key=str)   # ours inlined x
        common = sorted((x for x in set(ca) & set(cb) if x != rva), key=str)                  # one copy inlined, another called
        fname = lambda k: T.short(ctx.names[k]) if isinstance(k, int) and k in ctx.names else ('%x' % k if isinstance(k, int) else k)

        def multiset(kind, A, B, show, keyf=lambda k: k, related=None):
            ka = collections.Counter()
            kb = collections.Counter()
            for k, n in A.items():
                ka[keyf(k)] += n
            for k, n in B.items():
                kb[keyf(k)] += n
            only_a = sorted(set(ka) - set(kb), key=str)
            only_b = sorted(set(kb) - set(ka), key=str)
            # related values (c / -c / 1/c; a product the other side folded)
            if related:
                # c = y * z or y / z, with y and z only on the other side (one compiler folded the product)
                for mine, other, a_side in ((only_a, only_b, True), (only_b, only_a, False)):
                    for x in list(mine):
                        hit = next(((y, z) for y in other for z in other
                                    if z is not y and y and z and (close(x, y * z) or close(x, y / z))), None)
                        if hit:
                            y, z = hit
                            out.append((kind, show(x) if a_side else '%s %s' % (show(y), show(z)),
                                        '%s %s' % (show(y), show(z)) if a_side else show(x), 'low', 'related: folded'))
                            mine.remove(x)
                            other.remove(y)
                            other.remove(z)
                for x in list(only_a):
                    for y in list(only_b):
                        why = related(x, y, ka, kb)
                        if why:
                            out.append((kind, show(x), show(y), 'low', why))
                            only_a.remove(x)
                            only_b.remove(y)
                            break
                # c against -c or 1/c that the other side has more often
                for mine, km, ko, a_side in ((only_a, ka, kb, True), (only_b, kb, ka, False)):
                    for x in list(mine):
                        y = next((y for y in ko if (ko[y] > km[y] or x == -y) and y and x and (x == -y or abs(x * y - 1.0) < 1e-6)), None)
                        if y is not None:
                            why = 'related: %s of %.7g' % ('negated' if x == -y else 'reciprocal', y)
                            out.append((kind, show(x) if a_side else '', '' if a_side else show(x), 'low', why))
                            mine.remove(x)
            if kind == 'float':
                for mine, a_side in ((only_a, True), (only_b, False)):
                    if 1.0 in mine:                   # `x * 1.0f` folded away by one compiler (a default factor)
                        out.append((kind, '1' if a_side else '', '' if a_side else '1', 'low', '1.0 folded away on one side'))
                        mine.remove(1.0)
                    if 0.0 in mine:                   # fldz, a stored integer 0 (`mov [esp+x], 0; fld [esp+x]`), a constant
                        out.append((kind, '0' if a_side else '', '' if a_side else '0', 'low', '0.0 materialised differently'))
                        mine.remove(0.0)
                    for x in list(mine):
                        if x == 0.0 or x == 4294967296.0:
                            continue
                        others = set(kb if a_side else ka)
                        mine_all = set(ka if a_side else kb)
                        why = ''
                        for y in others:
                            if not y:
                                continue
                            r = x / y
                            if abs(r - 1.0) < 3e-7:
                                why = 'related: %.7g rounded differently' % y
                            elif y in mine_all and any(abs(r - k) < 1e-5 for k in range(2, 17)):
                                why = 'related: %d x %.7g, %.7g on both sides (an unrolled loop)' % (round(r), y, y)
                            elif abs(r - 2.0) < 1e-6 or abs(r - 0.5) < 1e-6:
                                why = 'related: %.7g folded with 2 (the other side adds the value to itself)' % y
                            if why:
                                break
                        if why:
                            out.append((kind, show(x) if a_side else '', '' if a_side else show(x), 'low', why))
                            mine.remove(x)
                    if 4294967296.0 in mine:          # 2^32: cl's fix-up after fild of an unsigned int
                        out.append((kind, '4294967296' if a_side else '', '' if a_side else '4294967296', 'medium',
                                    'an unsigned to float conversion on one side only: check the signedness of the operand'))
                        mine.remove(4294967296.0)
            if kind == 'vtable':
                # a vtable a constructor both sides call also stores (the original's ICF folds an empty subclass's
                # vtable into its base's: `new Derived` stores the base's vtable again after the base constructor)
                for side, lst in ((only_a, rev + common), (only_b, fwd + common)):
                    for x in list(lst and side):
                        h = self.explain(kind, x, lst)
                        if h is not None:
                            out.append((kind, show(x) if side is only_a else '', show(x) if side is only_b else '',
                                        'low', 'also stored by %s' % fname(h)))
                            side.remove(x)
                # a vtable of ours the names do not know against an unnamed table of the original
                for x in [x for x in only_a if not isinstance(x, int)]:     # our class name inside the original's name for it
                    y = next((y for y in only_b if isinstance(y, int) and x.lower() in ctx.vname(y).lower()), None)
                    if y is not None:
                        only_a.remove(x)
                        only_b.remove(y)
                ua = [x for x in only_a if not isinstance(x, int)]
                ub = [x for x in only_b if isinstance(x, int) and not ctx.names.get(x, '').endswith('_vtbl')
                      and not re.search(r'_vtbl_\d+$', ctx.names.get(x, ''))]
                # a vtable of ours not found in the original stands against one of the original's, named or not
                ub += [x for x in only_b if isinstance(x, int) and x not in ub][:max(0, len(ua) - len(ub))]
                if ua or ub:
                    # the names cannot say: a base class's vtable stored by an inlined constructor and overwritten
                    # by the derived one's (one compiler drops the dead store), or one table under two names
                    out.append((kind, ' '.join(map(show, ua)), ' '.join(map(show, ub)), 'low',
                                'without a name on one side: cannot be compared (give the vtable a name in checks/names)'))
                    for x in ua:
                        only_a.remove(x)
                    for x in ub:
                        only_b.remove(x)
            if kind == 'string':
                # a literal of up to three characters that the other compiler stores as an immediate ("\r\n")
                for mine, E, a_side in ((only_a, b, True), (only_b, a, False)):
                    for x in list(mine):
                        raw = lit_bytes(x)
                        if raw is not None and len(raw) <= 3 and (int.from_bytes(raw, 'little') in E.imms or
                                                                  int.from_bytes(raw + (b'\0' if not x.startswith('L') else b'\0\0'), 'little') in E.imms):
                            out.append((kind, show(x) if a_side else '', '' if a_side else show(x), 'low', 'stored as an immediate on the other side'))
                            mine.remove(x)
            hard_a, hard_b, notes = [], [], []
            for x in only_a:
                h = self.explain(kind, x, rev + common, a.cname)
                if h is not None:
                    notes.append('+%s: ours inlines %s' % (show(x), fname(h)))
                else:
                    hard_a.append(x)
            for x in only_b:
                h = self.explain(kind, x, fwd + common, a.cname)
                if h is not None:
                    notes.append('-%s: via %s' % (show(x), fname(h)))
                else:
                    hard_b.append(x)
            if hard_a or hard_b:
                out.append((kind, ' '.join(show(x) for x in hard_a), ' '.join(show(x) for x in hard_b), 'high', ''))
            if notes:
                out.append((kind, '', '', 'low', '; '.join(notes)))
            cnt = ['%s %d/%d' % (show(k), ka[k], kb[k]) for k in sorted(set(ka) & set(kb), key=str) if ka[k] != kb[k]]
            if cnt:
                out.append((kind, '', '', 'low', 'counts ours/original: ' + ', '.join(cnt)))

        def close(p, q):
            return abs(p - q) <= 1e-5 * max(abs(p), abs(q))

        def rel_f(x, y, ka, kb):
            if x == -y and x != 0:
                return 'related: negated'
            if x and y and abs(x * y - 1.0) < 1e-6:
                return 'related: reciprocal'
            # x * y folded into one constant by one compiler: the factor is counted once more on the other side
            for z in set(ka) | set(kb):
                if not z or z in (1.0, -1.0):
                    continue
                more_b, more_a = kb[z] > ka[z], ka[z] > kb[z]
                if more_b and (close(x, y * z) or close(x, y / z)):
                    return 'related: folded with %.7g' % z
                if more_a and (close(y, x * z) or close(y, x / z)):
                    return 'related: folded with %.7g' % z
                # x = y * z^n: a chain of factors folded (`a * 1.6f * 1.6f * 0.98f`)
                for n in range(2, 5):
                    if more_b and kb[z] - ka[z] >= n and (close(x, y * z ** n) or close(x, y / z ** n)):
                        return 'related: folded with %.7g^%d' % (z, n)
                    if more_a and ka[z] - kb[z] >= n and (close(y, x * z ** n) or close(y, x / z ** n)):
                        return 'related: folded with %.7g^%d' % (z, n)
            return ''

        multiset('string', a.strs, b.strs, lambda s: s)
        # floats: by value; the width separately
        multiset('float', a.flts, b.flts, lambda v: '%.7g' % v, keyf=lambda k: k[0], related=rel_f)
        wa = collections.Counter(k for k in a.flts)
        wb = collections.Counter(k for k in b.flts)
        va = {v for v, w in wa}
        vb = {v for v, w in wb}
        width = ['%.7g ours %s, original %s' % (v, '/'.join(str(w) for vv, w in sorted(wa) if vv == v),
                                                 '/'.join(str(w) for vv, w in sorted(wb) if vv == v))
                 for v in sorted(va & vb)
                 if {w for vv, w in wa if vv == v} != {w for vv, w in wb if vv == v}]
        if width:
            out.append(('float', '', '', 'low', 'width (4 float, 8 double): ' + '; '.join(width)))
        # a vtable of ours found by its slots is a guess: it counts when the original has it, else it is unnamed
        avts = collections.Counter()
        for k, n in a.vts.items():
            avts[k[1] if isinstance(k, tuple) and k[1] in b.vts else (k[2] if isinstance(k, tuple) else k)] += n
        multiset('vtable', avts, b.vts, ctx.vname)

        # small immediates: per value over all classes
        ta, tb = collections.Counter(), collections.Counter()
        # (*vtable[0])(1): the deleting destructor a smart pointer's release calls, one side's temporary only
        for (c, v), n in a.small.items():
            ta[v] += n
        for (c, v), n in b.small.items():
            tb[v] += n
        for E, T_ in ((a, ta), (b, tb)):
            T_[1] -= sum(1 for c, x, r in E.calls if c == 'ind+0' and x[:1] == (('i', 1),))
            if T_[1] <= 0:
                del T_[1]
        cls_of = lambda E, v: ','.join('%s%s' % (c, '' if n == 1 else 'x%d' % n) for (c, vv), n in sorted(E.small.items()) if vv == v)
        hard_a, hard_b, notes = [], [], []
        # `x < 16` against `x <= 15`: a bound compared only, one apart, as often on each side
        only_cmp = lambda E, v: all(c == 'compared' for (c, vv) in E.small if vv == v)
        for v in sorted(set(ta) - set(tb)):
            for w in (v + 1, v - 1):
                if w in tb and w not in ta and tb[w] == ta[v] and only_cmp(a, v) and only_cmp(b, w):
                    notes.append('compared %d against %d (< against <=)' % (v, w))
                    del ta[v], tb[w]
                    break
        for v in sorted(set(ta) | set(tb)):
            if ta[v] == tb[v]:
                continue
            if v not in tb or v not in ta:
                side = 'a' if v not in tb else 'b'
                h = self.explain('small', v, (rev if side == "a" else fwd) + common, a.cname)
                text = '%d(%s)' % (v, cls_of(a if side == 'a' else b, v))
                if h is not None:
                    notes.append(('+' if side == 'a' else '-') + text + (': ours inlines ' if side == 'a' else ': via ') + fname(h))
                elif side == 'a':
                    hard_a.append(text)
                else:
                    hard_b.append(text)
            else:
                notes.append('%d %d/%d (%s | %s)' % (v, ta[v], tb[v], cls_of(a, v), cls_of(b, v)))
        if hard_a or hard_b:
            out.append(('small', ' '.join(hard_a), ' '.join(hard_b), 'medium', ''))
        if notes:
            out.append(('small', '', '', 'low', '; '.join(notes)))

        # calls with their constant arguments
        # Per callee, every call of ours against every call of the original's (the compilers lay blocks out in
        # different orders, so the n-th call in the code is not the n-th call in the source): calls with the same
        # constants in the same order pair first, then calls whose constants are the same with some of them in
        # registers, and what is left pairs in code order.
        ka = [str(c) for c, _x, _r in a.calls]
        kb = [str(c) for c, _x, _r in b.calls]
        ga, gb = collections.defaultdict(list), collections.defaultdict(list)
        for i, (c, x, r) in enumerate(a.calls):
            ga[c].append((i, x, r))
        for j, (c, x, r) in enumerate(b.calls):
            gb[c].append((j, x, r))
        stack = lambda x: tuple(t for t in x if t != '*')
        allc = lambda x, r: collections.Counter(list(stack(x)) + [t[1] for t in r])
        desc = lambda xs, rs: '(%s)' % ', '.join([tokstr(ctx, t) for t in xs] + [tokstr(ctx, t) for t in rs])
        hi, lo, med = [], [], []
        allpairs = []
        # every literal is on both sides (the string comparison above is clean): a call that differs in strings only
        # is two calls paired the wrong way round (varargs and register formats blur the pairing)
        same_strings = set(a.strs) == set(b.strs)

        def moved_zero(u, v):
            # one 0 / -1 taken out at one place and put in at another: a constant the original's LTCG passes in
            # another slot (the draw calls' trailing 0), not two values swapped
            for i, t in enumerate(u):
                if t in (('i', 0), ('i', 0xffffffff)):
                    w = u[:i] + u[i + 1:]
                    for j in range(len(v)):
                        if v[j] == t and v[:j] + v[j + 1:] == w:
                            return True
            return False
        is_str = lambda t: isinstance(t, tuple) and (t[0] == 's' or (t[0] == 'alt' and all(
            isinstance(u, tuple) and u[0] == 's' for u in t[1])))
        members = lambda c: collections.Counter(u for t, n in c.items() for u in (t[1] if isinstance(t, tuple) and
                                                 t[0] == 'alt' else (t,)) for _ in range(n))
        for c in ga:
            if c not in gb:
                continue
            la, lb = list(ga[c]), list(gb[c])
            # all the constants this callee gets, over all its calls: the same on both sides means the calls only
            # paired wrongly (an argument counted with the neighbouring call), unless one call has them in another order
            pooled = lambda L: members(sum((allc(x, r) for _i, x, r in L), collections.Counter()))
            same_pool = pooled(la) == pooled(lb)
            for same in (lambda p, q: stack(p[1]) == stack(q[1]) and allc(*p[1:]) == allc(*q[1:]),
                         lambda p, q: allc(*p[1:]) == allc(*q[1:]) and len(stack(p[1])) != len(stack(q[1]))):
                for p in list(la):
                    for q in lb:
                        if same(p, q):
                            la.remove(p)
                            lb.remove(q)
                            allpairs.append((c, p, q))
                            break
            # the same constants rotated by one place: an argument of a neighbouring call counted with this one
            # (merged stack clean-up, a register argument); a swap of two constants is not a rotation from three on
            rot = lambda u, v: len(u) >= 3 and len(u) == len(v) and u != v and (u[1:] + u[:1] == v or u[-1:] + u[:-1] == v)
            for p in list(la):
                for q in lb:
                    if rot(stack(p[1]), stack(q[1])):
                        lo.append(('%s#%d' % (fname(c), [n for n, _x, _r in ga[c]].index(p[0])), desc(*p[1:]) + ' rotated', desc(*q[1:])))
                        la.remove(p)
                        lb.remove(q)
                        break
            # what is left pairs by the constants it shares, then in code order
            pairs = []
            while la and lb:
                best = max(((sum(n * (100 if isinstance(t, tuple) and t[0] == 's' else 1)
                                 for t, n in (members(allc(*p[1:])) & members(allc(*q[1:]))).items()),
                             -abs(ia - ib), ia, ib)
                            for ia, p in enumerate(la) for ib, q in enumerate(lb)))
                pairs.append((la.pop(best[2]), lb.pop(best[3])))
            allpairs.extend((c, p_, q_) for p_, q_ in pairs)
            for k, ((i, xa, ra), (j, xb, rb)) in enumerate(pairs):
                ma, mb = allc(xa, ra), allc(xb, rb)
                where = '%s#%d' % (fname(c), [n for n, _x, _r in ga[c]].index(i))
                sa_, sb_ = collections.Counter(stack(xa)), collections.Counter(stack(xb))
                oa, ob = sa_ - sb_, sb_ - sa_
                rbl = collections.Counter(t[1] for t in rb) - oa     # the original's register constants left over
                oa -= collections.Counter(t[1] for t in rb)          # in a register on the other side
                ob -= collections.Counter(t[1] for t in ra)
                for mine, other in ((oa, ob), (ob, oa)):             # one of the values two paths push
                    for t in list(mine):
                        if isinstance(t, tuple) and t[0] == 'alt':
                            m = next((u for u in other if other[u] > 0 and (u in t[1] or u == '*')), None) \
                                or ('*' if '*' in t[1] else None)
                            if m is not None:
                                mine[t] -= 1
                                if m in other:
                                    other[m] -= 1
                    mine += collections.Counter()
                    other += collections.Counter()
                oa += collections.Counter()
                ob += collections.Counter()
                if not oa and not ob:
                    if sa_ == sb_ and stack(xa) != stack(xb) and len(stack(xa)) == len(stack(xb)):
                        if moved_zero(list(stack(xa)), list(stack(xb))):
                            lo.append((where, desc(xa, ra), desc(xb, rb) + ' (one 0 / -1 in another place)'))
                        else:
                            hi.append((where, desc(xa, ra), desc(xb, rb), 'same constants, another order'))
                    continue
                if ma == mb:
                    lo.append((where, desc(xa, ra), desc(xb, rb)))
                elif oa and ob and same_strings and (all(is_str(t) for t in oa) or all(is_str(t) for t in ob)):
                    # without the strings (paired the wrong way round) one side only has constants: computed on the other
                    lo.append((where, desc(xa, ra), desc(xb, rb) + ' (strings: pairing)'))
                elif oa and ob and same_pool:
                    lo.append((where, desc(xa, ra), desc(xb, rb) + ' (same constants over all calls: pairing)'))
                elif oa and ob:
                    hi.append((where, desc(xa, ra), desc(xb, rb), 'different constants'))
                elif oa and rbl and len(stack(xa)) > len(stack(xb)):
                    # ours pushes a constant the original passes in a register, with another value: a wrong
                    # default argument looks like this (`= SMF_BACKGROUND` where the original clears EBX)
                    med.append((where, desc(xa, ra), desc(xb, rb)))
                else:
                    lo.append((where, desc(xa, ra), desc(xb, rb)))
        # Register arguments by position: the callee's own body says which of its registers is which of our
        # parameters (paramflow, ctx.regmap); a constant we pass there against another constant in that register.
        for c, (i, xa, ra), (j, xb, rb) in allpairs:
            if not isinstance(c, int):
                continue
            inreg = {t[2]: t[1] for t in rb}
            # the callers vote: a constant of ours at slot p equal to the constant the original has in register R
            for slot, t in enumerate(xa):
                if t == '*' or (isinstance(t, tuple) and t[0] == 'alt'):
                    continue
                for reg, u in inreg.items():
                    ctx.votes_new[c][(slot, reg)][0] += 1
                    ctx.votes_new[c][(slot, reg)][1] += (u == t)
                for q, u in enumerate(xb):                # and the original's stack slots
                    if u != '*' and not (isinstance(u, tuple) and u[0] == 'alt'):
                        ctx.votes_new[c][(slot, 'S%d' % q)][0] += 1
                        ctx.votes_new[c][(slot, 'S%d' % q)][1] += (u == t)
            rm = ctx.regmap_votes(c)
            if not rm:
                continue
            ours_at = lambda sl: {x_[sl] for _n, x_, _r in ga[c] if sl < len(x_)}
            for slot, reg in sorted(rm.items()):
                if slot < len(xa) and xa[slot] != '*' and reg in inreg and inreg[reg] != xa[slot] \
                        and not (isinstance(xa[slot], tuple) and xa[slot][0] == 'alt') \
                        and inreg[reg] not in ours_at(slot):     # not just this call paired with another of them
                    where = '%s#%d' % (fname(c), [n for n, _x, _r in ga[c]].index(i))
                    hi.append((where, desc(xa, ra), desc(xb, rb),
                               'parameter %d is in %s in the original: %s there, ours passes %s' % (
                                   slot, reg, tokstr(ctx, inreg[reg]), tokstr(ctx, xa[slot]))))
        for where, x, y, why in hi:
            out.append(('args', '%s%s' % (where, x), '%s%s' % (where, y), 'high', why))
        for where, x, y in med:
            out.append(('args', '%s%s' % (where, x), '%s%s' % (where, y), 'medium',
                        'our constant against another in a register (LTCG): a wrong default argument?'))
        if lo:
            out.append(('args', '', '', 'low', 'constant on one side only: ' + '; '.join('%s ours%s orig%s' % (w, x, y) for w, x, y in lo)))
        if ca == cb and ka != kb:
            first = next(k for k in range(len(ka)) if ka[k] != kb[k])
            out.append(('order', ' '.join(fname(int(x)) if x.isdigit() else x for x in ka[first:first + 4]),
                        ' '.join(fname(int(x)) if x.isdigit() else x for x in kb[first:first + 4]), 'low',
                        'same callees, another order from call %d' % first))
        return out


# --- driver ---------------------------------------------------------------------------------------------------------

REGMAP = os.path.join(paths.RESULTS, 'strict', '_regmap.tsv')


def load_regmap():
    out = collections.defaultdict(dict)
    if os.path.exists(REGMAP):
        for line in open(REGMAP, encoding='utf-8'):
            r = line.rstrip('\n').split('\t')
            if len(r) == 3 and not line.startswith('#'):
                out[int(r[0], 16)][int(r[1])] = r[2]
    return out


def save_regmap(ctx):
    os.makedirs(os.path.dirname(REGMAP), exist_ok=True)
    with open(REGMAP, 'w', encoding='utf-8', newline='\n') as f:
        f.write('#callee rva\tour parameter slot\toriginal register (from the callee bodies, paramflow)\n')
        for rva in sorted(ctx.regmap):
            for slot, reg in sorted(ctx.regmap[rva].items()):
                f.write('%x\t%d\t%s\n' % (rva, slot, reg))


VOTES = os.path.join(paths.RESULTS, 'strict', '_regvotes.tsv')


def load_votes():
    out = collections.defaultdict(dict)
    if os.path.exists(VOTES):
        for line in open(VOTES, encoding='utf-8'):
            r = line.rstrip('\n').split('\t')
            if len(r) == 5 and not line.startswith('#'):
                out[int(r[0], 16)][(int(r[1]), r[2])] = (int(r[3]), int(r[4]))
    return out


def save_votes(ctx):
    with open(VOTES, 'w', encoding='utf-8', newline='\n') as f:
        f.write('#callee rva\tour slot\toriginal register\tcalls with both constant\tof them equal\n')
        for c in sorted(ctx.votes_new):
            for (slot, reg), (n, agree) in sorted(ctx.votes_new[c].items()):
                if agree:
                    f.write('%x\t%d\t%s\t%d\t%d\n' % (c, slot, reg, n, agree))


def call_key(ins, refs):
    for o, kind, val in refs:
        if kind == 'call':
            return val[0]
    if ins.mnemonic == 'call':
        op = ins.operands[0] if ins.operands else None
        if op is not None and op.type == cx.X86_OP_MEM and op.mem.base and not op.mem.index:
            return 'ind+%x' % (op.mem.disp & 0xffffffff)
        return 'ind'
    return None


def params_rows(ctx, sym, ours_seq, orig_seq):
    """Parameters used in another order than the original uses them (paramflow.py)."""
    n = ctx.argc.get(sym)
    if n is None or n + (1 if ctx.cc.get(sym) else 0) < 2:
        return []
    this = bool(ctx.cc.get(sym))
    def pops_ours(ins, refs, key, npend):
        name = next((v[1] for o, k, v in refs if k == 'call'), None)
        if name and ctx.argc.get(name) is not None:
            return 0 if ctx.cdecl.get(name) else 4 * ctx.argc[name]
        return None

    def pops_orig(ins, refs, key, npend):
        if isinstance(key, int) and key in ctx.im.fns:
            return ctx.ret_bytes(key)
        return None

    uo = paramflow.flow(ours_seq, {'ecx': 'THIS'} if this else {}, n, call_key, pops_ours)
    ug = paramflow.flow(orig_seq, {r: 'R_' + r for r in paramflow.REGS}, 12, call_key, pops_orig)
    rows, mapping = paramflow.compare(uo, ug, n, this, 12, ctx.ptypes.get(sym))
    rva = getattr(ctx, 'claim_rva', {}).get(sym)
    if rva is not None:
        # the callers' constants say the same reordering: declaration and callers moved together, harmless
        kept = []
        for r in rows:
            pairs = list(zip([int(x[3:]) for x in r[1].split()], [int(x[3:]) for x in r[2].split()]))
            if pairs and all(ctx.callers_agree(rva, a, b) for a, b in pairs):
                kept.append(r[:3] + ('low', r[4] + '; the callers pass the values in that order too: consistent'))
            else:
                kept.append(r)
        rows = kept
    if rva is not None:
        rm = {int(p[1:]): q[2:] for p, q in mapping.items() if p.startswith('S') and q.startswith('R_')}
        if rm:
            ctx.regmap[rva] = rm
        else:
            ctx.regmap.pop(rva, None)
    ctx.last_params = (uo, ug, mapping)
    return rows


def gate_verdicts(stem):
    p = os.path.join(paths.RESULTS, 'gate', stem + '.tsv')
    v = {}
    if os.path.exists(p):
        for line in open(p, encoding='utf-8'):
            r = line.rstrip('\n').split('\t')
            if not line.startswith('#') and len(r) >= 3:
                v[r[0]] = r[2]
    return v


def compile_unit(src, stem, claims):
    os.makedirs(OUT, exist_ok=True)
    obj = os.path.join(OUT, stem + '.obj')
    inc = ['/I' + os.path.join(paths.BUILD, 'idb'), '/I' + paths.SRC]
    r = vc71.run(['cl'] + T.CFLAGS + inc + ['/Fo' + obj, src], cwd=OUT, check=False, capture=True)
    if r.returncode:
        for l in r.stdout.splitlines():
            if ': error' in l:
                print(l)
        return None, {}
    o = XObj(obj)
    owner = {s: o for s in o.funcs}
    missing = [s for s in claims if s not in o.funcs]
    if missing:
        T.keep_out_of_line(o, missing, src, stem, OUT, inc)
        kobj = os.path.join(OUT, stem + '.keep.obj')
        if os.path.exists(kobj):
            ko = XObj(kobj)
            for s in missing:
                if s in ko.funcs:
                    owner[s] = ko
    return o, owner


def run_file(ctx, src, show=None, quiet=False):
    src = os.path.abspath(src)
    stem = os.path.splitext(os.path.basename(src))[0]
    claims_path = os.path.join(os.path.dirname(src), 'claims.tsv')
    if not os.path.exists(claims_path):
        claims_path = os.path.join(paths.ROOT, 'checks', 'claims', stem + '.tsv')
    claims = {}
    if os.path.exists(claims_path):
        for line in open(claims_path, encoding='utf-8'):
            if not line.startswith('#') and line.strip():
                r = line.rstrip('\n').split('\t')
                claims[r[0]] = int(r[1], 16)
    if not claims:
        return None
    o, owner = compile_unit(src, stem, claims)
    if o is None:
        print('%s: cl failed' % os.path.relpath(src, paths.ROOT))
        return None
    ctx.learn_argc([nm for s in claims if s in owner for nm, _t in owner[s].funcs[s][1].values()] +
                   [s for s in claims if s in owner], OUT)
    verdicts = gate_verdicts(stem)
    ctx.claim_rva = claims
    judge = Judge(ctx, {s: ob for ob in set(owner.values()) for s in ob.funcs})
    rows, stats = [], collections.Counter()
    for sym in sorted(claims):
        if sym not in owner:
            continue
        rva = claims[sym]
        ob = ctx.orig(rva)
        if ob is None:
            continue
        sa = ctx.ours(owner[sym], sym)
        ea = events(sa, ctx, 'ours')
        eb = events(ob, ctx, 'orig')
        found = judge.compare(rva, ea, eb)
        found += params_rows(ctx, sym, sa, ob)
        stats['functions'] += 1
        verdict = verdicts.get(sym, '?')
        if any(f[3] != 'low' for f in found):
            stats['with differences'] += 1
        for f in found:
            stats[f[3]] += 1
            rows.append((sym, rva, verdict) + f)
        if show and show in sym:
            print('--- %s %x (%s)' % (sym, rva, verdict))
            for nm, e in (('ours', ea), ('original', eb)):
                print('  %s: strings %s' % (nm, dict(e.strs)))
                print('  %s: floats %s' % (nm, {ftext(k): n for k, n in e.flts.items()}))
                print('  %s: vtables %s' % (nm, {ctx.vname(k): n for k, n in e.vts.items()}))
                print('  %s: small %s' % (nm, dict(sorted(e.small.items()))))
            n = max(len(ea.calls), len(eb.calls))
            for i in range(n):
                fmt = lambda c: '' if c is None else '%s(%s)%s' % (
                    T.short(ctx.names[c[0]]) if isinstance(c[0], int) and c[0] in ctx.names else c[0],
                    ', '.join(tokstr(ctx, t) for t in c[1]), (' ' + ' '.join(tokstr(ctx, t) for t in c[2])) if c[2] else '')
                print('  %-60s | %s' % (fmt(ea.calls[i] if i < len(ea.calls) else None)[:60],
                                        fmt(eb.calls[i] if i < len(eb.calls) else None)))
            for f in found:
                print('  %s' % (f,))
    res = os.path.join(paths.RESULTS, 'strict')
    os.makedirs(res, exist_ok=True)
    with open(os.path.join(res, stem + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('#function\trva\tgate\tkind\tours-only\toriginal-only\tseverity\tnote\n')
        for r in rows:
            f.write('\t'.join(('%x' % x if isinstance(x, int) else (x or '')).replace('\t', ' ').replace('\n', '\\n').replace('\r', '\\r') for x in r) + '\n')
    rel = os.path.relpath(src, paths.ROOT).replace('\\', '/')
    if not quiet:
        for r in rows:
            if r[6] != 'low':
                print('  %-50s %-7s %-6s %-6s ours: %s | original: %s %s' % (r[0][:50], r[3], r[6], r[2], r[4][:120], r[5][:120],
                                                                        ('[%s]' % r[7]) if r[7] else ''))
    print('%s: %d functions, %d with differences; high %d, medium %d, low %d' % (
        rel, stats['functions'], stats['with differences'], stats['high'], stats['medium'], stats['low']))
    return stats


def main():
    args = sys.argv[1:]
    show = None
    if '--show' in args:
        k = args.index('--show')
        show = args[k + 1]
        del args[k:k + 2]
    quiet = '--quiet' in args
    args = [a for a in args if a != '--quiet']
    if not args:
        sys.exit(__doc__)
    ctx = Ctx()
    if args[0] == '--all':
        subs = args[1:]
        files = sorted(glob.glob(os.path.join(paths.SRC, '**', '*.cpp'), recursive=True))
        files = [f for f in files if os.path.basename(f) not in ('scaffold.cpp', 'cpu_gate.cpp', 'EvalTimelock.cpp')]
        if subs:
            files = [f for f in files if any(s.replace('/', os.sep) in f for s in subs)]
        total = collections.Counter()
        for f in files:                               # one at a time: build/strict is this tool's alone
            s = run_file(ctx, f, quiet=True)
            if s:
                total.update(s)
        save_regmap(ctx)
        save_votes(ctx)
        print('total: %d functions, %d with differences; high %d, medium %d, low %d' % (
            total['functions'], total['with differences'], total['high'], total['medium'], total['low']))
        return
    for f in args:
        run_file(ctx, f, show=show, quiet=quiet)
    if all(os.path.abspath(f).startswith(paths.SRC) for f in args):
        save_regmap(ctx)                              # (not from scratch copies: they would teach it their slips)


if __name__ == '__main__':
    main()
